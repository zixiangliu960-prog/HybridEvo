"""Trusted JSONL worker copied into the minimal root. No third-party imports."""
import ast
import contextlib
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import traceback

PROTOCOL_OUT = sys.stdout

def send(obj):
    PROTOCOL_OUT.write(json.dumps(obj, ensure_ascii=False) + '\n')
    PROTOCOL_OUT.flush()

def recv():
    line = sys.stdin.buffer.readline(512 * 1024 + 1)
    if not line or len(line) > 512 * 1024:
        raise RuntimeError('Protocol EOF / oversized host message')
    return json.loads(line)

def seal():
    lib = ctypes.CDLL('/lib/x86_64-linux-gnu/libseccomp.so.2', use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]; lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7fff0000)  # allow by default; filesystem and net are namespaces
    if not ctx: raise RuntimeError('seccomp_init')
    names = ('clone clone3 fork vfork execve execveat unshare setns mount umount2 pivot_root chroot '
             'setsid setpgid ptrace process_vm_readv process_vm_writev open_by_handle_at name_to_handle_at '
             'bpf perf_event_open userfaultfd keyctl add_key request_key reboot kexec_load '
             'kexec_file_load init_module finit_module delete_module io_uring_setup '
             'io_uring_enter io_uring_register mount_setattr move_mount open_tree fsopen fsconfig fsmount fspick')
    for name in names.split():
        number = lib.seccomp_syscall_resolve_name(name.encode())
        if number >= 0 and lib.seccomp_rule_add(ctx, 0x80000000, number, 0) != 0:
            raise RuntimeError('seccomp_rule: ' + name)
    if lib.seccomp_load(ctx) != 0: raise RuntimeError('seccomp_load')
    lib.seccomp_release(ctx)
    libc = ctypes.CDLL(None)
    class Header(ctypes.Structure):
        _fields_ = [('version', ctypes.c_uint32), ('pid', ctypes.c_int)]
    class Data(ctypes.Structure):
        _fields_ = [('effective', ctypes.c_uint32), ('permitted', ctypes.c_uint32), ('inheritable', ctypes.c_uint32)]
    header = Header(0x20080522, 0); data = (Data * 2)()
    if libc.capget(ctypes.byref(header), data) != 0: raise RuntimeError('capget')
    caps = [[x.effective, x.permitted, x.inheritable] for x in data]
    if any(any(row) for row in caps): raise RuntimeError('Capabilities remain')
    return {'root': sorted(os.listdir('/')), 'caps': caps, 'pid': os.getpid(),
            'no_new_privs': libc.prctl(39, 0, 0, 0, 0),
            'nproc': resource.getrlimit(resource.RLIMIT_NPROC),
            'memory': resource.getrlimit(resource.RLIMIT_AS), 'cpu': resource.getrlimit(resource.RLIMIT_CPU)}

class LLM:
    def __init__(self): self.sequence = 0
    def chat(self, messages, max_tokens=512):
        self.sequence += 1
        send({'kind': 'llm', 'id': self.sequence, 'messages': messages, 'max_tokens': max_tokens})
        obj = recv()
        if obj.get('kind') != 'llm_result' or obj.get('id') != self.sequence:
            raise RuntimeError('Unexpected LLM response')
        if obj.get('error'): raise RuntimeError(obj['error'])
        return obj['content']

def main():
    info = seal()
    send({'kind': 'sealed', **info})
    sys.path.insert(0, '/candidate')
    # Check every source inside the already sealed sandbox; no host-side candidate AST/import.
    for p in sorted(Path('/candidate').rglob('*.py')):
        ast.parse(p.read_text(), filename=str(p))
    with contextlib.redirect_stdout(sys.stderr):
        spec = importlib.util.spec_from_file_location('agent', '/candidate/agent.py')
        mod = importlib.util.module_from_spec(spec)
        sys.modules['agent'] = mod  # Standard import semantics, including dataclass annotations.
        spec.loader.exec_module(mod)
        agent = mod.make_agent(LLM())
        if not callable(getattr(agent, 'reset', None)) or not callable(getattr(agent, 'act', None)):
            raise TypeError('make_agent must return reset/act interface')
    send({'kind': 'ready'})
    if sys.argv[1] == 'check': return
    while True:
        obj = recv()
        if obj['kind'] == 'close': return
        with contextlib.redirect_stdout(sys.stderr):
            if obj['kind'] == 'reset':
                agent.reset(obj['goal'], obj['observation'], obj['admissible_actions'])
                result = {'kind': 'reset_ok', 'id': obj['id']}
            elif obj['kind'] == 'act':
                action = agent.act(obj['observation'], obj['admissible_actions'])
                if not isinstance(action, str) or len(action) > 4096:
                    raise TypeError('act must return an action string <=4096 chars')
                result = {'kind': 'action', 'id': obj['id'], 'action': action}
            else: raise ValueError('Unknown command')
        send(result)

if __name__ == '__main__':
    try: main()
    except BaseException as exc:
        send({'kind': 'error', 'error': type(exc).__name__ + ': ' + str(exc)[:2000]})
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
