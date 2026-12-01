import json,subprocess
from .scienceworld_utils import hide_goal,goal_body
class Environment:
    def __init__(self,task,kind):
        if task.get("split")=="test":raise ValueError("Official test split is sealed")
        from scienceworld import ScienceWorldEnv
        self.env=ScienceWorldEnv(envStepLimit=100);self.closed=False
        self.task=task;self.steps=0;self.done=False
        self.env.load(task['task_name'],task['variation'],simplificationStr='',generateGoldPath=False)
        self.observation,self.info=self.env.reset();self.goal=self.info['taskDesc']
        self.templates=[r['action_example'] for r in sorted(self.env.get_possible_actions_with_IDs(),key=lambda r:r['template_id'])]
        assert len(self.templates)==26
        self.refresh()
    @property
    def java_pid(self):return self.env._gateway.java_process.pid
    def refresh(self):
        self.valid=frozenset(self.info['valid'])
        visible=self.env.get_possible_object_referent_LUT()
        visible_ids=set(visible)
        records=self.env.get_valid_action_object_combinations_with_templates()
        names=set()
        for r in records:
            if r['action'].startswith('look at ') and len(r['obj_ids'])==1 and str(r['obj_ids'][0]) in visible_ids:
                if r['action'] in self.valid:names.add(r['action'][len('look at '):])
        # Retain a visible object's own unique name only if it occurs literally
        # as a legal inspection target; never add short ambiguous aliases.
        names.update(v for v in visible.values() if 'look at '+v in self.valid)
        assert all('look at '+name in self.valid for name in names)
        self.objects=sorted(names)
        self.object_audit={'visible_ids':sorted(visible_ids),'referents':visible,'full_names':self.objects}
    def state(self):
        observation={'goal':'{GOAL}','feedback':hide_goal(self.observation,self.goal),
                     'visible_objects':[hide_goal(o,self.goal) for o in self.objects]}
        serialized=json.dumps(observation,ensure_ascii=False)
        assert goal_body(self.goal) not in serialized
        return {'goal':'{GOAL}','observation':serialized,'admissible_actions':self.templates.copy()}
    def step(self,action):
        if self.done:raise RuntimeError('Episode finished')
        self.steps+=1;valid=action in self.valid
        if valid:
            self.observation,reward,ended,self.info=self.env.step(action);self.refresh()
        else:
            self.observation='Invalid action. It is not in the current legal action set. No environment action was executed. This attempt consumed one decision step. Construct another action using the current templates and visible object names.'
            reward=0;ended=False
        self.done=bool(ended or self.steps>=100);raw=self.info['score']
        return {'step':self.steps,'action':action,'valid':valid,'observation':self.observation,'reward':reward,
                'raw_score':raw,'score':max(0,min(100,raw)),'success':raw>=100,'environment_done':bool(ended),'done':self.done,
                'moves':self.info['moves'],'legal_actions':len(self.valid),'visible_objects':len(self.objects)}
    def close(self):
        if not self.closed:
            self.closed=True;self.env.close()
            try:self.env._gateway.java_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.env._gateway.java_process.terminate();self.env._gateway.java_process.wait(timeout=5)
