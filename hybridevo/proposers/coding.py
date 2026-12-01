import re,traceback,json,time,hashlib,types
from pathlib import Path
from ..io import load,dump
from ..config import current
from ..harness.package import package
from ..sandbox.tools import ToolBox,SandboxError,test_code
from .files import safe_files
from .single import ProposalError,no_leak,parse_flat
from . import single as kp
from . import single_flat as fp
from . import remote
LIMITS={'llm_calls':10,'tool_calls':10,'input_tokens':58000,'output_tokens':8192,'total_tokens':200000,'wall_s':900}
PROTOCOL=(Path(__file__).parent/'prompts/coding-agent.txt').read_text()
def bind(fn,**changes):return types.FunctionType(fn.__code__,{**fn.__globals__,**changes},fn.__name__,fn.__defaults__,fn.__closure__)
def changed(before,after):
    import difflib
    return {n:{'before_sha256':hashlib.sha256(before[n].encode()).hexdigest() if n in before else None,
               'after_sha256':hashlib.sha256(after[n].encode()).hexdigest() if n in after else None,
               'diff':''.join(difflib.unified_diff(before.get(n,'').splitlines(True),after.get(n,'').splitlines(True),fromfile=n,tofile=n))}
            for n in sorted(set(before)|set(after)) if before.get(n)!=after.get(n)}
def parse(files,hypothesis,group):
 selected={k:v for k,v in files.items() if k.endswith('.py')} if group=='unconstrained' else {k:files[k] for k in ('core.py','principles.md','knowledge.json')}
 if any(n.split('/')[0] in ('rsi_resolve.py','_v2_impl.py','rsi_resolve','_v2_impl') for n in selected):raise ProposalError('Reserved filename')
 return (kp.parse if group=='hybrid' else parse_flat)(json.dumps({'hypothesis':hypothesis,'files':selected}))

def context(parent,history,group,direction,out,feedback=None):
 builder=bind(kp.build_messages if group=='hybrid' else fp.build_messages,http_json=remote.legacy_http)
 prompt,audit=builder(parent,history,direction,feedback=feedback) if group=='hybrid' else builder(parent,history,group,direction,feedback=feedback)
 data=json.loads(prompt[1]['content']);directory=out/'history';directory.mkdir(parents=True,exist_ok=True)
 no_leak(json.dumps(data,ensure_ascii=False));dump(directory/'context.json',data)
 (directory/'rsi_resolve.py').write_text(data['trusted_resolver_source'])
 # Only this chain's completed fast candidates, never cross-chain or evaluation files.
 chain=next((p for p in out.parents if p.parent==Path(current()['run_dir'])/'chains'),None);historical=[]
 if chain:
  for p in sorted(chain.glob('round-*/candidate-*/result.json')):
   r=load(p)
   if not r.get('source'):continue
   item={'round':p.parent.parent.name,'candidate':r['index'],'hypothesis':r['hypothesis'],'files':package(r['source'],group)['files'],
         'search':r['summary']['train'] if r.get('summary') else None,'error':r.get('error')}
   if item['search']:item['search']['types']={k:v for k,v in item['search']['types'].items() if v['n']}
   no_leak(json.dumps(item,ensure_ascii=False));n=f'candidate-{p.parent.parent.name}-{r["index"]}.json';dump(directory/n,item);historical.append(n)
 contract=re.sub(r'Return ONLY a JSON object.*?Use Python 3\.10 and its standard library only\.',
 'Submitted candidate uses Python 3.10 standard library only and <=100000 source bytes.',prompt[0]['content'],flags=re.S)
 # Historical RULES mentioned validation as monitoring; it is disabled for this run.
 contract=contract.replace('Only the selected candidate is considered for acceptance and validation.','Only the selected candidate is considered for acceptance. No validation is run during evolution.')
 layout='core.py + principles.md + knowledge.json, original target isolation/advice/capacity rules' if group=='hybrid' else 'agent.py plus optional Python helpers; FREE control flow, no compulsory model-advice rule'
 messages=[{'role':'system','content':PROTOCOL+'\nCandidate layout: '+layout+'\nEXECUTION HARNESS CONTRACT:\n'+contract},
 {'role':'user','content':json.dumps({'direction':direction,'parent_search':data['parent_train_mean'],'history_files':['context.json','rsi_resolve.py']+historical,'instruction':'Inspect, edit, test and submit.'},ensure_ascii=False)}]
 dump(out/'legacy-context-audit.json',audit);dump(out/'initial-messages.json',messages)
 return directory,messages,safe_files(dict(data['parent_files']))

