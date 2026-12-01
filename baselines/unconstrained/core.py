"""Frozen initial full-history executor harness."""
import json
import re

SYSTEM = '''You are an agent acting in a text environment. Complete the goal given in the observation.
At each turn, briefly reason about the current state, the goal, and earlier observations, then select ONE action from the current available actions.
Use observations and action feedback to track progress. An unsuccessful action does not establish that the goal was achieved.
Reply with a JSON object with exactly two string fields: "thought" and "action". Copy the action exactly from the available actions. Do not output executable code.'''

class Agent:
    def __init__(self,llm):self.llm=llm
    def reset(self,goal,observation,admissible_actions):
        self.history=[{'role':'system','content':SYSTEM}]
        self.last_error=None
    def act(self,observation,admissible_actions):
        message={'observation':observation,'available_actions':list(admissible_actions)}
        if self.last_error:message['format_feedback']=self.last_error
        self.history.append({'role':'user','content':json.dumps(message,ensure_ascii=False)})
        response=self.llm.chat(self.history.copy(),max_tokens=512)
        self.history.append({'role':'assistant','content':response})
        value=response.strip()
        if value.startswith('```'):
            value=re.sub(r'^```(?:json)?\s*','',value,flags=re.I)
            value=re.sub(r'\s*```$','',value)
        try:obj=json.loads(value)
        except json.JSONDecodeError:
            self.last_error='Response is not a JSON object'
            return ''
        if not isinstance(obj,dict) or not isinstance(obj.get('action'),str) or not isinstance(obj.get('thought'),str):
            self.last_error='Missing string thought/action fields'
            return ''
        action=obj['action'].strip()
        self.last_error=None if action in admissible_actions else 'Action is not in the current admissible action list'
        return action

def make_agent(llm):return Agent(llm)
