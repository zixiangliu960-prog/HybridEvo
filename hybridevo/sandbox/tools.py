import selectors,shutil,subprocess,time,os,json
from pathlib import Path
from ..io import load,dump,digest
from ..config import current
from ..proposers.files import safe_files
from .runner import Sandbox,SandboxError,verify_gate as legacy_gate
CODE=Path(__file__).resolve().parent
POLICY={'memory_bytes':256*1024**2,'cpu_s':3,'wall_s':15,'active_wall_s':15,'max_protocol_line':4*1024**2,'max_stderr':65536}
SECURITY=('tool_bootstrap.py','tool_worker.py','tools.py','tool_gate.py')

def configure():
    global RUN
    RUN=Path(current()['run_dir'])
def build():
    configure();original=legacy_gate()
    root=RUN/'tool-sandbox'/('root-'+str(time.time_ns()));root.parent.mkdir(parents=True,exist_ok=True)
    shutil.copytree(original,root)
    for n in ('history','workspace'):(root/n).mkdir()
    shutil.copyfile(CODE/'tool_worker.py',root/'runtime/tool_worker.py')
    for p in root.rglob('*'):p.chmod(0o700 if p.is_dir() or p==root/'usr/bin/python3' or p.name.startswith('ld-linux') else 0o600)
    dump(root.with_suffix('.manifest.json'),{str(p.relative_to(root)):digest(p) for p in root.rglob('*') if p.is_file()})
    return root
def verify_gate():
    configure();legacy_gate();active=load(RUN/'tool-sandbox/active.json');gate=load(active['gate'])
    assert digest(active['gate'])==active['gate_sha256'] and gate['passed']
    root=Path(gate['root']);assert root.parent==RUN/'tool-sandbox'
    for n,h in gate['source_hashes'].items():assert digest(CODE/n)==h,n
    assert digest(root/'runtime/tool_worker.py')==digest(CODE/'tool_worker.py')
    assert digest(root.with_suffix('.manifest.json'))==gate['manifest_sha256']
    return root
class ToolBox(Sandbox):
    def __init__(self,history,testing_root=None,**limits):
        configure()
        root=Path(testing_root) if testing_root is not None else verify_gate()
        history=Path(history).resolve();assert history.is_relative_to(RUN)
        assert history.is_dir() and all(not p.is_symlink() and (p.is_dir() or p.is_file()) for p in history.rglob('*'))
        self.policy={**POLICY,**limits};self.start=time.monotonic();self.stdout=bytearray();self.stderr=bytearray()
        self.proc=subprocess.Popen(['unshare','--user','--map-root-user','--mount','--net','--pid','--fork','--kill-child=KILL',
            '/usr/bin/python3','-I','-S','-B',str(CODE/'tool_bootstrap.py'),str(root),str(history),str(self.policy['cpu_s']),str(self.policy['memory_bytes'])],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=RUN,
            env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'},start_new_session=True,close_fds=True)
        self.selector=selectors.DefaultSelector()
        for stream in (self.proc.stdout,self.proc.stderr):os.set_blocking(stream.fileno(),False);self.selector.register(stream,selectors.EVENT_READ)
        try:
            self.sealed=self.receive()
            assert self.sealed['kind']=='sealed' and self.sealed['root']==['candidate','history','lib','lib64','runtime','usr','workspace']
            assert self.sealed['caps']==[[0,0,0],[0,0,0]] and self.sealed['no_new_privs']==1 and self.sealed['pid']==1
        except BaseException:self.close();raise
    def run(self,request,files):
        safe_files(files)
        assert request['tool'] in ('python','submit')
        if request['tool']=='python':assert isinstance(request['code'],str) and len(request['code'].encode())<=100000
        self.send({**request,'files':files});result=self.receive()
        if result.get('kind')!='tool_result' or type(result.get('ok')) is not bool:raise SandboxError('Invalid tool reply')
        safe_files(result['files'])
        if not result['ok']:assert result['files']==files,'Failed tool cannot commit'
        return result
def test_code(group,repairs):
 # This code and all submitted candidate code run only AFTER the existing seal.
 return '''import sys,json,runpy
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,'/workspace')
sys.path.insert(0,'/history')
repairs=json.loads(REPAIRS)
for name,text in repairs.items():
 p=Path(name);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text)
group=GROUP
names=['core.py'] if group=='hybrid' else [str(p) for p in Path('.').rglob('*.py')]
assert names
for name in names:compile(Path(name).read_text(),name,'exec')
if group=='hybrid':
 assert Path('principles.md').is_file()
 assert isinstance(json.loads(Path('knowledge.json').read_text()),list)
class FakeLLM:
 def chat(self,messages,max_tokens=512):
  assert isinstance(messages,list) and messages
  assert all(isinstance(m,dict) and set(m)=={'role','content'} and isinstance(m['content'],str) and m['role'] in ('system','user','assistant') for m in messages)
  assert type(max_tokens) is int and 1<=max_tokens<=1024
  return '{"thought":"offline interface check","action":"look"}'
module=runpy.run_path('core.py' if group=='hybrid' else 'agent.py')
agent=module['make_agent'](FakeLLM())
goal='{GOAL}' if group=='hybrid' else 'put a book on the desk.'
obs='You are in the middle of a room. You see a desk 1.\\n'+('Your task is to: '+goal if group!='hybrid' else '{GOAL}')
agent.reset(goal=goal,observation=obs,admissible_actions=['look'])
for _ in range(2):
 action=agent.act(observation=obs,admissible_actions=['look'])
 assert isinstance(action,str),'act must return a string'
print('syntax and minimal reset/act interface passed; synthetic fixture only')
'''.replace('REPAIRS',repr(json.dumps(repairs))).replace('GROUP',repr(group))