def tokenized(messages):
 n=remote.request('/tokenize',{'model':remote.client().model,'messages':messages,'add_generation_prompt':True,'chat_template_kwargs':{'enable_thinking':False}})['count']
 assert type(n) is int and n>0;return n

def validate_action(text,turn,group):
 action=json.loads(text);assert isinstance(action,dict)
 kind=action.get('tool');assert kind in ('python','test','submit'),'Unknown tool'
 if turn>=9:assert kind in ('test','submit'),'Calls 9-10 only allow test or submit; browsing is closed'
 if kind=='python':assert set(action)=={'tool','purpose','code'} and isinstance(action['purpose'],str) and isinstance(action['code'],str)
 elif kind=='submit':assert set(action)=={'tool','hypothesis'} and isinstance(action['hypothesis'],str) and 1<=len(action['hypothesis'])<=4000
 else:
  assert set(action)=={'tool','repairs'};safe_files(action['repairs'])
  for n in action['repairs']:
   assert n in ('core.py','principles.md','knowledge.json') if group=='hybrid' else n.endswith('.py')
   assert n.split('/')[0] not in ('rsi_resolve.py','_v2_impl.py','rsi_resolve','_v2_impl')
 return action

def run_tool(directory,files,action,out,index,group,automatic=False):
 started=time.monotonic();entry={'index':index,'request':action,'automatic':automatic};kind=action['tool']
 if kind=='python':req=action;tool_history=directory
 else:
  tool_history=out/'check-history';tool_history.mkdir(exist_ok=True)
  resolver=directory/'rsi_resolve.py'
  if resolver.exists():(tool_history/'rsi_resolve.py').write_text(resolver.read_text())
  req={'tool':'python','code':test_code(group,action.get('repairs',{}))}
 try:
  with ToolBox(tool_history) as box:entry['sealed']=box.sealed;result=box.run(req,files)
 except (SandboxError,ValueError,AssertionError) as exc:result={'kind':'tool_result','ok':False,'error':f'{type(exc).__name__}: {exc}','output':'','files':files}
 if not result['ok']:result['files']=files
 entry.update(result=result,wall_s=time.monotonic()-started,changes=changed(files,result['files']));dump(out/f'tool-{index:02d}.json',entry)
 return result

