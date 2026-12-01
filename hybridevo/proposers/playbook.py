import argparse,difflib,hashlib,json,os,time
from pathlib import Path
from ..io import dump,load,digest
from ..config import current
from ..models import Client
SYSTEM=(Path(__file__).parent/'prompts/playbook-synthesis.txt').read_text()
def http_json(url,payload,timeout=300):return Client('proposer').request('/tokenize' if url.endswith('/tokenize') else '/v1/chat/completions',payload,timeout)
def collect(hyp_limit=1000, diff_limit=700):
    used = {}; rows = []
    def read(p):
        p = Path(p).resolve()
        assert any(p.is_relative_to(r.resolve()) for r in ROOTS), str(p)
        assert '/round-' in str(p) and p.suffix == '.json', str(p)
        used[str(p.relative_to(ROOT))] = digest(p)
        return load(p)
    def score(p, split):
        if not p or not Path(p).exists(): return None
        d = read(p).get(split, {})
        return {'success': d.get('success'), 'n': d.get('n')} if d.get('n') else None
    def candidate(cd, parent, hypothesis, accepted, reasons, seed, round_id, parent_train):
        summary = read(cd/'train/summary.json') if (cd/'train/summary.json').exists() else None
        val = score(cd/'val/summary.json', 'val')
        pv = parent.get('val')
        # Only chain-owned monitoring records, never a baseline or evaluation pool.
        parent_val = score(Path(pv)/'summary.json','val') if pv and any(Path(pv).is_relative_to(r) for r in ROOTS) else None
        prop = read(cd/'proposer/proposal.json') if (cd/'proposer/proposal.json').exists() else None
        error = None
        if (cd/'result.json').exists():
            own = read(cd/'result.json'); error = own.get('error')
        diff = {}
        if prop and (cd/'proposer/prompt.json').exists():
            messages = read(cd/'proposer/prompt.json')
            old = json.loads(messages[-1]['content'])['parent_files']
            for name, content in prop['files'].items():
                lines = list(difflib.unified_diff(old.get(name,'').splitlines(),content.splitlines(),n=1))
                raw = '\n'.join(lines)
                # Same deterministic head/tail rule for every candidate and file.
                excerpt = raw if len(raw)<=diff_limit else raw[:diff_limit//2]+'\n[中段按统一规则截断]\n'+raw[-diff_limit//2:]
                diff[name] = {'diff_chars':len(raw),'excerpt':excerpt,'added_lines':sum(x.startswith('+') and not x.startswith('+++') for x in lines),'removed_lines':sum(x.startswith('-') and not x.startswith('---') for x in lines)}
        train = summary['train']['success'] if summary else None
        rerun = score(cd/'rerun/summary.json','train')
        return {'seed':seed,'round':round_id,'hypothesis':(hypothesis or (prop or {}).get('hypothesis',''))[:hyp_limit],
                'search_success':train,'search_n':50 if summary else None,'parent_search_mean':parent_train,
                'search_delta':train-parent_train if train is not None and parent_train is not None else None,
                'rerun':rerun,'validation':val,'parent_validation':parent_val,
                'validation_delta':val['success']-parent_val['success'] if val and parent_val else None,
                'accepted':accepted,'reason':reasons,'check_error':error,
                'episode_errors':summary.get('errors',{}) if summary else None,
                'advice_violations':summary.get('advice_violations') if summary else None,'change_diff':diff}
    for seed, folder in enumerate(ROOTS,1):
        assert len(list(folder.glob('round-*/result.json')))==20
        for number in range(1,21):
            rd=folder/f'round-{number:03d}'; fast=read(rd/'result.json')
            for c in fast['candidates']:
                chosen=c['index']==fast.get('selected')
                reasons=fast.get('reasons',[]) if chosen else ['not_selected']
                rows.append(candidate(rd/f"candidate-{c['index']}",fast['parent_before'],c.get('hypothesis'),bool(chosen and fast['accepted']),reasons,seed,str(number)+'.'+str(c['index']),fast['parent_train_mean']))
            sp=rd/'slow/result.json'
            if sp.exists():
                slow=read(sp)
                for a in slow['attempts']:
                    cd=rd/'slow'/f"attempt-{a['attempt']:02d}"
                    parent=slow['parent_before']; sources=[Path(x)/'summary.json' for x in parent['evals']]
                    vals=[score(p,'train')['success'] for p in sources if p.exists() and any(p.is_relative_to(r) for r in ROOTS)]
                    parent_train=sum(vals)/len(vals) if vals else None
                    rows.append(candidate(cd,parent,slow.get('hypothesis'),bool(a.get('accepted')), [a['error']] if a.get('error') else slow['reason'],seed,f'{number}-slow.{a["attempt"]}',parent_train))
    return {'schema':'raw-evolution-only-v1','notes':'search=50; validation=36 (monitor only). Hypotheses and deterministic truncated diffs are raw proposal records. No held-out pool data or human interpretation.', 'compression':{'hypothesis_chars':hyp_limit,'diff_chars_per_file':diff_limit},'records':rows}, used

def generate():
    global ROOT,ROOTS,OUT,FLASH,MODEL
    c=current();ROOT=Path(c.get('playbook_input_root','.')).resolve();ROOTS=[(ROOT/p).resolve() for p in c['playbook_chain_roots']]
    if len(ROOTS)!=6 or any(not p.is_relative_to(ROOT) for p in ROOTS):raise ValueError('Exactly six explicit chain roots required')
    OUT=Path(c['run_dir'])/'handbook';FLASH='configured';MODEL=Client('proposer').model
    os.umask(0o077); OUT.mkdir(parents=True,exist_ok=True)
    assert not (OUT/'frozen.json').exists(), 'Already frozen; no regeneration'
    assert not (OUT/'generation-response.json').exists(), 'Successful generation already recorded; do not regenerate'
    for h,d in [(1000,60),(800,50),(650,40),(450,30),(300,20),(150,10)]:
        data,used=collect(h,d)
        columns=['seed','round','hypothesis','search_success','parent_search_mean','search_delta','rerun','validation','parent_validation','validation_delta','accepted','reason','check_error','episode_errors','advice_violations','change_diff']
        compact=[]
        for row in data['records']:
            row['change_diff']={k:[v['added_lines'],v['removed_lines'],v['excerpt'] if k=='core.py' else ''] for k,v in row['change_diff'].items() if v['diff_chars']}
            for k in ('rerun','validation','parent_validation'):
                if row[k]:row[k]=[row[k]['success'],row[k]['n']]
            row['reason']=[str(x)[:300] for x in row['reason']]
            row['check_error']=str(row['check_error'])[:300] if row['check_error'] else None
            compact.append([row[k] for k in columns])
        data['columns']=columns;data['records']=compact;data['notes']+=' change_diff values: [added lines, removed lines, uniform head/tail excerpt for core.py]; language files use line counts only.'
        prompt=[{'role':'system','content':SYSTEM},{'role':'user','content':json.dumps(data,ensure_ascii=False,separators=(',',':'))}]
        count=http_json(FLASH+'/tokenize',{'model':MODEL,'messages':prompt,'add_generation_prompt':True,'chat_template_kwargs':{'enable_thinking':False}})['count']
        if count<=58000: break
    assert count<=58000,count
    dump(OUT/'input-records.json',data);dump(OUT/'input-manifest.json',{'allowed_roots':[str(p.relative_to(ROOT)) for p in ROOTS],'files':used,'input_tokens':count,'records':len(data['records']),'compression':data['compression']})
    dump(OUT/'generation-prompt.json',prompt)
    payload={'model':MODEL,'messages':prompt,'temperature':0,'seed':20261124,'max_tokens':800,'stream':False,'chat_template_kwargs':{'enable_thinking':False}}
    dump(OUT/'generation-request.json',payload)
    started=time.time()
    response=http_json(FLASH+'/v1/chat/completions',payload,timeout=300)
    dump(OUT/'generation-response.json',{'started_unix':started,'finished_unix':time.time(),'response':response})
    choice=response['choices'][0]; assert choice['finish_reason']=='stop',choice['finish_reason']
    text=choice['message']['content'].strip()+'\n'
    lines=[x for x in text.splitlines() if x.strip()]
    import re
    assert 1<=len(lines)<=15 and all(re.match(r'^\d+[.、)]\s*',x) for x in lines),lines
    tokens=http_json(FLASH+'/tokenize',{'model':MODEL,'prompt':text,'add_special_tokens':False})['count']
    assert tokens<=800,tokens
    (OUT/'playbook.md').write_text(text)
    manifest={'frozen_unix':time.time(),'model':MODEL,'endpoint':FLASH,'handbook_sha256':digest(OUT/'playbook.md'),'handbook_tokens':tokens,'items':len(lines),'generation_calls':1,'usage':response.get('usage'),'files':{p.name:digest(p) for p in OUT.iterdir() if p.is_file() and p.name!='frozen.json'}}
    dump(OUT/'frozen.json',manifest)
    print(json.dumps(manifest,ensure_ascii=False),flush=True);print(text,flush=True)
