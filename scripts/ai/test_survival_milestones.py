import json
import unittest

import survival_milestones as run
from milestones import cycle, MEASUREMENT
from strategy_memory import StrategyMemory


class SurvivalTest(unittest.TestCase):
    def test_budget(self):
        self.assertIsNone(run.BUDGET.evaluation_flag_cap)
        self.assertEqual(run.Survival.offset+1,1656)
        self.assertNotEqual(run.OUT,run.previous.OUT)

    @unittest.skipUnless((run.OUT/'probe/verified.json').exists(),'local probe')
    def test_restore(self):
        folder = run.OUT/'probe'
        with (folder/'game.jsonl').open() as f:
            start = json.loads(next(f))
        self.assertEqual(start['memory_status'],'FULL')
        self.assertEqual(start['resumed_from']['id'],run.KEY)
        o = start['initial']
        s = StrategyMemory.restore(start['agent_memory']['data'],o)
        self.assertEqual((s.version,len(s.ledger.rows),s.milestones.current),(18,1655,cycle(12)))
        self.assertEqual(s.milestones.measurement,MEASUREMENT)
        self.assertEqual([x['end'] for x in s.milestones.closed],[4,8,12])
        self.assertFalse((folder/'transport.jsonl').stat().st_size)
        self.assertEqual(json.loads((folder/'summary.jsonl').read_bytes())['steps'],0)
        raw = (folder/'first_input.json').read_text()
        for label in ('047F','047D-R','task047g','PREDICTION_REGISTRY'):
            self.assertNotIn(label,raw)
        p = json.loads(json.loads(raw)['prompt'])
        self.assertEqual(p['milestones'],s.milestones.context(o))
        old = json.loads((run.previous.OUT/'boards.json').read_bytes())['1655']
        self.assertEqual(old['seed_selection'],o['seed_selection'])

    @unittest.skipUnless((run.OUT/'evidence.json').exists(),'local complete archive')
    def test_chain(self):
        from collections import Counter
        from survival_archive import read
        out = run.OUT
        result = read(out/'summary.jsonl')
        data = read(out/'evidence.json')
        ms = read(out/'milestones.json')
        self.assertEqual(ms['closed'][:3],read(run.previous.OUT/'milestones.json')['closed'])
        self.assertEqual([c['end'] for c in ms['closed']],[4,8,12,16])
        self.assertEqual(ms['partial']['status'],'lost')
        end = run.OFFSET+result['steps']
        self.assertEqual([d['step'] for d in data['decisions']],list(range(1,end+1)))
        self.assertEqual(data['terminal']['outcome'],dict(done=True,outcome='lost'))
        self.assertEqual(result['ticks'],data['terminal']['tick']-191079)
        self.assertEqual(len(read(out/'ledger.json')),result['steps'])
        samples = read(out/'action_windows.json')
        self.assertEqual([s['step'] for s in samples],list(range(1656,end+1)))
        losses = Counter(x['detached']['step'] for x in read(out/'departures.json'))
        self.assertEqual([(s['step'],losses[s['step']]) for s in samples
                          if any(z[3]=='jack_in_the_box_popping' for z in s['hostile'])],
                         [(2174,5),(2509,9),(2578,10),(2580,12),(2600,3),(2667,0)])
        self.assertEqual([x['version'] for x in (r['confirmed'] for r in read(out/'reviews.json'))],
                         list(range(19,30)))
