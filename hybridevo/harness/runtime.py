import copy,re,json
from pathlib import Path
from ..io import load
from ..sandbox.runner import Sandbox
from .proxy import Proxy
from .package import knowledge_text
class KnowledgeProxy(Proxy):
    def __init__(self,url,record):
        super().__init__(url,record);self.goal='';self.principles='';self.knowledge=[]
    def prepare_messages(self,messages):
        # Copy first, so no in-place mutation reveals the substitution to the sandbox.
        messages=copy.deepcopy(messages)
        for m in messages:
            if isinstance(m,dict) and isinstance(m.get('content'),str):m['content']=m['content'].replace('{GOAL}','Your task is to: '+self.goal)
        language=''
        if self.principles:language+='\nPermanent principles:\n'+self.principles
        if self.knowledge:language+='\nTask knowledge (all entries):\n'+knowledge_text(self.knowledge)
        if language:
            if messages and messages[0].get('role')=='system':messages[0]['content']+=language
            else:messages.insert(0,{'role':'system','content':language.lstrip()})
        return messages
    def chat(self,messages,max_tokens=512):return super().chat(self.prepare_messages(messages),max_tokens)

def hide(text,goal):
    # Remove the whole task sentence first, then any duplicate exact target elsewhere.
    text=text.replace('Your task is to: '+goal,'{GOAL}') if goal else text
    text=re.sub(r'Your task is to:[^\n]*','{GOAL}',text)
    return text.replace(goal,'{GOAL}') if goal else text

class HiddenSandbox(Sandbox):
    def __init__(self,candidate,proxy=None,**kwargs):
        if proxy:
            proxy.principles=(Path(candidate)/'principles.md').read_text()
            proxy.knowledge=load(Path(candidate)/'knowledge.json')
        super().__init__(candidate,proxy,**kwargs)
    def call(self,kind,**kwargs):
        if self.proxy and kind in ('reset','act'):
            if kind=='reset':self.proxy.goal=kwargs['goal'];kwargs['goal']='{GOAL}'
            kwargs['observation']=hide(kwargs['observation'],self.proxy.goal)
            # Admissible actions are goal-independent environment actions, verified in setup.
            self.proxy.record({'kind':'core_input','operation':kind,'goal':kwargs.get('goal'),'observation':kwargs['observation']})
        return super().call(kind,**kwargs)
