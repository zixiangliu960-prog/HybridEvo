import json,fcntl,hashlib,os,time,traceback
from pathlib import Path
from ..io import dump,digest,load
from ..config import current
from ..models import Client
from ..harness.proxy import Proxy,BudgetError
from . import runner
from .runner import Sandbox,SandboxError,build_root,POLICY,live_workers
BASE=None
TEST_ROOT=None
AGENT='from __future__ import annotations\nclass Agent:\n    def reset(self, goal, observation, admissible_actions): pass\n    def act(self, observation, admissible_actions):\n{body}\ndef make_agent(llm):\n    obj=Agent()\n    obj.llm=llm\n    return obj\n'
def probe(name, body, **limits):
    path=BASE/name;path.mkdir(parents=True,exist_ok=True)
    (path/'agent.py').write_text(AGENT.format(body='\n'.join('        '+x for x in body.splitlines())))
    with Sandbox(path, testing=True, root=TEST_ROOT, **limits) as child:
        child.call('reset', goal='test',observation='test',admissible_actions=['look'])
        result=child.call('act',observation='test',admissible_actions=['look'])
        return {'action':result,'sealed':child.sealed}

def blocked(name,body,expected,**limits):
    started=time.monotonic()
    try:probe(name,body,**limits)
    except SandboxError as exc:
        error=str(exc)
        assert any(x in error for x in expected),error
        return {'terminated':True,'error':error,'wall_s':time.monotonic()-started}
    raise AssertionError('Unsafe probe was not terminated: '+name)

def accounting():
    records=[];requests=[]
    def transport(payload):
        requests.append(payload)
        return {'choices':[{'message':{'content':'ok'}}],
                'usage':{'prompt_tokens':10,'completion_tokens':2,'total_tokens':12}}
    proxy=Proxy(FakeTransport(transport,10),records.append)
    messages=[{'role':'user','content':'hi'}]
    for i in range(100):assert proxy.chat(messages)=='ok'
    assert proxy.calls==100 and proxy.usage=={'prompt_tokens':1000,'completion_tokens':200,'total_tokens':1200}
    try:proxy.chat(messages)
    except BudgetError as exc:assert str(exc)=='llm_call_limit_100'
    else:raise AssertionError('call limit bypassed')
    assert len(records)==100 and len(requests)==100
    for req in requests:
        assert req['temperature']==0 and req['max_tokens']==512 and req['chat_template_kwargs']=={'enable_thinking':False}
    for max_tokens in [0,1025,True,1.5]:
        p=Proxy(FakeTransport(transport,10),records.append)
        try:p.chat(messages,max_tokens)
        except BudgetError:pass
        else:raise AssertionError('max_tokens bypassed')
        assert p.calls==0
    p=Proxy(FakeTransport(transport,32001),records.append)
    try:p.chat(messages)
    except BudgetError as exc:assert str(exc)=='input_tokens_exceed_32000'
    else:raise AssertionError('input token limit bypassed')
    assert p.calls==0
    path=BASE/'proxy-ipc';path.mkdir(parents=True,exist_ok=True)
    (path/'agent.py').write_text(AGENT.format(body="        return self.llm.chat([{'role':'user','content':'hi'}], max_tokens=1024)"))
    p=Proxy(FakeTransport(transport,10),records.append)
    with Sandbox(path,proxy=p,testing=True,root=TEST_ROOT) as child:
        child.call('reset',goal='test',observation='test',admissible_actions=['look'])
        assert child.call('act',observation='test',admissible_actions=['look'])=='ok'
    assert p.calls==1 and p.usage['total_tokens']==12
    assert requests[-1]['max_tokens']==1024
    return {'metered_fake_calls':101,'prompt_tokens':1010,'completion_tokens':202,'total_tokens':1212,
            'actual_model_requests':0,'checks':['100-call limit','1024-output cap','32000-input cap','host settings fixed','JSONL proxy accounting']}

class FakeTransport:
    model='offline'
    def __init__(self,fn,count):self.complete=fn;self.count=count
    def count_messages(self,messages):return self.count

def main():
    global BASE,TEST_ROOT
    runner.configure();runner.SANDBOX.mkdir(parents=True,exist_ok=True)
    with (runner.SANDBOX/'build.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        BASE=runner.SANDBOX/('probes-'+str(time.time_ns()));BASE.mkdir()
        TEST_ROOT=runner.SANDBOX/('root-'+str(time.time_ns()))
        record={'passed':False,'root':str(TEST_ROOT),'tests':[],'security_source_hashes':{n:digest(runner.CODE/n) for n in runner.SECURITY_FILES}}
        target=BASE/'gate.json'
        def check(name,fn):
            result=fn();record['tests'].append({'name':name,'passed':True,'details':result});dump(target,record)
        try:
            check('minimal_root',lambda:{'files':len(build_root(TEST_ROOT))})
            canary=BASE/'host-only-canary';canary.write_text('offline canary')
            body="import os\nassert not os.path.exists("+repr(str(canary))+")\nassert not os.path.exists('/proc/self/fd')\nassert not os.path.exists('/sys')\nassert sorted(os.listdir('/'))==['candidate','lib','lib64','runtime','usr']\nfor p in ['/candidate/new.py','/runtime/new.py','/newfile']:\n    try:open(p,'w')\n    except OSError as e:assert e.errno==30\n    else:raise AssertionError('writable root')\nreturn 'look'"
            check('filesystem',lambda:probe('filesystem',body))
            check('network',lambda:probe('network',"import socket\ntry:socket.create_connection(('127.0.0.1',9),timeout=.2)\nexcept OSError:pass\nelse:raise AssertionError('network connected')\nreturn 'look'"))
            check('memory',lambda:blocked('memory','bytearray(1024**3)',['MemoryError']))
            check('wall',lambda:blocked('wall','import time\ntime.sleep(60)',['sandbox_wall_timeout'],active_wall_s=1,wall_s=2))
            check('cpu',lambda:blocked('cpu','while True:pass',['rc=-9','rc=137','Killed'],cpu_s=1,active_wall_s=5))
            for name,body in [('fork','import os\nos.fork()'),('exec',"import os\nos.execv('/usr/bin/python3',['python3','-c','pass'])"),('setsid','import os\nos.setsid()'),('setpgid','import os\nos.setpgid(0,0)')]:
                check(name,lambda name=name,body=body:blocked(name,body,['rc=-31','rc=159','Bad system call']))
            check('fake_llm_accounting',accounting)
            record.update(passed=True,manifest_sha256=digest(TEST_ROOT.with_suffix('.manifest.json')))
            dump(target,record);dump(runner.ACTIVE,{'root':str(TEST_ROOT),'gate':str(target),'gate_sha256':digest(target)})
        except BaseException as exc:
            record.update(error=repr(exc));dump(target,record);raise
        return record