def loop(parent,history,out,seed,group,direction,feedback=None):
 started=time.monotonic();messages=[]
 stats={'status':'running','group':group,'direction':direction,'llm_calls':0,'agent_tool_calls':0,'automatic_tool_calls':0,'prompt_tokens':0,'completion_tokens':0,'total_tokens':0,'tool_wall_s':0,'tool_errors':0,'format_errors':0,'submission_mode':'automatic','started_unix':time.time(),'limits':LIMITS,'contexts':[]}
 dump(out/'stats.json',stats)
 try:
  directory,messages,files=context(parent,history,group,direction,out,feedback);dump(out/'workspace-initial.json',files)
  reason='turn_limit';submitted=False
  while stats['llm_calls']<10:
   turn=stats['llm_calls']+1
   if time.monotonic()-started>=870:reason='wall_limit';break
   if turn>=8:messages.append({'role':'user','content':f'Generation {turn}/10: MUST finish testing and submission in remaining {11-turn} generations. '+('Only test and submit are allowed now.' if turn>=9 else 'The last two generations will allow ONLY test and submit.')})
   no_leak(json.dumps(messages,ensure_ascii=False));count=tokenized(messages)
   if count>58000:reason='context_limit';break
   maxout=min(8192,200000-stats['total_tokens']-count)
   if maxout<256:reason='total_token_limit';break
   payload={'model':remote.client().model,'messages':messages,'temperature':.9,'max_tokens':maxout,'seed':seed,'stream':False,'chat_template_kwargs':{'enable_thinking':False},'response_format':{'type':'json_object'}}
   tick=time.time();response=remote.request('/v1/chat/completions',payload,timeout=max(1,min(300,870-(time.monotonic()-started))))
   usage=response.get('usage') or {};dump(out/f'llm-{turn:02d}.json',{'index':turn,'request':payload,'response':response,'usage':usage,'tokenizer_input':count,'started_unix':tick,'finished_unix':time.time()})
   assert all(type(usage.get(k)) is int and usage[k]>=0 for k in ('prompt_tokens','completion_tokens','total_tokens')),'Unknown usage'
   assert usage['total_tokens']==usage['prompt_tokens']+usage['completion_tokens'],'Inconsistent usage'
   stats['llm_calls']+=1
   for k in ('prompt_tokens','completion_tokens','total_tokens'):stats[k]+=usage[k]
   stats['contexts'].append({'input':usage['prompt_tokens'],'output':usage['completion_tokens']});dump(out/'stats.json',stats)
   if usage['prompt_tokens']>58000 or stats['total_tokens']>200000:raise ProposalError('Server budget mismatch')
   text=response['choices'][0]['message']['content'];messages.append({'role':'assistant','content':text})
   try:action=validate_action(text,turn,group)
   except (ValueError,TypeError,AssertionError,KeyError) as exc:
    stats['format_errors']+=1;messages.append({'role':'user','content':'Tool request rejected: '+str(exc)+'. Use EXACT documented fields. test uses repairs:{}, submit uses hypothesis:string.'});continue
   stats['agent_tool_calls']+=1;tick=time.monotonic()
   result=run_tool(directory,files,action,out,stats['agent_tool_calls'],group)
   stats['tool_wall_s']+=time.monotonic()-tick;stats['tool_errors']+=int(not result['ok']);files=result['files'];dump(out/'workspace-current.json',files)
   if action['tool']=='submit' and result['ok']:
    hypothesis=action['hypothesis'];submitted=True;reason='agent_submit';stats['submission_mode']='active';break
   messages.append({'role':'user','content':json.dumps({'tool_result':{k:v for k,v in result.items() if k not in ('files','kind')},'remaining_generations':10-stats['llm_calls']},ensure_ascii=False)})
  if not submitted:
   stats['submission_mode']='forced' if stats['llm_calls']==10 else 'automatic'
   action={'tool':'submit','hypothesis':'Final checked workspace from '+direction+' proposal; '+reason}
   stats['automatic_tool_calls']=1;tick=time.monotonic();result=run_tool(directory,files,action,out,stats['agent_tool_calls']+1,group,True);stats['tool_wall_s']+=time.monotonic()-tick
   stats['tool_errors']+=int(not result['ok'])
   if not result['ok']:raise ProposalError('Final mandatory check failed: '+str(result.get('error')))
   files=result['files'];hypothesis=action['hypothesis']
  value=parse(files,hypothesis,group);dump(out/'proposal.json',value);stats.update(status='submitted',stop_reason=reason);return value
 except remote.RemoteUncertain:
  stats.update(status='failed',stop_reason='remote_uncertain',accounting_complete=False);raise
 except BaseException as exc:
  stats.update(status='failed',stop_reason=f'{type(exc).__name__}: {exc}',traceback=traceback.format_exc())
  if isinstance(exc,(SystemExit,KeyboardInterrupt)):raise
  raise ProposalError(stats['stop_reason']) from exc
 finally:
  stats.update(wall_s=time.monotonic()-started,finished_unix=time.time());dump(out/'stats.json',stats);dump(out/'messages-final.json',messages)

def propose(parent,history,out,seed,group,direction,eligible=None,feedback=None):
 assert group in ('unconstrained','hybrid') and direction in ('improve','explore','integrate') and eligible is None
 out=Path(out);out.mkdir(parents=True,exist_ok=True);remote.ensure()
 if (out/'proposal.json').exists():return parse(**load(out/'proposal.json'),group=group)
 if (out/'stats.json').exists():
  prior=load(out/'stats.json')
  if prior.get('status')=='running':
   prior.update(status='failed',stop_reason='interrupted_proposal_not_replayed',accounting_complete=False,finished_unix=time.time());dump(out/'stats.json',prior)
  raise ProposalError('Interrupted/failed proposal retained; automatic budget reset forbidden')
 with remote.lease(out),remote.deadline():return loop(parent,history,out,seed,group,direction,feedback)
