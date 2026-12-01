"""Selection and acceptance policies for fast evolution rounds and periodic consolidation.

Fast rounds and consolidation intentionally use distinct acceptance rules:
- Fast rounds require search gains (>=+3 direct, or +1..+2 confirmed by a
  candidate rerun whose two-run mean beats the cached parent mean by >=1).
- Consolidation (every 5 rounds) trades at most 2 search successes for fewer
  natural-language tokens, or for added normalized AST control/call structure
  without increasing natural-language tokens.
"""
import ast

def score_branch(parent,first):
    """Classify first-run search delta into 'direct' (>=3), 'rerun' (1..2), or 'reject'."""
    delta=first-parent
    if delta>=3:return 'direct'
    if delta>=1:return 'rerun'
    return 'reject'

def choose(candidates):
    """Rank valid candidates by search successes (desc), gzip size (asc), then index (asc)."""
    valid=[c for c in candidates if c.get('summary')]
    return min(valid,key=lambda c:(-c['summary']['train']['success'],c['package']['gzip_bytes'],c['index'])) if valid else None

def score_accept(parent,first,second=None):
    """Evaluate fast-round acceptance given parent mean, first run, and optional rerun."""
    branch=score_branch(parent,first)
    if branch=='direct':return True,'score_direct'
    if branch=='rerun':return second is not None and (first+second)/2>=parent+1,'score_rerun'
    return False,'score_insufficient'

def smoke_errors(rows):
    """Return consolidation smoke episodes with advice violations or abnormal failures."""
    return [{'id':r['id'],'failure_reason':r.get('failure_reason'),'steps':r['steps'],'advice_violations':r.get('advice_violations',0)} for r in rows if r.get('advice_violations',0) or (r.get('failure_reason') and r['failure_reason'] not in ('step_limit','environment_done'))]

def smoke_retry(errors,attempt):return bool(errors) and attempt<3

def new_mechanisms(before,after):
    """Count novel normalized control/call AST nodes added to ``core.py``."""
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
    """Evaluate periodic consolidation acceptance (distinct from fast-round ``score_accept``)."""
    reasons=[]
    if violations:reasons.append('advice_violation')
    if not forced:
        if score<parent_score-2:reasons.append('score_below_parent_minus_2')
        if not (after<before or (mechanisms>0 and after<=before)):reasons.append('no_compression_or_new_mechanism')
    return not reasons,reasons

def integration_due(round_number):
    """Return True on every 5th round when periodic consolidation is scheduled."""
    return round_number>0 and round_number%5==0
