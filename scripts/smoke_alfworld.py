"""One or two real ALFWorld episodes with a fake executor; no network model."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from hybridevo.config import configure
from hybridevo.eval.engine import episode
from hybridevo.harness.package import package,materialize
from hybridevo.sandbox.runner import verify_gate

def main():
    p=argparse.ArgumentParser();p.add_argument('--config',default='configs/fake.example.yaml');p.add_argument('--data-dir',required=True);p.add_argument('--episodes',type=int,choices=[1,2],default=2);a=p.parse_args()
    c=configure(a.config);c.update(fake=True,environment='alfworld',data_dir=str(Path(a.data_dir).resolve()))
    verify_gate();out=Path(c['run_dir'])/'alfworld-smoke';source=out/'source'
    if not source.exists():materialize(source,package('baselines/initial')['files'])
    rows=json.loads(Path('data/alfworld/search.json').read_text())[:a.episodes]
    done=[episode(t,source,out,'hybrid') for t in rows]
    assert all(r['status']=='complete' for r in done)
    print(json.dumps({'episodes':len(done),'fake_llm':True,'network_model_calls':0,'steps':[r['steps'] for r in done]}))
if __name__=='__main__':main()
