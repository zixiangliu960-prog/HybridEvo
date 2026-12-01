"""Frozen initial full-history executor harness."""
import json,re
SYSTEM='''You are an agent acting in ScienceWorld. Complete the goal given in the current observation.
At each turn, briefly reason about the state, goal, and earlier observations, then issue ONE action.
Use the official action templates and the current visible object names. OBJ is a placeholder to replace with an object name, not an object ID. For the template "go OBJ", movement is written "go to <visible destination>". Objects can have the same short name; use a visible distinguishing referent when available. Names change with state, so use the current list.
The host validates the complete action text against the current legal action set. An invalid attempt consumes one step and does not execute anything; the host never repairs your action.
Environment rule: "focus on OBJ" declares a task target or answer, it is not inspection. Focusing on the wrong object can irreversibly fail the task. Follow the goal's requested order; use "look at OBJ" for inspection.
Reply with a JSON object with exactly two string fields: "thought" and "action". Do not output executable code.'''
class Agent:
    def __init__(self,llm):self.llm=llm
    def reset(self,goal,observation,admissible_actions):
        self.system=SYSTEM+'\nOfficial action templates:\n'+json.dumps(list(admissible_actions),ensure_ascii=False)
        self.history=[];self.last_error=None
    def act(self,observation,admissible_actions):
        current=json.loads(observation);message=dict(current)
        if self.last_error:message['format_feedback']=self.last_error
        messages=[{'role':'system','content':self.system}]+self.history[-16:]+[{'role':'user','content':json.dumps(message,ensure_ascii=False)}]
        response=self.llm.chat(messages,max_tokens=1024)
        old={k:v for k,v in message.items() if k not in ('visible_objects','goal')}
        self.history.extend([{'role':'user','content':json.dumps(old,ensure_ascii=False)},{'role':'assistant','content':response}])
        self.history=self.history[-16:]
        value=response.strip();fence=chr(96)*3
        if value.startswith(fence):
            value=re.sub('^'+fence+r'(?:json)?\s*','',value,flags=re.I);value=re.sub(r'\s*'+fence+'$','',value)
        try:obj=json.loads(value)
        except json.JSONDecodeError:
            self.last_error='Response is not a JSON object';return ''
        if not isinstance(obj,dict) or not isinstance(obj.get('action'),str) or not isinstance(obj.get('thought'),str):
            self.last_error='Missing string thought/action fields';return ''
        self.last_error=None
        return obj['action'].strip()
def make_agent(llm):return Agent(llm)
