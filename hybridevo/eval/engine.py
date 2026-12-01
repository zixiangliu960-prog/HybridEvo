"""Fresh sandbox per episode; validation results never enter candidate selection."""
import json,time,threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from ..config import current
from ..io import load,dump
from ..models import Client
from ..harness.package import package
from ..harness.proxy import Proxy,BudgetError
from ..harness.runtime import KnowledgeProxy,HiddenSandbox
from ..harness.resolver import advice
from ..sandbox.runner import Sandbox,SandboxError,verify_gate
SEEN={'pick_and_place_simple','pick_clean_then_place_in_recep','pick_heat_then_place_in_recep'}

def tasks(split):
    c=current()
    if c['environment']=='fixture':
        return [{'id':f'{split}:{i:04d}','split':split,'task_type':t} for i,t in enumerate(['pick_and_place_simple','pick_clean_then_place_in_recep'][:c.get('fixture_episodes',2)])]
    key={'train':'search_manifest','val':'validation_manifest'}.get(split,'evaluation_manifest')
    rows=load(c[key]);rows=rows.get('games',rows) if isinstance(rows,dict) else rows
    if any(t.get('split')=='test' for t in rows):raise ValueError('Official test data is sealed')
    return rows

def episode(task,source,out,group):
    """Run one ALFWorld or fixture episode inside a fresh OS sandbox with action provenance checks."""
    c=current();folder=Path(out)/'episodes'/task['id'].replace(':','_');folder.mkdir(parents=True,exist_ok=True)
    cached=folder/'result.json'
    if cached.exists():
        saved=load(cached)
        if saved.get('status')!='complete':raise RuntimeError('Prior infrastructure failure requires explicit reconciliation')
        return saved
    row={**task,'success':False,'status':'running','steps':0,'invalid_actions':0,'loop_visits':0,'advice_violations':0,'failure_reason':None,'model_action_steps':0}
    trace=folder/'trace.jsonl';row['trace']=str(trace.relative_to(out));env=None;sb=None;outputs=[];started=time.time();visits=Counter()
    with trace.open('x') as f:
        def record(e):
            if e.get('kind')=='model_call' and e.get('status')=='ok':outputs.append(e['response']['choices'][0]['message']['content'])
            f.write(json.dumps(e,ensure_ascii=False)+'\n');f.flush()
        proxy=(KnowledgeProxy if group=='hybrid' else Proxy)(Client('executor'),record)
        try:
            if c['environment']=='fixture':
                from ..envs.fixture import Environment
                env=Environment(task);state=env.reset()
            elif c['environment']=='alfworld':
                from ..envs.alfworld import open_env,ENV_LOCK
                env=open_env(Path(c['data_dir'])/task['gamefile'],42)
                with ENV_LOCK:state=env.reset()
            else:raise ValueError('Use the ScienceWorld evaluation entry for template actions')
            goal=state.feedback.split('Your task is to:',1)[-1].strip()
            record({'kind':'reset','goal':goal,'observation':state.feedback,'admissible_actions':list(state.admissible_commands)})
            sb=(HiddenSandbox if group=='hybrid' else Sandbox)(source,proxy)
            sb.call('reset',goal=goal,observation=state.feedback,admissible_actions=list(state.admissible_commands))
            for turn in range(1,51):
                actions=list(state.admissible_commands);before=proxy.calls;outputs.clear()
                action=sb.call('act',observation=state.feedback,admissible_actions=actions);row['steps']=turn
                checked=advice(action,outputs[-1] if outputs else '',actions,proxy.calls-before,constrained=group!='unconstrained')
                row['model_action_steps']+=bool(proxy.calls-before)
                record({'kind':'advice_check','step':turn,**checked})
                if checked['violation']:
                    row['advice_violations']+=1;raise SandboxError('advice_constraint: '+checked['reason'])
                row['invalid_actions']+=action not in actions;visits[(state.feedback,action)]+=1;row['loop_visits']+=visits[(state.feedback,action)]>1
                if c['environment']=='alfworld':
                    with ENV_LOCK:state,reward,done=env.step(action)
                else:state,reward,done=env.step(action)
                record({'kind':'step','step':turn,'action':action,'admissible':action in actions,'observation':state.feedback,'won':bool(state.won),'done':bool(done),'core_model_calls':proxy.calls-before})
                if state.won:row['success']=True;break
                if done:break
            if not row['success']:row['failure_reason']='step_limit' if row['steps']==50 else 'environment_done'
            row['status']='complete'
        except (BudgetError,SandboxError,ValueError,TypeError,KeyError) as exc:
            row.update(status='complete',failure_reason=str(exc))
            if str(exc) in ('unknown_usage','inconsistent_usage','invalid_tokenizer_count','server_input_count_exceeds_budget'):row['status']='infrastructure_error'
        except Exception as exc:row.update(status='infrastructure_error',failure_reason=f'{type(exc).__name__}: {exc}')
        finally:
            if sb:sb.close()
            if env:
                if c['environment']=='alfworld':
                    with ENV_LOCK:env.close()
                else:env.close()
            row.update(proxy.usage,model_calls=proxy.calls,started_unix=started,finished_unix=time.time(),wall_s=time.time()-started)
            record({'kind':'episode_result',**row});dump(cached,row)
    if row['status']!='complete':raise RuntimeError(row['failure_reason'])
    return row

