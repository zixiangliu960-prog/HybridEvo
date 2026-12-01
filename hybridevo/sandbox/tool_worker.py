"""All agent tools execute after the original seccomp seal, in a fresh process."""
import contextlib,io,json,os,stat,sys,traceback
from pathlib import Path
sys.path.insert(0,'/runtime')
from worker import seal
OUT=sys.stdout

def send(x):OUT.write(json.dumps(x,ensure_ascii=False)+'\n');OUT.flush()
class BoundedOutput(io.StringIO):
    def write(self,s):
        remaining=max(0,16384-self.tell())
        super().write(s[:remaining]);return len(s)
def snapshot():
    result={};size=0
    for p in sorted(Path('/workspace').rglob('*')):
        mode=p.lstat().st_mode
        if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):raise ValueError('special_or_symlink_file_rejected')
        if p.is_dir():continue
        if p.stat().st_size>1024**2:raise ValueError('workspace_size_limit')
        data=p.read_bytes();size+=len(data)
        if size>1024**2 or len(result)>=32:raise ValueError('workspace_export_limit')
        result[str(p.relative_to('/workspace'))]=data.decode('utf-8')
    return result

def main():
    send({'kind':'sealed',**seal()})
    raw=sys.stdin.buffer.readline(4*1024**2+1)
    if not raw or len(raw)>4*1024**2:raise ValueError('request_limit')
    req=json.loads(raw)
    for name,text in req['files'].items():
        p=Path('/workspace')/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text)
    sys.path.insert(0,'/workspace')
    output=BoundedOutput();error=None
    with contextlib.redirect_stdout(output),contextlib.redirect_stderr(output):
        try:
            if req['tool']=='python':
                ns={'__name__':'__main__','__file__':'/workspace/tool_call.py'}
                exec(compile(req['code'],'/workspace/tool_call.py','exec'),ns,ns)
            elif req['tool']=='submit':
                assert all(Path(n).is_file() for n in ('core.py','principles.md','knowledge.json'))
                assert isinstance(json.loads(Path('knowledge.json').read_text()),list)
            else:raise ValueError('unknown_tool')
        except BaseException as exc:
            error=type(exc).__name__+': '+str(exc)[:1000];traceback.print_exc()
    try:files=snapshot() if error is None else req['files']
    except Exception as exc:error=type(exc).__name__+': '+str(exc);files=req['files']
    send({'kind':'tool_result','ok':error is None,'output':output.getvalue(),'error':error,'files':files})
if __name__=='__main__':
    try:main()
    except BaseException as exc:send({'kind':'error','error':type(exc).__name__+': '+str(exc)[:1000]})
