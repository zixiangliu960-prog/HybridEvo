"""Host-only configured model transport. Fake mode performs no network I/O."""
import json,os,urllib.request
from pathlib import Path
from .config import current

class Client:
    def __init__(self,role='executor',responder=None):
        self.role=role
        self.config=current().get(role,{})
        self.fake=current().get('fake',True)
        self.model=self.config.get('model','fake-model' if self.fake else None)
        self.responder=responder
        self.requests=[]
        if not self.fake and (not self.model or not self.config.get('base_url')):
            raise ValueError('Set model and base_url explicitly for live mode')
    def request(self,path,payload,timeout=120):
        if self.fake:
            if path=='/tokenize':return {'count':self.count_text(json.dumps(payload.get('messages',payload.get('prompt','')),ensure_ascii=False))}
            return self.complete(payload)
        base=self.config['base_url'].rstrip('/')
        url=(self.config.get('tokenize_url') or base.removesuffix('/v1')+'/tokenize') if path=='/tokenize' else base+'/chat/completions'
        # Resolve only the explicitly configured credential at request time; never log it.
        key=self.config.get('api_key')
        if key is None and self.config.get('api_key_env'):key=os.environ[self.config['api_key_env']]
        headers={'Content-Type':'application/json'}
        if key:headers['Authorization']='Bearer '+key
        req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers=headers)
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=timeout) as response:return json.load(response)
    def complete(self,payload):
        if not self.fake:return self.request('/v1/chat/completions',payload)
        self.requests.append(payload)
        if self.responder:content=self.responder(payload)
        elif self.config.get('response') is not None:content=self.config['response']
        elif self.role=='proposer':
            if 'You are a coding agent.' in payload['messages'][0]['content']:
                content=json.dumps({'tool':'submit','hypothesis':'Offline unchanged candidate; interface validation only.'})
            else:
                data=json.loads(payload['messages'][1]['content'])
                content=json.dumps({'hypothesis':'Offline unchanged candidate; verify search gates.','files':data['parent_files']})
        else:
            actions=[]
            for message in reversed(payload['messages']):
                try:d=json.loads(message['content'])
                except (ValueError,TypeError):continue
                if isinstance(d,dict):actions=d.get('available_actions',d.get('admissible_actions',[]))
                if actions:break
            content=json.dumps({'thought':'offline fixture','action':actions[0] if actions else 'look'})
        n=self.count_messages(payload['messages']);m=self.count_text(content)
        return {'choices':[{'message':{'content':content},'finish_reason':'stop'}],
                'usage':{'prompt_tokens':n,'completion_tokens':m,'total_tokens':n+m}}
    def count_messages(self,messages):
        if self.fake:return max(1,len(json.dumps(messages,ensure_ascii=False).encode())//4)
        return self.request('/tokenize',{'model':self.model,'messages':messages,'add_generation_prompt':True,'chat_template_kwargs':{'enable_thinking':False}})['count']
    def count_text(self,text):
        if self.fake:return (len(text.encode())+3)//4
        return self.request('/tokenize',{'model':self.model,'prompt':text,'add_special_tokens':False})['count']

def capacity_counter():
    """Capacity uses the executor's frozen Qwen tokenizer, even with another proposer."""
    if current().get('fake',True):return Client().count_text
    path=current().get('capacity_tokenizer')
    if path:
        from tokenizers import Tokenizer
        tokenizer=Tokenizer.from_file(str(Path(path)))
        return lambda text:len(tokenizer.encode(text,add_special_tokens=False).ids)
    return Client('executor').count_text
