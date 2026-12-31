import json
import unittest

import episode_review as r


@unittest.skipUnless((r.G/'evidence.json').exists(),'requires local D/E/G archive')
class EpisodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = r.prepare()
        cls.blocks = json.loads(cls.files['projection.json'])['blocks']

    def test_scope(self):
        f = self.files
        self.assertEqual(f['input.txt'],f['prompt.txt']+b'\n'+f['projection.json'])
        self.assertEqual(json.loads(f['projection.json'])['memo'],(r.D/'memo.txt').read_text())
        self.assertEqual(json.loads(self.blocks[0]['cycle']['events'][0][1]),r.read(r.D/'inherited.json'))
        for marker in ('047D','047E','047F','047G','task047','PREDICTION_REGISTRY','## 重新开始的周期声明\n['):
            self.assertNotIn(marker,f['input.txt'].decode())
        self.assertEqual(json.loads(f['request.json'])['max_requests'],1)

    def test_chain(self):
        self.assertEqual([x['steps'] for x in self.blocks],
                         [[1,624],[625,1076],[1077,1655],[1656,2305],[2306,2678]])
        self.assertEqual([sum(len(x[k]) for x in self.blocks) for k in
                          ('life','strategy','plans','shots','stages')],[323,29,50,117,9])
        for prev,nxt in zip(self.blocks,self.blocks[1:]):
            self.assertEqual(prev['stages'][-1]['board'],nxt['entry']['board'])
        for b in self.blocks:
            lo,hi = b['steps']
            self.assertEqual(len(b['actions']),hi-lo+1)
            self.assertEqual(b['actions'].count('p'),len(b['life']))
            self.assertEqual([i for s in b['stages'] for w in s['waves'] for i in range(w[1],w[2]+1)],
                             list(range(lo,hi+1)))
            self.assertEqual(sum(p[4] for p in b['life']),sum(s['flow']['spent'] for s in b['stages']))
            self.assertTrue(all(s['legal'][0][0]==s['first'] for s in b['stages']))

    def test_terminal(self):
        self.assertEqual([b['cycle']['status'] for b in self.blocks],['complete']*4+['lost'])
        last = self.blocks[-1]
        self.assertNotIn('results',last['cycle'])
        self.assertTrue(all('errors' not in f for f in last['cycle']['forecasts']))
        self.assertFalse(last['lastAction']['before']['terminal']['done'])
        self.assertEqual(last['lastAction']['after']['terminal'],dict(done=True,outcome='lost'))
        self.assertEqual(last['lastAction']['after']['tick'],300401)
