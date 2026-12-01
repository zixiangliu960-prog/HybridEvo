"""Deterministic two-action environment used only by offline examples and tests."""
from types import SimpleNamespace
class Environment:
    def __init__(self,task):self.task=task
    def reset(self):
        self.state=SimpleNamespace(feedback='You see a room.\nYour task is to: look around.',admissible_commands=['look','inventory'],won=False)
        return self.state
    def step(self,action):
        self.state=SimpleNamespace(feedback='Done.' if action=='look' else 'Nothing happens.',admissible_commands=['look','inventory'],won=action=='look')
        return self.state,int(self.state.won),self.state.won
    def close(self):pass
