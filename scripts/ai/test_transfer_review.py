import json
import unittest

import transfer_review as r


@unittest.skipUnless((r.RUN/'game.jsonl').exists(),'requires local run')
class TransferReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = r.prepare()
        cls.data = json.loads(cls.files['projection.json'])

    def test_inputs(self):
        p = self.data
        self.assertEqual(p['initialStrategy'],(r.RUN/'memo.txt').read_text())
        self.assertEqual(p['initialGoals'],json.loads((r.RUN/'inherited.json').read_bytes()))
        self.assertTrue(all(t['prediction'] is None for t in p['reviews'][0]['before']))
        body = self.files['input.txt'].decode()
        for marker in ('047B','047C','047D','## 重新开始的周期声明\n[','transfer_audit','历史成绩'):
            self.assertNotIn(marker,body)
        self.assertEqual(r.digest(self.files['method.md']),
                         '7e1b973dbd3befa386249ff749422c82fa6446bfb5a159294000fd39e4a2abd6')

    def test_coverage(self):
        p = self.data
        self.assertEqual(len(p['endpoints']),625)
        self.assertEqual(len(p['reviews']),7)
        self.assertEqual(len(p['assetStates']),65)
        self.assertEqual(len(p['edges']),6)
        self.assertEqual(p['endpoints'][-1][-1],[15,2750,6,6,6])
        self.assertEqual([s['start'] for s in p['gameplay']['stages']],[1,365])
        self.assertEqual(self.files['input.txt'],self.files['prompt.txt']+b'\n'+self.files['projection.json'])
