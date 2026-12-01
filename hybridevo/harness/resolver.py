"""Trusted deterministic mapping; identical source mounted read-only and used by host."""
import re

def resolve(llm_text,admissible_actions):
    if not isinstance(llm_text,str):raise TypeError('llm_text must be str')
    actions=list(admissible_actions)
    if not actions:return ''
    exact=[(llm_text.find(a),-len(a),i,a) for i,a in enumerate(actions) if a and a in llm_text]
    if exact:return min(exact)[-1]
    words=set(re.findall(r'\w+',llm_text.lower()))
    return max(enumerate(actions),key=lambda x:(len(words & set(re.findall(r'\w+',x[1].lower()))),-x[0]))[1]

def advice(action,last_text,actions,step_calls,overridden=False,constrained=True):
    direct=bool(step_calls and isinstance(action,str) and action and action in last_text)
    mapped=bool(step_calls and action==resolve(last_text,actions))
    violation=bool(constrained and not overridden and not (direct or mapped))
    reason=('no_model_output_this_step' if not step_calls else 'action_not_in_last_model_output_or_resolve') if violation else None
    return {'direct':direct,'resolved':bool(mapped and not direct),'violation':violation,'reason':reason,'overridden':overridden,'step_calls':step_calls}
