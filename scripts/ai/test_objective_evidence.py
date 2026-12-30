import json
import unittest

import evidence_review as review
from objective_evidence import extend, verify, projection


class EvidenceTest(unittest.TestCase):
    def test_gap(self):
        spans = []
        for i in (1,2,4,5):
            extend(spans,i,i*100)
        self.assertEqual(spans,[[1,2,100,200],[4,5,400,500]])


@unittest.skipUnless((review.BASE/'input.txt').exists(),'local historical archive required')
class HistoricalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = review.prepare()

    def test_prefix(self):
        raw = (review.BASE/'input.txt').read_bytes()
        self.assertEqual(self.files['input.txt'],raw+b'\n'+self.files['legend.txt']+b'\n'+self.files['evidence_projection.json'])
        self.assertEqual(self.files['schema.json'],(review.BASE/'schema.json').read_bytes())

    def test_events(self):
        a = json.loads(self.files['asset_lifecycle.json'])
        self.assertEqual(sum(len(x['cells'])==2 for x in a.values() if 'cells' in x),6)
        self.assertEqual(sum(x['exit'][-1]=='shovel' for x in a.values()),34)
        self.assertEqual(sum(x['exit'][-1]=='departure' for x in a.values()),145)
        self.assertEqual(sum(x['exit'][-1]=='upgrade' for x in a.values()),26)
        self.assertEqual(sum(x['seed']=='cob_cannon' and len(x['parents'])==2 for x in a.values()),6)
        self.assertEqual(len(json.loads(self.files['spatial_utilization.json'])),54)
        self.assertEqual(json.loads(self.files['coverage.json'])['observer']['timing.cob/created'],447)

    def test_reproduce(self):
        names = ['resource_statistics','decisions','asset_lifecycle','plan_evidence',
                 'opportunity_windows','spatial_utilization','terminal']
        data = {k:json.loads(self.files[k+'.json']) for k in names}
        data['asset_lifecycle'] = {int(k):v for k,v in data['asset_lifecycle'].items()}
        data['opportunity_windows']['cards'] = {int(k):v for k,v in data['opportunity_windows']['cards'].items()}
        self.assertEqual(verify(data),json.loads(self.files['verification.json']))
        self.assertEqual(projection(data),json.loads(self.files['evidence_projection.json']))
