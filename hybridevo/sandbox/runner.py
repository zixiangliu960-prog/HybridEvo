"""Minimal read-only root, unshare namespaces, bounded JSONL host transport."""
import json
import fcntl
import hashlib
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import subprocess
import time
from ..io import dump, digest, load
from ..config import current
CODE=Path(__file__).resolve().parent

RUN = None
SANDBOX = None
ACTIVE = None

def configure():
    global RUN,SANDBOX,ACTIVE
    RUN=Path(current()['run_dir']);SANDBOX=RUN/'sandbox';ACTIVE=SANDBOX/'active.json'
    RUN.mkdir(parents=True,exist_ok=True)

SECURITY_FILES = ['bootstrap.py', 'worker.py', 'runner.py', 'gate.py']
POLICY = {'memory_bytes': 256 * 1024**2, 'cpu_s': 30, 'wall_s': 1200,
          'active_wall_s': 30, 'max_protocol_line': 512 * 1024, 'max_stderr': 1024 * 1024}

class SandboxError(RuntimeError): pass


def live_workers():
    """Inspect host /proc; never mutate any process or follow paths inside a candidate."""
    found = []
    for entry in Path('/proc').iterdir():
        if not entry.name.isdigit(): continue
        try:
            args = (entry / 'cmdline').read_bytes().split(b'\0')
            exe = os.readlink(entry / 'exe')
            bootstrap = str(CODE / 'bootstrap.py').encode() in args
            rooted = exe.startswith(str(SANDBOX) + '/root')
            if bootstrap or rooted:
                found.append({'pid': int(entry.name), 'exe': exe,
                              'argv': [x.decode(errors='replace') for x in args if x]})
        except (FileNotFoundError, ProcessLookupError, PermissionError): pass
    return found


def build_root(root):
    configure()
    root = Path(root)
    if root.parent != SANDBOX or not root.name.startswith('root-'):
        raise SandboxError('Root must be a new versioned sandbox directory')
    workers = live_workers()
    if workers: raise SandboxError('Live workers prevent root build: ' + str(workers))
    root.mkdir(parents=True, exist_ok=False)
    try:
        for name in ['candidate', 'runtime', 'usr/bin', 'usr/lib', 'lib/x86_64-linux-gnu', 'lib64']:
            (root / name).mkdir(parents=True, exist_ok=True)
        std = Path(current().get('sandbox_stdlib','/usr/lib/python3.10'))
        python=Path(current().get('sandbox_python','/usr/bin/python3.10'))
        seccomp=Path(current().get('seccomp_library','/lib/x86_64-linux-gnu/libseccomp.so.2'))
        shutil.copytree(std, root / 'usr/lib/python3.10',
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'site-packages', 'dist-packages'))
        shutil.copy2(python, root / 'usr/bin/python3')
        files = [python, seccomp, *std.rglob('*.so')]
        libraries = {str(seccomp)}
        for file in files:
            r = subprocess.run(['ldd', str(file)], text=True, capture_output=True, timeout=10, check=True)
            libraries.update(re.findall(r'(?:=>\s+|^\s*)(/[^\s]+)', r.stdout, re.M))
        for name in sorted(libraries):
            dest = root / name.lstrip('/')
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(name, dest, follow_symlinks=True)
        shutil.copy2(CODE / 'worker.py', root / 'runtime/worker.py')
    finally:
        # copy2 preserves source permissions; restore privacy even after a failed build.
        for p in root.rglob('*'):
            if p.is_dir(): p.chmod(0o700)
            elif p.is_file(): p.chmod(0o700 if p == root/'usr/bin/python3' or p.name.startswith('ld-linux') else 0o600)
    manifest = {str(p.relative_to(root)): digest(p) for p in sorted(root.rglob('*')) if p.is_file()}
    dump(root.with_suffix('.manifest.json'), manifest)
    return manifest


def verify_gate():
    configure()
    if not ACTIVE.exists(): raise SandboxError('No activated Stage A root')
    active = load(ACTIVE)
    gate_path = Path(active['gate'])
    if digest(gate_path) != active['gate_sha256']: raise SandboxError('Stage A record changed')
    gate = load(gate_path)
    root = Path(gate['root'])
    if not gate.get('passed') or str(root) != active['root']: raise SandboxError('Stage A has not passed')
    if root.parent != SANDBOX or not root.name.startswith('root-'): raise SandboxError('Invalid active root')
    for name, expected in gate['security_source_hashes'].items():
        if digest(CODE / name) != expected: raise SandboxError('Sandbox code changed after Stage A: ' + name)
    if digest(root / 'runtime/worker.py') != digest(CODE / 'worker.py'):
        raise SandboxError('Worker copy differs from tested worker')
    if digest(root.with_suffix('.manifest.json')) != gate['manifest_sha256']:
        raise SandboxError('Root manifest differs from tested manifest')
    return root


