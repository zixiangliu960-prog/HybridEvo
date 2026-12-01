from ..io import load

def clean_language(rows,manifest):
    ids=set(load(manifest)['game_ids'])
    selected=[r for r in rows if r.get('level')=='L2' and r['game_id'] in ids]
    if len(selected)!=len(ids) or {r['game_id'] for r in selected}!=ids:raise ValueError('Missing or duplicated clean-language episodes')
    if any(r.get('status')!='complete' for r in selected):raise ValueError('Incomplete episode in clean-language pool')
    return selected

def collapse(l2,l3,initial_l2=72/152):
    return l3<.30 or l2<initial_l2-.10

def scienceworld_collapse(l1,l3,initial_l1,initial_l3):
    return l1<initial_l1-10 or l3<initial_l3-10
