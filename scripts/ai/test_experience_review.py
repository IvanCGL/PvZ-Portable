import json
import unittest

import experience_review as r
from continuation_evidence import collect, observer, verify_data


@unittest.skipUnless((r.C/'evidence.json').exists(),'local B/C archive required')
class ExperienceReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = r.prepare()
        cls.facts = json.loads(cls.files['projection.json'])
        cls.blocks = cls.facts['blocks']

    def test_rebuild(self):
        parts = [(r.B,1031),(r.C,1692)]
        evidence = collect(parts)
        observer(parts,evidence)
        self.assertEqual(verify_data(evidence)['steps'],2723)
        self.assertTrue(json.loads(json.dumps(evidence))==r.read(r.C/'evidence.json'))

    def test_scope(self):
        p = json.loads(r.read(r.B/'first_input.json')['prompt'])
        self.assertEqual(self.facts['memo'],p['initial_strategy_memo'])
        self.assertEqual(self.facts['initial_goal_basis'],p['initial_goal_basis'])
        self.assertTrue(all('forecast' not in g for g in json.loads(self.blocks[0]['cycle']['events'][0][1])))
        for name in ('047G','048B','048C','## 重新开始的周期声明\n['):
            self.assertNotIn(name,self.files['input.txt'].decode())
        self.assertEqual(r.digest(self.files['prompt.txt']),
                         '3543847c0a63794a4a513e362cbc6cbeb81ea1fac4dfbe9afc4c613b085a5e0a')

    def test_steps(self):
        self.assertEqual([i for b in self.blocks for s in b['stages'] for w in s['waves']
                          for i in range(w[1],w[2]+1)],list(range(1,2724)))
        for a,b in zip(self.blocks,self.blocks[1:]):
            self.assertEqual(a['stages'][-1]['board'],b['entry']['board'])
        for b in self.blocks:
            self.assertEqual(len(b['life']),b['actions'].count('p'))
            self.assertEqual(sum(x[4] for x in b['life']),sum(s['flow']['spent'] for s in b['stages']))

    def test_cutoff(self):
        self.assertEqual([b['cycle']['status'] for b in self.blocks],['complete']*5+['lost'])
        self.assertNotIn('results',self.blocks[-1]['cycle'])
        last = self.blocks[-1]['lastAction']
        self.assertFalse(last['before']['terminal']['done'])
        self.assertEqual(last['after']['wave'],9)