class Sandbox:
    def __init__(self, candidate, proxy=None, mode='episode', testing=False, root=None, **limits):
        configure()
        if testing:
            if root is None: raise SandboxError('Controlled probe requires explicit root')
            root = Path(root)
        else:
            if root is not None: raise SandboxError('Production root is selected only by the passed gate')
            root = verify_gate()
        self.policy = {**POLICY, **limits}
        self.proxy = proxy
        self.start = time.monotonic(); self.sequence = 0
        self.stdout = bytearray(); self.stderr = bytearray()
        cmd = ['unshare', '--user', '--map-root-user', '--mount', '--net', '--pid', '--fork', '--kill-child=KILL',
               '/usr/bin/python3', '-I', '-S', '-B', str(CODE / 'bootstrap.py'), str(root),
               str(Path(candidate).resolve()), str(self.policy['cpu_s']), str(self.policy['memory_bytes']), mode]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'},
                                     cwd=RUN, start_new_session=True, close_fds=True)
        self.selector = selectors.DefaultSelector()
        for channel in [self.proc.stdout, self.proc.stderr]:
            os.set_blocking(channel.fileno(), False)
            self.selector.register(channel, selectors.EVENT_READ)
        try:
            self.sealed = self.receive()
            if self.sealed.get('kind') != 'sealed' or self.sealed.get('root') != ['candidate', 'lib', 'lib64', 'runtime', 'usr']:
                raise SandboxError('Missing minimal-root security handshake')
            if self.receive().get('kind') != 'ready': raise SandboxError('Candidate failed to load')
        except BaseException:
            self.close(); raise

    def send(self, obj):
        data = (json.dumps(obj, ensure_ascii=False) + '\n').encode()
        if len(data) > self.policy['max_protocol_line']: raise SandboxError('Host message too large')
        try: self.proc.stdin.write(data); self.proc.stdin.flush()
        except (BrokenPipeError, OSError) as exc: raise SandboxError('Sandbox stdin closed') from exc

    def receive(self):
        deadline = min(self.start + self.policy['wall_s'], time.monotonic() + self.policy['active_wall_s'])
        while True:
            if b'\n' in self.stdout:
                line, _, remaining = self.stdout.partition(b'\n'); self.stdout = bytearray(remaining)
                if len(line) > self.policy['max_protocol_line']: raise SandboxError('Protocol output oversized')
                try: obj = json.loads(line)
                except (ValueError, UnicodeError) as exc: raise SandboxError('Invalid JSONL') from exc
                if not isinstance(obj, dict): raise SandboxError('Protocol must be object')
                if obj.get('kind') == 'error': raise SandboxError(obj.get('error', 'Worker error'))
                return obj
            if time.monotonic() >= deadline: raise SandboxError('sandbox_wall_timeout')
            if not self.selector.get_map():
                self.proc.wait(timeout=2)
                raise SandboxError(f'Sandbox exited rc={self.proc.returncode}: {self.stderr.decode(errors="replace")[-2000:]}')
            events = self.selector.select(min(0.2, max(0, deadline-time.monotonic())))
            for key, _ in events:
                data = os.read(key.fileobj.fileno(), 65536)
                if not data: self.selector.unregister(key.fileobj); continue
                buf = self.stdout if key.fileobj is self.proc.stdout else self.stderr
                buf.extend(data)
                maximum = self.policy['max_protocol_line'] if buf is self.stdout else self.policy['max_stderr']
                if len(buf) > maximum: raise SandboxError('Sandbox output limit')

    def call(self, kind, **kwargs):
        self.sequence += 1
        self.send({'kind': kind, 'id': self.sequence, **kwargs})
        while True:
            obj = self.receive()
            if obj.get('kind') == 'llm':
                if self.proxy is None: raise SandboxError('LLM unavailable in load-check')
                try: answer = self.proxy.chat(obj.get('messages'), obj.get('max_tokens', 512))
                except Exception as exc:
                    # Notify the worker, then terminate this episode even if candidate catches the error.
                    try: self.send({'kind':'llm_result', 'id':obj.get('id'), 'error':str(exc)})
                    except SandboxError: pass
                    raise
                self.send({'kind':'llm_result', 'id':obj.get('id'), 'content':answer})
                continue
            expected = 'reset_ok' if kind == 'reset' else 'action'
            if obj.get('kind') != expected or obj.get('id') != self.sequence:
                raise SandboxError('Unexpected worker response')
            if expected == 'action' and (not isinstance(obj.get('action'), str) or len(obj['action']) > 4096):
                raise SandboxError('Invalid action schema')
            return obj.get('action')

    def close(self):
        if not hasattr(self, 'proc'): return
        try: os.killpg(self.proc.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        try: self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired: pass
        for f in [self.proc.stdin, self.proc.stdout, self.proc.stderr]:
            try: f.close()
            except OSError: pass
        self.selector.close()

    def __enter__(self): return self
    def __exit__(self, *args): self.close()
