import json
import unittest

import layered_review as r


@unittest.skipUnless((r.E/'evidence.json').exists(),'local sealed run')
class LayeredReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = r.frozen()
        cls.parts = json.loads(cls.files['A.txt'].splitlines()[-1])['blocks']

    def test_shared(self):
        for name,block in zip(r.LOCAL,self.parts):
            raw = self.files[name+'.txt'].decode()
            self.assertEqual(json.loads(raw.splitlines()[-1])['blocks'],[block])
            for marker in ('047D','047E','047F','task047','opening-reserve','opening-cannon'):
                self.assertNotIn(marker,raw)

    def test_boundaries(self):
        self.assertEqual([b['steps'] for b in self.parts],[[1,624],[625,1076],[1077,1655]])
        for b in self.parts:
            a,z = b['steps']
            self.assertEqual(len(b['actions']),z-a+1)
            self.assertEqual(b['actions'].count('p'),len(b['life']))
            self.assertEqual(b['actions'].count('f'),len(b['shots']))
            self.assertTrue(all(x[0]<a and x[7]<=z for x in b['carry']))
            self.assertTrue(all(a<=x[0]<=z and x[7]<=z for x in b['life']))
            self.assertTrue(all(a<=x[0]<=x[1]<=z for x in b['contacts']))
            self.assertTrue(all(a<=x[0]<=z for key in ('plans','strategy','journal','details') for x in b[key]))
            self.assertEqual(sum(x[4] for x in b['life']),sum(x['flow']['spent'] for x in b['stages']))
            self.assertEqual([i for s in b['stages'] for w in s['waves'] for i in range(w[1],w[2]+1)],list(range(a,z+1)))
        for prev,nxt in zip(self.parts,self.parts[1:]):
            self.assertEqual(prev['stages'][-1]['board'],nxt['entry']['board'])
            live = {x[0] for x in prev['carry']+prev['life'] if not x[7]}
            self.assertEqual(live,{x[0] for x in nxt['carry']})

    def test_totals(self):
        self.assertEqual([sum(len(x[k]) for x in self.parts) for k in
                          ('life','strategy','shots','stages')],[201,18,62,6])
        self.assertEqual(sum(x[4] for b in self.parts for x in b['life']),25200)
