import hashlib,json,time,copy
from pathlib import Path,PurePosixPath
from ..config import current
from ..models import Client
from ..io import load,dump
from ..harness.package import package,parent_summary
from .traces import train_examples
PROMPTS=Path(__file__).parent/'prompts'
K_CONTRACT=(PROMPTS/'hybrid-contract.txt').read_text()
INTEGRATE=(PROMPTS/'integration.txt').read_text()
FLASH='configured'
class ProposalError(ValueError):pass

def no_leak(text):
    markers=current().get('held_out_markers',[])
    for marker in markers:
        if marker and marker in text:raise ProposalError('held_out_identifier_in_prompt')
    return len(markers)
def http_json(url,payload=None,timeout=300):
    client=Client('proposer')
    return client.request('/tokenize' if url.endswith('/tokenize') else '/v1/chat/completions',payload,timeout)
def parse_flat(text):
    from .flat_parser import parse_flat as parse
    return parse(text)
def inject(messages,text):
    value=copy.deepcopy(messages)
    value[0]['content']+='\n\n<fixed_optimizer_experience_playbook>\n'+text+'</fixed_optimizer_experience_playbook>\n'
    return value
def parse(text):
    x=json.loads(text)
    if not isinstance(x,dict) or set(x)!={'hypothesis','files'} or not isinstance(x['hypothesis'],str) or not 1<=len(x['hypothesis'])<=4000:raise ProposalError('expected hypothesis/files')
    if set(x['files'])!={'core.py','principles.md','knowledge.json'} or not all(isinstance(s,str) for s in x['files'].values()):raise ProposalError('invalid hybrid files')
    if sum(len(s.encode()) for s in x['files'].values())>100000:raise ProposalError('source_package_too_large')
    no_leak(json.dumps(x,ensure_ascii=False));return x

def build_messages(parent,history,direction,feedback=None):
    summary=parent_summary(parent)['train'];summary['types']={k:v for k,v in summary['types'].items() if v['n']}
    clean=[{k:r[k] for k in ('round','hypothesis','train_success','accepted','reason')} for r in history]
    data={'parent_files':package(parent['source'],'hybrid')['files'],'parent_train_mean':summary,'training_history':clean,'recent_five_rejected':[r for r in clean if not r['accepted']][-5:],'training_examples':train_examples(Path(parent['evals'][0])),'requested_direction':direction,'trusted_resolver_source':(Path(__file__).parents[1]/'harness/resolver.py').read_text()}
    if feedback:data['smoke_error_feedback']=feedback
    system=K_CONTRACT+(INTEGRATE if direction=='integrate' else '')
    if direction=='explore':system+='\nPropose a DIFFERENT direction from the five recent rejected hypotheses. In hypothesis explicitly state how this idea differs. Do not merely reword the same failed trigger.'
    elif direction=='improve':system+='\nImprove the current parent with your strongest concrete hypothesis.'
    while True:
        prompt=[{'role':'system','content':system},{'role':'user','content':json.dumps(data,ensure_ascii=False)}]
        if current().get('playbook_enabled',False):prompt=inject(prompt,Path(current().get('playbook_path',Path(__file__).parent/'playbook.md')).read_text())
        text=json.dumps(prompt,ensure_ascii=False);checked=no_leak(text)
        count=http_json(FLASH+'/tokenize',{'model':Client('proposer').model,'messages':prompt,'add_generation_prompt':True,'chat_template_kwargs':{'enable_thinking':False}})['count']
        if count<=58000:return prompt,{'input_tokens':count,'held_out_markers_checked':checked,'prompt_sha256':hashlib.sha256(text.encode()).hexdigest()}
        if data['training_examples']:data['training_examples'].pop()
        else:raise ProposalError('parent_history_exceed_input_limit')

def request(prompt,out,seed=1,max_tokens=16384,temperature=.9):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);path=out/'response-1.json'
    if path.exists():entry=load(path)
    else:
        payload={'model':Client('proposer').model,'messages':prompt,'temperature':temperature,'max_tokens':max_tokens,'seed':seed,'stream':False,'chat_template_kwargs':{'enable_thinking':False},'response_format':{'type':'json_object'}}
        start=time.time();response=http_json(FLASH+'/v1/chat/completions',payload,timeout=300)
        entry={'started_unix':start,'finished_unix':time.time(),'request':payload,'response':response,'usage':response.get('usage')};dump(path,entry)
    u=entry.get('usage') or {}
    if not all(type(u.get(k)) is int and u[k]>=0 for k in ('prompt_tokens','completion_tokens','total_tokens')) or u['total_tokens']!=u['prompt_tokens']+u['completion_tokens']:raise RuntimeError('Invalid proposer usage')
    return entry['response']['choices'][0]['message']['content']

def propose(parent,history,out,seed,group,direction,eligible=None,feedback=None):
    if group!='hybrid':
        from .single_flat import propose as flat_propose
        return flat_propose(parent,history,out,seed,group,direction,eligible,feedback)
    out=Path(out)
    if (out/'proposal.json').exists():return parse(json.dumps(load(out/'proposal.json')))
    if (out/'prompt.json').exists():prompt=load(out/'prompt.json')
    else:
        prompt,audit=build_messages(parent,history,direction,feedback);dump(out/'prompt.json',prompt);dump(out/'prompt-audit.json',audit)
    try:value=parse(request(prompt,out,seed))
    except (ValueError,TypeError,KeyError) as exc:raise ProposalError(str(exc)) from exc
    dump(out/'proposal.json',value);return value
