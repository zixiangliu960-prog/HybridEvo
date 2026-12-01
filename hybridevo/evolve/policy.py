import ast
def score_branch(parent,first):
    delta=first-parent
    if delta>=3:return 'direct'
    if delta>=1:return 'rerun'
    return 'reject'

def choose(candidates):
    valid=[c for c in candidates if c.get('summary')]
    return min(valid,key=lambda c:(-c['summary']['train']['success'],c['package']['gzip_bytes'],c['index'])) if valid else None

def score_accept(parent,first,second=None):
    branch=score_branch(parent,first)
    if branch=='direct':return True,'score_direct'
    if branch=='rerun':return second is not None and (first+second)/2>=parent+1,'score_rerun'
    return False,'score_insufficient'

def smoke_errors(rows):
    return [{'id':r['id'],'failure_reason':r.get('failure_reason'),'steps':r['steps'],'advice_violations':r.get('advice_violations',0)} for r in rows if r.get('advice_violations',0) or (r.get('failure_reason') and r['failure_reason'] not in ('step_limit','environment_done'))]

def smoke_retry(errors,attempt):return bool(errors) and attempt<3

def new_mechanisms(before,after):
    def nodes(s):
        tree=ast.parse(s)
        # Strip text payloads/docstrings. Added control/call structure is the conservative proxy.
        for n in ast.walk(tree):
            if isinstance(n,ast.Constant) and isinstance(n.value,str):n.value='<text>'
            if isinstance(n,ast.Name):n.id='<name>'
            if isinstance(n,ast.Attribute):n.attr='<attribute>'
            if isinstance(n,ast.arg):n.arg='<arg>'
        return {ast.dump(n,include_attributes=False) for n in ast.walk(tree) if isinstance(n,(ast.If,ast.For,ast.While,ast.Try,ast.Call))}
    return len(nodes(after)-nodes(before))

def acceptance(parent_score,score,before,after,mechanisms,violations=0,forced=False):
    reasons=[]
    if violations:reasons.append('advice_violation')
    if not forced:
        if score<parent_score-2:reasons.append('score_below_parent_minus_2')
        if not (after<before or (mechanisms>0 and after<=before)):reasons.append('no_compression_or_new_mechanism')
    return not reasons,reasons

def integration_due(round_number):return round_number>0 and round_number%5==0
