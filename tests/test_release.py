import json,unittest,tempfile
from pathlib import Path
from hybridevo.config import configure
from hybridevo.io import load
from hybridevo.harness.package import package,materialize
from hybridevo.sandbox.runner import Sandbox,verify_gate,SandboxError
from hybridevo.models import Client
from hybridevo.harness.runtime import HiddenSandbox,KnowledgeProxy

class DataTests(unittest.TestCase):
    def test_manifest_no_goals_or_overlap(self):
        search=load('data/alfworld/search.json');val=load('data/alfworld/validation.json')
        self.assertEqual(len(search),50);self.assertEqual(len(val),36)
        identities=lambda rows:{'/'.join(r.get('gamefile',r.get('original_gamefile')).split('/')[-3:]) for r in rows}
        self.assertFalse(identities(search)&identities(val))
        pools=[r for l in ('L1','L2','L3') for r in load('data/alfworld/'+l+'.json')]
        self.assertFalse(identities(pools)&(identities(search)|identities(val)))
        self.assertFalse(any('goal' in k or k in ('annotation','text') for r in search+val+pools for k in r))
        self.assertEqual(len(load('data/alfworld/L2_clean.json')['game_ids']),152)
    def test_frozen_harness_hashes(self):
        import hashlib
        folders=list(Path('harnesses').iterdir());self.assertEqual(len(folders),5)
        for folder in folders:
            meta=load(folder/'meta.json')
            for f,h in meta['sha256'].items():self.assertEqual(hashlib.sha256((folder/f).read_bytes()).hexdigest(),h)

    def test_evaluation_applies_clean_language_pool_without_dropping_costs(self):
        from hybridevo.eval.engine import summarize
        configure('configs/fake.example.yaml')
        rows=[]
        for level in ('L1','L2','L3'):
            for task in load('data/alfworld/'+level+'.json'):
                rows.append({**task,'split':'eval','status':'complete',
                             'success':level=='L2','total_tokens':10})
        summary=summarize(rows)
        self.assertEqual(summary['levels']['L2'],
                         {'n':152,'raw_n':240,'success':152,'success_rate':1.0})
        self.assertEqual(summary['cost']['total_tokens'],4800)
        with self.assertRaisesRegex(ValueError,'Missing or duplicated'):
            summarize(rows+[next(r for r in rows if r['level']=='L2' and
                                 r['game_id'] in load('data/alfworld/L2_clean.json')['game_ids'])])

class SandboxTests(unittest.TestCase):
    def setUp(self):
        configure('configs/fake.example.yaml')
        try:verify_gate()
        except SandboxError:self.skipTest('Run the explicit offline sandbox gate first')
    def test_sealed_candidate_uses_fake_model(self):
        import tempfile
        with tempfile.TemporaryDirectory(dir='runs/fake') as tmp:
            root=Path(tmp)/'candidate';materialize(root,package('baselines/initial')['files'])
            p=KnowledgeProxy(Client(),lambda e:None)
            with HiddenSandbox(root,p) as child:
                self.assertEqual(child.sealed['caps'],[[0,0,0],[0,0,0]])
                self.assertEqual(child.sealed['no_new_privs'],1)
                child.call('reset',goal='look around',observation='Your task is to: look around',admissible_actions=['look'])
                self.assertEqual(child.call('act',observation='Your task is to: look around',admissible_actions=['look']),'look')
                self.assertEqual(p.calls,1)

if __name__=='__main__':unittest.main()
