"""Search-split trajectory selection and step compression for optimizer prompts."""
import json
from pathlib import Path
from ..io import load
from ..config import current

def train_examples(parent_eval):
    """Select all failed search episodes plus one success per represented task type.

    Each trace retains the first 3 steps, last 8 steps, and first 4 invalid-action
    steps, with the initial observation capped at 3,500 characters.
    """
    rows=[r for r in load(parent_eval/'results.json') if r['split']=='train']
    assert len(rows)==current().get('search_size',50) and all(r['id'].startswith('train:') for r in rows)
    chosen=[r for r in rows if not r['success']]
    chosen += [next(r for r in rows if r['success'] and r['task_type']==t)
               for t in sorted({r['task_type'] for r in rows if r['success']})]
    examples=[]
    for row in chosen:
        events=[json.loads(line) for line in (parent_eval/row['trace']).open()]
        reset=next(x for x in events if x['kind']=='reset')
        steps=[x for x in events if x['kind']=='step']
        indices=sorted(set(list(range(min(3,len(steps))))+list(range(max(0,len(steps)-8),len(steps)))+
                           [i for i,s in enumerate(steps) if not s['admissible']][:4]))
        examples.append({'task_id':row['id'],'task_type':row['task_type'],'success':row['success'],
                         'goal':reset['goal'],'initial_observation':reset['observation'][:3500],
                         'failure_label':row['failure_reason'],'steps':row['steps'],'llm_calls':row['model_calls'],
                         'key_steps':[{k:s[k] for k in ['step','action','observation','admissible']} for i in indices for s in [steps[i]]]})
    return examples
