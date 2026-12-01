"""Recompute two-axis confidence intervals without environments or model requests."""
import argparse,csv,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from hybridevo.eval.bootstrap import intervals,paired_groups

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seeds',type=Path,required=True,help='Seed CSV with version, condition and protocol columns')
    p.add_argument('--episodes',type=Path,required=True,help='Episode CSV with version, episode_id, level, success and clean_l2 columns')
    p.add_argument('--reps',type=int,default=2000);p.add_argument('--output');a=p.parse_args()
    with a.seeds.open() as f:seeds=list(csv.DictReader(f))
    with a.episodes.open() as f:rows=list(csv.DictReader(f))
    names={k:[r['version'] for r in seeds if r['condition']==cond and (cond!='hybrid' or r['protocol']=='main')] for k,cond in [('hybrid','hybrid'),('unconstrained','unconstrained'),('initial','initial')]}
    lookup={(r['version'],r['episode_id']):int(r['success']) for r in rows};out={}
    for level in ['L1','L2','L3']:
        ids=sorted({r['episode_id'] for r in rows if r['level']==level and int(r['clean_l2'])})
        matrix=lambda name:[[lookup[(v,i)] for i in ids] for v in names[name]]
        x,y,b=matrix('hybrid'),matrix('unconstrained'),matrix('initial')[0]
        out[level]={'hybrid':intervals(x,reps=a.reps),'unconstrained':intervals(y,reps=a.reps),'hybrid_minus_initial':intervals(x,b,reps=a.reps),'hybrid_minus_unconstrained':paired_groups(x,y,reps=a.reps)}
    text=json.dumps(out,indent=2)
    if a.output:
        import os;os.umask(0o077);path=Path(a.output);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text+'\n')
    else:print(text)
if __name__=='__main__':main()
