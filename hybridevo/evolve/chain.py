"""Main evolution chain: per-round improve/explore search and 5-round consolidation.

Each round proposes two candidates from the same parent on search-split traces,
evaluates them in fresh OS sandboxes, and updates the parent only on verified
search gains (monitoring evaluations are drained separately and never select).
Every fifth round in hybrid mode runs ``integrate()`` to distill task experience
into reusable principles or compact mechanism code under a separate rule.
"""
import argparse,ast,difflib,fcntl,os,time
from pathlib import Path
from ..io import load,dump,emit
from ..config import current
from ..harness.package import package,materialize,reference,parent_summary,parent_outcomes,content_stats,inspect
from ..sandbox.runner import SandboxError
from ..proposers.single import ProposalError
from ..proposers import single,coding
from ..eval.engine import Evaluator,tasks,SEEN
from . import policy
from .policy import new_mechanisms,acceptance
ERRORS=(ProposalError,SandboxError,ValueError,TypeError,KeyError,AssertionError,SyntaxError)
proposal=single

def meta(source,group):return {k:v for k,v in package(source,group).items() if k!='files'}
def build_candidate(parent,group,value):return value['files']
def selected_tasks(dataset,split):return tasks(split)
def validation(engine,source,out,group,scheduled):
    if str(out) not in scheduled:engine.submit(source,out,'val',group);scheduled.add(str(out))

def fast(number,rd,parent,history,engine,conf,scheduled):
    """Run one search round: propose improve/explore candidates, evaluate, and gate update."""
    group=conf['group'];candidates=[]
    if (rd/'result.json').exists():result=load(rd/'result.json')
    else:
        ps=parent_summary(parent);baseline=parent_outcomes(parent)
        for index,direction in enumerate(('improve','explore'),1):
            cd=rd/f'candidate-{index}'
            if (cd/'result.json').exists():candidate=load(cd/'result.json')
            else:
                candidate={'index':index,'direction':direction,'hypothesis':'','operation':'flat','summary':None,'error':None,'started_unix':time.time()}
                try:
                    value=proposal.propose(parent,history,cd/'proposer',conf['seed'],group,direction)
                    candidate.update(hypothesis=value['hypothesis'],operation=value.get('operation','flat'),patch_id=value.get('patch_id'))
                    source=materialize(cd/'source',build_candidate(parent,group,value),group)
                    candidate.update(source=str(source),package=meta(source,group))
                    candidate['patch_metadata']=inspect(source,group)
                    candidate['summary']=engine.submit(source,cd/'train','train',group).finish()
                except ERRORS as exc:candidate['error']=type(exc).__name__+': '+str(exc)[:1500]
                candidate['finished_unix']=time.time();dump(cd/'result.json',candidate)
            candidates.append(candidate)
        chosen=policy.choose(candidates)
        result={'round':number,'parent_before':parent,'parent_train_mean':ps['train']['success'],'candidates':candidates,'selected':chosen['index'] if chosen else None,'accepted':False,'reasons':[],'parent_after':parent,'rerun':None}
        if chosen:
            cd=rd/f"candidate-{chosen['index']}";first=chosen['summary'];s1=first['train']['success']
            reasons=(['advice_violation'] if group!='unconstrained' and first.get('advice_violations',0) else [])
            branch=policy.score_branch(ps['train']['success'],s1);result['score_branch']=branch
            evals=[cd/'train'];s2=None
            if not reasons and branch=='rerun':
                second=engine.submit(Path(chosen['source']),cd/'rerun','train',group).finish();evals.append(cd/'rerun')
                result['rerun']=second;s2=second['train']['success']
                if group!='unconstrained' and second['advice_violations']:reasons.append('advice_violation_on_rerun')
            passed,score_reason=policy.score_accept(ps['train']['success'],s1,s2)
            if not passed:reasons.append(score_reason)
            result['accepted']=not reasons;result['reasons']=reasons or [score_reason]
            if result['accepted']:result['parent_after']=reference(chosen['source'],evals,cd/'val')
        else:result['reasons']=['both_candidates_invalid']
        result['finished_unix']=time.time();dump(rd/'result.json',result)
    if result['selected']:
        cd=rd/f"candidate-{result['selected']}";chosen=next(c for c in result['candidates'] if c['index']==result['selected'])
        validation(engine,Path(chosen['source']),cd/'val',group,scheduled)
    for cand in result['candidates']:
        selected=cand['index']==result['selected'];accepted=selected and result['accepted']
        reason='; '.join(result['reasons']) if selected else (cand['error'] or 'not_selected_by_first_score_and_package')
        history.append({'round':f"{number}.{cand['index']}",'hypothesis':cand['hypothesis'],'train_success':cand['summary']['train']['success'] if cand.get('summary') else None,'accepted':accepted,'reason':reason})
    return result['parent_after'],result
def smoke_tasks(dataset):
    allrows=selected_tasks(dataset,'train');chosen=[]
    for typ,n in [('pick_and_place_simple',2),('pick_clean_then_place_in_recep',2),('pick_heat_then_place_in_recep',1)]:chosen.extend([t for t in allrows if t['task_type']==typ][:n])
    return chosen

