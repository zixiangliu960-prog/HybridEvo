import json,tempfile,unittest
from unittest.mock import Mock,patch
from hybridevo.config import configure
from hybridevo.envs.scienceworld import Environment
from hybridevo.envs.scienceworld_proxy import Proxy
from hybridevo.models import Client

class ScienceTests(unittest.TestCase):
    def test_visible_referents_intersect_current_legal_snapshot(self):
        env=Environment.__new__(Environment);env.info={'valid':['look at red paint in jar','look at table']}
        env.env=Mock();env.env.get_possible_object_referent_LUT.return_value={'1':'paint','2':'table'}
        env.env.get_valid_action_object_combinations_with_templates.return_value=[{'action':'look at red paint in jar','obj_ids':[1]},{'action':'look at changed alias','obj_ids':[1]},{'action':'look at hidden item','obj_ids':[3]}]
        env.refresh();self.assertEqual(env.objects,['red paint in jar','table'])
        env.env.get_possible_objects.assert_not_called()
    def test_invalid_action_consumes_turn_without_execution(self):
        env=Environment.__new__(Environment);env.done=False;env.steps=0;env.valid={'look around'};env.objects=['room'];env.info={'score':-5,'moves':0};env.env=Mock()
        result=env.step('unsupported action')
        self.assertFalse(result['valid']);self.assertEqual(result['step'],1);self.assertEqual(result['score'],0);env.env.step.assert_not_called()
    def test_private_thought_is_only_restored_outbound(self):
        with tempfile.TemporaryDirectory() as tmp:
            configure(values={'run_dir':tmp,'fake':True})
            requests=[]
            client=Client(responder=lambda x:requests.append(x) or '{"thought":"secret task description","action":"look around"}')
            with patch('hybridevo.envs.scienceworld_proxy.Client',return_value=client):
                p=Proxy('Task Description: grow a plant',lambda e:None,{},True)
                safe=p.chat([{'role':'user','content':'{GOAL}'}])
                self.assertNotIn('secret task',safe);self.assertEqual(json.loads(safe)['action'],'look around')
                p.chat([{'role':'assistant','content':safe},{'role':'user','content':'continue'}])
                self.assertIn('secret task',requests[-1]['messages'][0]['content'])
                self.assertEqual(p.calls,2)
if __name__=='__main__':unittest.main()
