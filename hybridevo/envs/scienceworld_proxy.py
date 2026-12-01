import copy,json,socket,time,urllib.error
from .scienceworld_utils import GOAL,hide_goal
from ..models import Client
class BudgetError(RuntimeError):pass
class BaseProxy:
    def __init__(self,goal,record,model):
        self.goal=goal;self.record=record;self.model=model;self.calls=0;self.private={}
        self.usage={k:0 for k in ('prompt_tokens','completion_tokens','total_tokens')}
        self.latency_s=0;self.input_counts=[];self.http_attempts=0
    def prepare(self,messages):
        messages=copy.deepcopy(messages)
        for m in messages:
            if not isinstance(m,dict) or set(m)!={'role','content'} or m['role'] not in ('system','user','assistant') or not isinstance(m['content'],str):raise BudgetError('invalid_messages')
            # Restore full private response only in the host's outbound copy.
            if m['role']=='assistant' and m['content'] in self.private:m['content']=self.private[m['content']]
            m['content']=m['content'].replace(GOAL,self.goal)
        return messages
    def chat(self,messages,max_tokens=1024):
        if self.calls>=100:raise BudgetError('model_call_limit')
        if not isinstance(max_tokens,int) or not 1<=max_tokens<=1024:raise BudgetError('completion_limit')
        if not isinstance(messages,list) or not messages or len(json.dumps(messages).encode())>480*1024:raise BudgetError('message_size_limit')
        prepared=self.prepare(messages)
        tokenized=self.http('/tokenize',{'model':self.model,'messages':prepared,'add_generation_prompt':True,'chat_template_kwargs':{'enable_thinking':False}})
        count=tokenized['count'];self.input_counts.append(count)
        if not isinstance(count,int) or count>32000:raise BudgetError('input_token_limit')
        payload={'model':self.model,'messages':prepared,'temperature':0,'max_tokens':max_tokens,'stream':False,'chat_template_kwargs':{'enable_thinking':False}}
        self.calls+=1;tick=time.monotonic();response=self.http('/v1/chat/completions',payload);elapsed=time.monotonic()-tick;self.latency_s+=elapsed
        usage=response['usage'];content=response['choices'][0]['message']['content']
        if not isinstance(content,str) or any(type(usage.get(k)) is not int or usage[k]<0 for k in self.usage):raise RuntimeError('Invalid model usage/response')
        if usage['total_tokens']!=usage['prompt_tokens']+usage['completion_tokens']:raise RuntimeError('Inconsistent usage')
        for k in self.usage:self.usage[k]+=usage[k]
        # Thought is private to the execution model. This also prevents verbatim or
        # paraphrased instructions returning to core through ordinary thought text.
        try:
            raw=content.strip()
            if raw.startswith('```'):
                import re
                raw=re.sub(r'^```(?:json)?\s*','',raw,flags=re.I);raw=re.sub(r'\s*```$','',raw)
            obj=json.loads(raw)
            if not isinstance(obj,dict) or not isinstance(obj.get('thought'),str) or not isinstance(obj.get('action'),str):raise ValueError()
            safe=json.dumps({'thought':f'{{PRIVATE_THOUGHT_{self.calls}}}','action':hide_goal(obj['action'],self.goal)},ensure_ascii=False)
        except (ValueError,TypeError):safe=f'[unparseable private response {self.calls}]'
        self.private[safe]=content
        self.record({'kind':'llm','call':self.calls,'request':payload,'response':response,'core_response':safe,'wall_s':elapsed,'input_count':count})
        return safe
    def http(self,path,payload):
        for attempt in range(1,4):
            self.http_attempts+=1
            try:return Client('executor').request(path,payload)
            except (urllib.error.URLError,TimeoutError,socket.timeout) as exc:
                # Max 3 total attempts, no service recovery, no other ports.
                self.record({'kind':'http_error','path':path,'attempt':attempt,'error':str(exc)})
                if isinstance(exc,urllib.error.HTTPError) and exc.code not in (429,500,502,503,504):raise
                if attempt==3:raise
                time.sleep(attempt)

class Proxy(BaseProxy):
    def __init__(self,goal,record,meta,private=True,knowledge=''):
        self.client=Client('executor');super().__init__(goal,record,self.client.model);self.meta=meta;self.private_mode=private;self.knowledge=knowledge;self.last_raw=None
    def prepare(self,messages):
        prepared=super().prepare(messages)
        if self.knowledge:
            if prepared[0]['role']=='system':prepared[0]['content']+='\n'+self.knowledge
            else:prepared.insert(0,{'role':'system','content':self.knowledge})
        return prepared
    def http(self,path,payload):
        self.http_attempts+=1;response=self.client.request(path,payload)
        if path=='/v1/chat/completions':self.last_raw=response['choices'][0]['message']['content']
        return response
    def chat(self,messages,max_tokens=1024):
        safe=super().chat(messages,max_tokens)
        return safe if self.private_mode else self.last_raw
