import json,hashlib,time
from pathlib import Path
from ..models import Client
from ..harness.package import package,parent_summary
from ..io import load,dump
from .single import ProposalError,no_leak,parse_flat,http_json
from .traces import train_examples
PROMPTS=Path(__file__).parent/'prompts'
FLAT=(PROMPTS/'flat-contract.txt').read_text()
RULES=(PROMPTS/'scoring.txt').read_text()
ADVICE=(PROMPTS/'decision-constraint.txt').read_text()
FLASH='configured'
def build_messages(parent,history,group,direction,eligible=None,feedback=None):
    first=Path(parent['evals'][0]);summary=parent_summary(parent)
    train=summary['train'];train['types']={k:v for k,v in train['types'].items() if v['n']}
    clean=[{k:r[k] for k in ('round','hypothesis','train_success','accepted','reason')} for r in history]
    data={'parent_files':package(Path(parent['source']),group)['files'],'parent_train_mean':train,
          'training_history':clean,'recent_five_rejected':[r for r in clean if not r['accepted']][-5:],
          'training_examples':train_examples(first),'requested_direction':direction,
          'trusted_resolver_source':(Path(__file__).parents[1]/'harness/resolver.py').read_text()}
    if eligible is not None:data['eligible_ids']=eligible
    if feedback:data['smoke_error_feedback']=feedback
    assert eligible is None
    system=FLAT+RULES+(ADVICE if group=='constrained' else '')
    if direction=='explore':system+='\nPropose a DIFFERENT direction from the five recent rejected hypotheses. In hypothesis explicitly state how this idea differs. Do not merely reword the same failed trigger.'
    elif direction=='improve':system+='\nImprove the current parent with your strongest concrete hypothesis.'
    while True:
        prompt=[{'role':'system','content':system},{'role':'user','content':json.dumps(data,ensure_ascii=False)}]
        serialized=json.dumps(prompt,ensure_ascii=False);checked=no_leak(serialized)
        count=http_json(FLASH+'/tokenize',{'model':Client('proposer').model,'messages':prompt,'add_generation_prompt':True,'chat_template_kwargs':{'enable_thinking':False}})['count']
        if count<=58000:return prompt,{'input_tokens':count,'held_out_markers_checked':checked,'prompt_sha256':hashlib.sha256(serialized.encode()).hexdigest()}
        if data['training_examples']:data['training_examples'].pop()
        else:raise ProposalError('parent_history_exceed_input_limit')

def propose(parent,history,out,seed,group,direction,eligible=None,feedback=None):
    out.mkdir(parents=True,exist_ok=True)
    def parse(text):
        value=parse_flat(text)
        if any(n.split('/')[0] in ('rsi_resolve.py','_v2_impl.py','rsi_resolve','_v2_impl') for n in value['files']):raise ProposalError('Reserved framework/helper filename')
        return value
    if (out/'proposal.json').exists():return parse(json.dumps(load(out/'proposal.json')))
    if (out/'prompt.json').exists():prompt=load(out/'prompt.json')
    else:
        prompt,checks=build_messages(parent,history,group,direction,eligible,feedback);dump(out/'prompt.json',prompt);dump(out/'prompt-audit.json',checks)
    saved=out/'response-1.json'
    if saved.exists():entry=load(saved)
    else:
        payload={'model':Client('proposer').model,'messages':prompt,'temperature':0.9,'max_tokens':16384,'seed':seed,'stream':False,'chat_template_kwargs':{'enable_thinking':False},'response_format':{'type':'json_object'}}
        tick=time.time();response=http_json(FLASH+'/v1/chat/completions',payload,timeout=300)
        entry={'started_unix':tick,'finished_unix':time.time(),'request':payload,'response':response,'usage':response.get('usage')};dump(saved,entry)
    u=entry.get('usage') or {}
    if not all(type(u.get(k)) is int and u[k]>=0 for k in ('prompt_tokens','completion_tokens','total_tokens')) or u['total_tokens']!=u['prompt_tokens']+u['completion_tokens'] or u['prompt_tokens']>60000:raise RuntimeError('Invalid proposer usage')
    try:value=parse(entry['response']['choices'][0]['message']['content'])
    except (ValueError,TypeError,KeyError) as e:
        dump(out/'parse-error.json',{'error':str(e)});raise ProposalError(str(e))
    dump(out/'proposal.json',value);return value