def summarize(rows):
    """Aggregate split/level metrics; L2 applies the 152-game clean pool while preserving all cost records."""
    result={'advice_violations':sum(r.get('advice_violations',0) for r in rows),'errors':dict(Counter(r['failure_reason'] for r in rows if r.get('failure_reason')))}
    for split in ('train','val','eval'):
        rr=[r for r in rows if r.get('split')==split];types={}
        for typ in sorted({r['task_type'] for r in rr}):
            a=[r for r in rr if r['task_type']==typ];types[typ]={'n':len(a),'success':sum(r['success'] for r in a)}
        result[split]={'n':len(rr),'success':sum(r['success'] for r in rr),'types':types}
    result['cost']={k:sum(r.get(k,0) for r in rows) for k in ('steps','model_calls','total_tokens')}
    if any(r.get('level') for r in rows):
        from .metrics import clean_language
        levels={}
        for level in ('L1','L2','L3'):
            subset=[r for r in rows if r.get('level')==level]
            if not subset:continue
            raw_n=len(subset)
            if level=='L2':subset=clean_language(subset,current().get('clean_manifest','data/alfworld/L2_clean.json'))
            levels[level]={'n':len(subset),'raw_n':raw_n,'success':sum(r['success'] for r in subset),'success_rate':sum(r['success'] for r in subset)/len(subset)}
        result['levels']=levels
    return result

class Job:
    def __init__(self,selected,source,out,group):
        self.selected=selected;self.source=Path(source);self.out=Path(out);self.group=group;self.value=None
        config={'candidate_sha256':package(source,group)['sha256'],'group':group,'task_ids':[t['id'] for t in selected]}
        marker=self.out/'config.json'
        if marker.exists():
            if load(marker)!=config:raise ValueError('Cached evaluation configuration changed')
        else:dump(marker,config)
    def done(self):return self.value is not None
    def finish(self):
        if self.value is None:
            with ThreadPoolExecutor(max_workers=current().get('episode_workers',1)) as pool:rows=list(pool.map(lambda t:episode(t,self.source,self.out,self.group),self.selected))
            self.value=summarize(rows);dump(self.out/'results.json',rows);dump(self.out/'summary.json',self.value)
        return self.value
class Evaluator:
    def __init__(self,*args,**kwargs):self.jobs=[]
    def submit(self,source,out,split,kind='hybrid',selected=None):
        verify_gate();job=Job(selected if selected is not None else tasks(split),source,out,kind);self.jobs.append(job);return job
    def drain(self,block=False):
        for j in list(self.jobs):
            if block or j.done():j.finish();self.jobs.remove(j)
    def close(self):self.drain(True)
