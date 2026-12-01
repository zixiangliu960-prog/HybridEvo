"""Standalone ScienceWorld evaluation entry with private-thought host proxy and template checks."""
import json,time,statistics
from pathlib import Path
from ..io import dump,load
from ..config import current
from ..envs.scienceworld import Environment
from ..envs.scienceworld_proxy import Proxy,BudgetError
from ..sandbox.runner import Sandbox,SandboxError

def evaluate(source,tasks,out,group='hybrid'):
    """Evaluate a materialized harness on ScienceWorld tasks (sealed official test splits rejected)."""
    out=Path(out);rows=[]
    for task in tasks:
        if task['split']=='test':raise ValueError('Official test split sealed')
        folder=out/'episodes'/(task['task_id']+'-'+str(task['variation']));folder.mkdir(parents=True,exist_ok=True)
        if (folder/'result.json').exists():rows.append(load(folder/'result.json'));continue
        env=box=proxy=None;row={'task':task,'steps':0,'advice_violations':0,'invalid_actions':0};private=group=='hybrid'
        with (folder/'trace.jsonl').open('x') as f:
            def record(e):f.write(json.dumps(e,ensure_ascii=False)+'\n');f.flush()
            try:
                env=Environment(task,'evaluation')
                principles=(Path(source)/'principles.md').read_text() if private else ''
                knowledge=load(Path(source)/'knowledge.json') if private else []
                text=('Permanent principles:\n'+principles if principles else '')+('\nTask knowledge (all entries):\n'+json.dumps(knowledge,ensure_ascii=False,separators=(',',':')) if knowledge else '')
                proxy=Proxy(env.goal,record,{},private,text)
                def state():
                    s=env.state()
                    if not private:
                        s['goal']=env.goal;obs=json.loads(s['observation']);obs['goal']=env.goal;s['observation']=json.dumps(obs,ensure_ascii=False)
                    return s
                box=Sandbox(source,proxy);box.call('reset',**state())
                while not env.done:
                    core={k:v for k,v in state().items() if k!='goal'};before=proxy.calls
                    action=box.call('act',**core)
                    if group!='unconstrained' and (proxy.calls<=before or (action and action not in (proxy.last_raw or ''))):
                        row['advice_violations']+=1;raise BudgetError('advice_violation')
                    result=env.step(action);record({'kind':'step',**result,'object_audit':env.object_audit})
                    row['steps']=env.steps;row['invalid_actions']+=not result['valid']
                row['status']='complete'
            except (BudgetError,SandboxError) as exc:row.update(status='candidate_error',reason=str(exc))
            finally:
                if proxy:row.update(proxy.usage,model_calls=proxy.calls)
                if env:row.update(raw_score=env.info['score'],score=max(0,min(100,env.info['score'])),success=env.info['score']>=100)
                if box:box.close()
                if env:env.close()
        dump(folder/'result.json',row);rows.append(row)
    summary={'n':len(rows),'success_rate':statistics.mean(r['success'] for r in rows),'score':statistics.mean(r['score'] for r in rows)}
    dump(out/'results.json',rows);dump(out/'summary.json',summary);return summary
