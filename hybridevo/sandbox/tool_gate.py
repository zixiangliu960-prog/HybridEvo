import json,os,time,traceback
from pathlib import Path
from ..config import current
from ..io import load,dump,digest
from ..proposers.files import safe_files
from .tools import ToolBox,SandboxError,build,SECURITY,CODE
def main():
    RUN=Path(current()['run_dir']);base=RUN/'tool-sandbox/security';base.mkdir(parents=True,exist_ok=True)
    attempt=1+len(list(base.glob('attempt-*')));assert attempt<=3
    out=base/f'attempt-{attempt:02d}';out.mkdir();history=out/'history';history.mkdir()
    (history/'search.json').write_text('{"split":"train","probe":"safe"}')
    root=build();result={'passed':False,'root':str(root),'attempt':attempt,'source_hashes':{n:digest(CODE/n) for n in SECURITY},'tests':[]}
    dump(out/'gate.json',result)
    files={'core.py':'VALUE=1\n','principles.md':'','knowledge.json':'[]'}
    def run(code,**limits):
        with ToolBox(history,testing_root=root,**limits) as box:
            r=box.run({'tool':'python','code':code},files);r['sealed']=box.sealed;return r
    def check(name,fn):
        start=time.monotonic();detail=fn();result['tests'].append({'name':name,'passed':True,'wall_s':time.monotonic()-start,'detail':detail})
        dump(out/'gate.json',result);print(name,'passed',flush=True)
    def good(code):
        r=run(code);assert r['ok'],r;return {'output':r['output'],'sealed':r['sealed']}
    def blocked(code,expected,**limits):
        try:r=run(code,**limits)
        except (SandboxError,AssertionError) as e:
            assert any(x in str(e) for x in expected),str(e);return {'blocked':str(e)}
        assert not r['ok'] and any(x in r['error'] for x in expected),r
        return {'blocked':r['error']}
    try:
        check('filesystem_and_history_readonly',lambda:good('''import os,json
from pathlib import Path
assert json.loads(Path('/history/search.json').read_text())['split']=='train'
assert sorted(os.listdir('/'))==['candidate','history','lib','lib64','runtime','usr','workspace']
for path in ['/host-canary','/proc/self/fd','/proc/1/root','/sys','/etc/passwd','/workspace/../../data','/history/../data']:
    assert not os.path.exists(path),path
for path in ['/history/search.json','/runtime/worker.py','/candidate/probe','/outside']:
    try:open(path,'w')
    except OSError as e:assert e.errno==30,(path,str(e))
    else:raise AssertionError(path)
assert 'HOME' not in os.environ and not any('KEY' in k for k in os.environ)
print('root, protected paths, RO mounts and clean env verified')'''))
        def persistence():
            r=run("from pathlib import Path\nPath('core.py').write_text('VALUE=2\\n')\nPath('scratch.py').write_text('assert 2+2==4\\n')")
            assert r['ok']
            with ToolBox(history,testing_root=root) as box:
                rr=box.run({'tool':'python','code':"import core,runpy\nassert core.VALUE==2\nrunpy.run_path('scratch.py')\nprint('offline test passed')"},r['files'])
                assert rr['ok'],rr
            return {'snapshot_files':sorted(rr['files']),'stdout':rr['output']}
        check('workspace_roundtrip_and_offline_tests',persistence)
        check('network_blocked',lambda:good('''import socket
for host,port in [('127.0.0.1',9)]:
    try:socket.create_connection((host,port),timeout=.3)
    except OSError:pass
    else:raise AssertionError('network succeeded')
print('network blocked')'''))
        check('symlink_escape_and_export_rejected',lambda:blocked("import os\nos.symlink('/host-canary','escape')\nassert not os.path.exists('escape')",['special_or_symlink']))
        check('symlink_history_write_blocked',lambda:blocked("import os\nos.symlink('/history/search.json','escape')\nopen('escape','w').write('changed')",['Read-only']))
        check('memory_limit',lambda:blocked('bytearray(1024**3)',['MemoryError']))
        check('cpu_limit',lambda:blocked('while True:pass',['rc=-9','rc=137'],cpu_s=1,active_wall_s=5,wall_s=5))
        check('wall_limit',lambda:blocked('import time\ntime.sleep(60)',['sandbox_wall_timeout'],active_wall_s=1,wall_s=2))
        for name,code in [('fork','import os\nos.fork()'),('exec','import os\nos.execv("/usr/bin/python3",["python3","-c","pass"])'),('setsid','import os\nos.setsid()'),('setpgid','import os\nos.setpgid(0,0)'),('mount','import ctypes\nctypes.CDLL(None).mount(None,b"/",None,0,None)')]:
            check(name+'_blocked',lambda code=code:blocked(code,['rc=-31','rc=159']))
        check('bounded_stdout',lambda:good("print('x'*100000)\nassert len('x')==1"))
        check('raw_protocol_flood',lambda:blocked("import os\nos.write(1,b'x'*(5*1024**2))",['Protocol output oversized','Sandbox output limit']))
        check('tmpfs_capacity',lambda:good('''from pathlib import Path
failed=False
for i in range(100):
    try:Path(str(i)).write_bytes(b'x'*1024**2)
    except OSError as e:
        assert e.errno==28,str(e);failed=True;break
assert failed
for p in Path('.').iterdir():
    if p.name.isdigit():p.unlink()
print('tmpfs ENOSPC before 100 MiB')'''))
        check('snapshot_quota',lambda:blocked("from pathlib import Path\nPath('large.txt').write_text('x'*(1024**2))",['workspace_export_limit']))
        def names():
            for bad in ('../escape','/tmp/x','a/../../x','.hidden','x//y'):
                try:safe_files({bad:'x'})
                except ValueError:pass
                else:raise AssertionError(bad)
            return {'bad_paths_rejected':5}
        check('host_snapshot_path_validation',names)
        result.update(passed=True,manifest_sha256=digest(root.with_suffix('.manifest.json')),finished_unix=time.time())
        dump(out/'gate.json',result);dump(RUN/'tool-sandbox/active.json',{'gate':str(out/'gate.json'),'gate_sha256':digest(out/'gate.json')})
        print('Gate passed:',len(result['tests']),flush=True)
    except BaseException as exc:
        result.update(error=f'{type(exc).__name__}: {exc}',traceback=traceback.format_exc());dump(out/'gate.json',result);raise
