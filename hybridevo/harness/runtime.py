"""Trusted-host runtime for hybrid harnesses (goal input isolation + knowledge injection).

Sandboxed mechanism code (``core.py``) receives ``{GOAL}`` instead of raw goal
text. On every outbound executor call, ``KnowledgeProxy`` deep-copies the
message list, restores the real goal, and injects all natural-language
principles and task knowledge entries. In ALFWorld, model replies return
unchanged to the sandbox, so this enforces input isolation rather than a
formal proof against indirect leakage through model replies.
"""
import copy,re,json
from pathlib import Path
from ..io import load
from ..sandbox.runner import Sandbox
from .proxy import Proxy
from .package import knowledge_text

class KnowledgeProxy(Proxy):
    """Host-side model proxy that restores the real goal and injects hybrid knowledge."""
    def __init__(self,url,record):
        super().__init__(url,record);self.goal='';self.principles='';self.knowledge=[]
    def prepare_messages(self,messages):
        """Return an outbound copy with ``{GOAL}`` restored and all knowledge entries appended."""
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
    """Replace task-goal occurrences in an observation with the ``{GOAL}`` placeholder."""
    # Remove the whole task sentence first, then any duplicate exact target elsewhere.
    text=text.replace('Your task is to: '+goal,'{GOAL}') if goal else text
    text=re.sub(r'Your task is to:[^\n]*','{GOAL}',text)
    return text.replace(goal,'{GOAL}') if goal else text

class HiddenSandbox(Sandbox):
    """OS sandbox wrapper that masks goal inputs before passing them to candidate code."""
    def __init__(self,candidate,proxy=None,**kwargs):
        if proxy:
            proxy.principles=(Path(candidate)/'principles.md').read_text()
            proxy.knowledge=load(Path(candidate)/'knowledge.json')
        super().__init__(candidate,proxy,**kwargs)
    def call(self,kind,**kwargs):
        """Capture the real goal on reset and mask goal text on reset/act inputs."""
        if self.proxy and kind in ('reset','act'):
            if kind=='reset':self.proxy.goal=kwargs['goal'];kwargs['goal']='{GOAL}'
            kwargs['observation']=hide(kwargs['observation'],self.proxy.goal)
            # Admissible actions are goal-independent environment actions, verified in setup.
            self.proxy.record({'kind':'core_input','operation':kind,'goal':kwargs.get('goal'),'observation':kwargs['observation']})
        return super().call(kind,**kwargs)