def integrate(number,sd,parent,history,engine,conf,scheduled,forced=False):
    """Run periodic consolidation: 5-task smoke check (up to 2 retries) and compression gate."""
    sd=Path(sd)
    if (sd/'result.json').exists():return load(sd/'result.json')
    before=content_stats(parent['source'],'hybrid',conf['port']);files=package(parent['source'],'hybrid')['files']
    result={'round':number,'parent_before':parent,'parent_after':parent,'forced':forced,'accepted':False,'attempts':[],'reason':[],'package_before':before};feedback=[]
    for attempt in range(1,4):
        ad=sd/f'attempt-{attempt:02d}';entry={'attempt':attempt}
        try:
            value=proposal.propose(parent,history,ad/'proposer',conf['seed'],'hybrid','integrate',feedback=feedback)
            source=materialize(ad/'source',value['files'],'hybrid');after=inspect(source,'hybrid',conf['port'])
            smoke=engine.submit(source,ad/'smoke','train','hybrid',selected=smoke_tasks(conf['data'])).finish()
            errors=policy.smoke_errors(load(ad/'smoke/results.json'));entry.update(smoke=smoke,smoke_errors=errors)
            if errors:raise ProposalError('smoke_errors: '+json.dumps(errors))
        except ERRORS as exc:
            entry.update(error=str(exc)[:2000],retry=attempt<3);result['attempts'].append(entry);dump(ad/'result.json',entry)
            feedback=[{'error':entry['error'],'previous_files':value['files'] if 'value' in locals() else None}];result['reason']=['smoke_or_structure_failed'];continue
        mechanisms=new_mechanisms(files['core.py'],value['files']['core.py'])
        summary=None if forced else engine.submit(source,ad/'train','train','hybrid').finish()
        passed,reasons=acceptance(parent_summary(parent)['train']['success'],summary['train']['success'] if summary else 0,before['language_tokens'],after['language_tokens'],mechanisms,summary.get('advice_violations',0) if summary else 0,forced)
        ref=reference(source,[ad/'train'] if summary else parent['evals'],ad/'val' if not forced else None)
        result.update(accepted=passed,reason=reasons or ['forced_structurally_valid' if forced else 'integration_accepted'],hypothesis=value['hypothesis'],package_after=after,new_mechanism_ast_nodes=mechanisms,summary=summary,candidate=ref)
        if passed:result['parent_after']=ref
        entry['accepted']=passed;result['attempts'].append(entry);dump(ad/'result.json',entry)
        diffs={n:''.join(difflib.unified_diff(files[n].splitlines(True),value['files'][n].splitlines(True),fromfile='before/'+n,tofile='after/'+n)) for n in files};dump(sd/'package-diff.json',diffs)
        if not forced:validation(engine,source,ad/'val','hybrid',scheduled)
        break
    result['finished_unix']=time.time();dump(sd/'result.json',result);return result

def run():
    """Execute a locked evolution chain for the configured rounds and return the final parent."""
    global proposal
    c=current();proposal=coding if c.get('proposer_kind','single')=='coding' else single
    group=c['representation'];assert group in ('hybrid','constrained','unconstrained')
    if proposal is coding and group=='constrained':raise ValueError('Frozen coding protocol supports hybrid and unconstrained conditions')
    folder=Path(c['run_dir'])/'chains'/('seed-'+str(c['seed']));folder.mkdir(parents=True,exist_ok=True)
    with (folder/'chain.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        engine=Evaluator();history=[];scheduled=set()
        source=folder/'initial/source'
        if not source.exists():
            base=Path(c.get('initial_harness','baselines/initial'))
            materialize(source,package(base,group)['files'],group)
        inspect(source,group);engine.submit(source,folder/'initial/eval','train',group).finish()
        parent=reference(source,[folder/'initial/eval'])
        conf={'group':group,'seed':c['seed'],'port':None,'data':'template'}
        try:
            for number in range(1,c['rounds']+1):
                if (Path(c['run_dir'])/'STOP').exists():raise SystemExit('Stop requested')
                rd=folder/f'round-{number:03d}';rd.mkdir(exist_ok=True)
                parent,result=fast(number,rd,parent,history,engine,conf,scheduled)
                if group=='hybrid' and policy.integration_due(number):
                    slow=integrate(number,rd/'slow',parent,history,engine,conf,scheduled);parent=slow['parent_after']
                    history.append({'round':str(number)+'-slow','hypothesis':slow.get('hypothesis','integration failed'),'train_success':parent_summary(parent)['train']['success'],'accepted':slow['accepted'],'reason':';'.join(slow['reason'])})
                engine.drain();dump(folder/'status.json',{'round':number,'parent':parent});dump(folder/'history.json',history)
                emit('round_complete',round=number,accepted=result['accepted'])
            engine.drain(True);dump(folder/'complete.json',{'rounds':c['rounds'],'parent':parent})
            return parent
        finally:engine.close()
