import contextlib,io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from hybridevo.config import configure
from hybridevo.io import dump,load
from hybridevo.proposers.playbook import generate

class PlaybookTests(unittest.TestCase):
    def test_synthesis_uses_only_six_round_trees_and_freezes_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);chains=[f"chains/seed-{i}" for i in range(1,7)]
            for chain in chains:
                for number in range(1,21):
                    rd=root/chain/f"round-{number:03d}"
                    dump(rd/'result.json',{'candidates':[{'index':1},{'index':2}],
                         'selected':1,'accepted':False,'reasons':['no_improvement'],
                         'parent_before':{'evals':[],'val':None},'parent_train_mean':25})
                    for candidate in (1,2):
                        dump(rd/f"candidate-{candidate}"/'train/summary.json',
                             {'train':{'success':25,'n':50},'errors':{},'advice_violations':0})
            dump(root/'evaluation-report.json',{'forbidden':'held-out sentinel'})
            configure(values={'fake':True,'run_dir':str(root/'output'),
                 'playbook_input_root':str(root),'playbook_chain_roots':chains,
                 'proposer':{'model':'fake-proposer','response':'1. Preserve the full action list.'}})
            with patch('urllib.request.build_opener',side_effect=AssertionError('network forbidden')):
                with contextlib.redirect_stdout(io.StringIO()):generate()
            folder=root/'output/handbook';manifest=load(folder/'input-manifest.json')
            self.assertEqual(manifest['records'],240)
            self.assertEqual(len(manifest['files']),360)
            self.assertTrue(all('/round-' in name for name in manifest['files']))
            self.assertNotIn('held-out sentinel',(folder/'generation-prompt.json').read_text())
            self.assertEqual(load(folder/'frozen.json')['generation_calls'],1)
            with self.assertRaisesRegex(AssertionError,'Already frozen'):generate()

if __name__=='__main__':unittest.main()
