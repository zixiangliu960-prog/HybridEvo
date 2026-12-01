import copy,hashlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from hybridevo.config import configure
from hybridevo.harness.proxy import Proxy,BudgetError
from hybridevo.harness.runtime import KnowledgeProxy,hide
from hybridevo.harness.resolver import advice,resolve
from hybridevo.harness.package import materialize,content_stats
from hybridevo.models import Client
from hybridevo.evolve import policy
from hybridevo.proposers.single import inject
from hybridevo.proposers.coding import validate_action
from hybridevo.eval.bootstrap import intervals,paired_groups
from hybridevo.eval.metrics import collapse,clean_language,scienceworld_collapse

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        configure(values={'run_dir':self.tmp.name,'fake':True,'environment':'fixture','fixture_episodes':2,'search_size':2})
    def test_goal_hidden_only_outbound_copy_restores_and_injects_all_knowledge(self):
        requests=[]
        client=Client(responder=lambda payload:requests.append(copy.deepcopy(payload)) or '{"thought":"x","action":"look"}')
        p=KnowledgeProxy(client,lambda e:None);p.goal='put apple on table.';p.principles='P';p.knowledge=[{'id':'a','text':'A','source':['train:0000']},{'id':'b','text':'B','source':['train:0001']}]
        original=[{'role':'user','content':hide('Your task is to: put apple on table.\nAgain put apple on table.',p.goal)}]
        before=copy.deepcopy(original);p.chat(original)
        self.assertEqual(original,before);self.assertNotIn('apple',original[0]['content'])
        self.assertIn('Your task is to: put apple on table.',requests[0]['messages'][1]['content'])
        self.assertIn('"id":"a"',requests[0]['messages'][0]['content']);self.assertIn('"id":"b"',requests[0]['messages'][0]['content'])
    def test_decision_requires_current_step_and_last_response(self):
        actions=['take apple','look']
        self.assertTrue(advice('take apple','take apple',actions,0)['violation'])
        self.assertTrue(advice('take apple','look',actions,1)['violation'])
        self.assertFalse(advice('look','look',actions,1)['violation'])
        self.assertFalse(advice('take apple','take apple',actions,1)['violation'])
        self.assertEqual(resolve('unrelated',actions),'take apple')
        self.assertFalse(advice('take apple','unrelated',actions,1)['violation'])
    def test_capacity_boundaries_and_training_provenance(self):
        root=Path(self.tmp.name)/'candidate'
        files={'core.py':'def make_agent(llm): return None\n','principles.md':'x'*600,'knowledge.json':'[]'}
        materialize(root,files);self.assertEqual(content_stats(root,count=len)['principles_tokens'],600)
        (root/'principles.md').write_text('x'*601)
        with self.assertRaisesRegex(AssertionError,'capacity'):content_stats(root,count=len)
        (root/'principles.md').write_text('')
        entries=[{'id':str(i),'text':'x','source':['train:0000']} for i in range(31)]
        (root/'knowledge.json').write_text(json.dumps(entries))
        with self.assertRaisesRegex(AssertionError,'capacity'):content_stats(root,count=lambda s:1)
        entries=[{'id':'x','text':'x','source':['val:0000']}];(root/'knowledge.json').write_text(json.dumps(entries))
        with self.assertRaisesRegex(AssertionError,'source'):content_stats(root,count=lambda s:1)
    def test_knowledge_token_cap(self):
        root=Path(self.tmp.name)/'candidate';materialize(root,{'core.py':'pass','principles.md':'','knowledge.json':json.dumps([{'id':'x','text':'x','source':['train:0000']}])})
        self.assertEqual(content_stats(root,count=lambda s:2000 if s else 0)['knowledge_tokens'],2000)
        with self.assertRaisesRegex(AssertionError,'capacity'):content_stats(root,count=lambda s:2001 if s else 0)
    def test_acceptance_noise_edges_and_ties(self):
        self.assertEqual(policy.score_branch(22,25),'direct');self.assertEqual(policy.score_branch(22.5,25),'rerun')
        self.assertFalse(policy.score_accept(22,23,22)[0]);self.assertTrue(policy.score_accept(22,23,23)[0])
        self.assertFalse(policy.score_accept(22,22.5,50)[0])
        candidates=[{'index':i,'summary':{'train':{'success':s}},'package':{'gzip_bytes':g}} for i,s,g in [(1,25,20),(2,25,10)]]
        self.assertEqual(policy.choose(candidates)['index'],2)
    def test_integration_cadence_and_compression(self):
        self.assertEqual([i for i in range(1,21) if policy.integration_due(i)],[5,10,15,20])
        self.assertTrue(policy.acceptance(30,28,100,99,0)[0]);self.assertFalse(policy.acceptance(30,27,100,90,0)[0])
        self.assertTrue(policy.acceptance(30,28,100,100,1)[0]);self.assertFalse(policy.acceptance(30,30,100,100,0)[0])
        self.assertFalse(policy.acceptance(30,40,100,99,1,violations=1)[0])
        self.assertEqual(policy.new_mechanisms('def f():\n return "a"','def renamed():\n return "b"'),0)
    def test_fake_no_network_and_budget(self):
        with patch('urllib.request.build_opener',side_effect=AssertionError('network attempted')):
            p=Proxy(Client(),lambda e:None)
            for _ in range(100):p.chat([{'role':'user','content':'hi'}])
            with self.assertRaises(BudgetError):p.chat([{'role':'user','content':'hi'}])
        self.assertEqual(p.calls,100)
    def test_bootstrap_reproducible_and_degenerate_cases(self):
        x=[[0,1,1,0],[1,1,0,0]]
        self.assertEqual(intervals(x,reps=200),intervals(x,reps=200))
        self.assertEqual(intervals([[1,1],[1,1]]),[1.,1.,1.])
        self.assertEqual(paired_groups([[1,1]],[[0,0]]),[1.,1.,1.])
    def test_collapse_strict_boundary(self):
        self.assertFalse(collapse(72/152-.10,.30));self.assertTrue(collapse(72/152-.10001,.30))
        self.assertFalse(scienceworld_collapse(51,31,61,41));self.assertTrue(scienceworld_collapse(50.99,31,61,41))
    def test_finalization_reserved_turns(self):
        with self.assertRaises(AssertionError):validate_action('{"tool":"python","purpose":"read","code":"pass"}',9,'hybrid')
        self.assertEqual(validate_action('{"tool":"test","repairs":{}}',9,'hybrid')['tool'],'test')
        self.assertEqual(validate_action('{"tool":"submit","hypothesis":"ready"}',10,'hybrid')['tool'],'submit')
    def test_playbook_injection_and_frozen_prompt_bytes(self):
        original=[{'role':'system','content':'contract'}];modified=inject(original,'book\n')
        self.assertEqual(original[0]['content'],'contract');self.assertIn('<fixed_optimizer_experience_playbook>',modified[0]['content'])
        for name,expected in json.loads(Path('docs/prompt-hashes.json').read_text()).items():
            self.assertEqual(hashlib.sha256((Path('hybridevo/proposers/prompts')/(name+'.txt')).read_bytes()).hexdigest(),expected)

if __name__=='__main__':unittest.main()
