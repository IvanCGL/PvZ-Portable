import json
import unittest

import experience_continuation as run
from strategy_memory import StrategyMemory
from milestones import cycle


class ContinuationTest(unittest.TestCase):
    def test_scope(self):
        self.assertIsNone(run.BUDGET.evaluation_flag_cap)
        self.assertGreater(run.PHYSICAL,run.BUDGET.max_decisions)
        self.assertEqual(run.Continuation.offset+1,1032)
        self.assertNotEqual(run.OUT,run.PARENT)

    @unittest.skipUnless((run.OUT/'probe/verified.json').exists(),'local probe')
    def test_restore(self):
        folder=run.OUT/'probe'
        with (folder/'game.jsonl').open() as f:
            start=json.loads(next(f))
        self.assertEqual(start['memory_status'],'FULL')
        self.assertEqual(start['resumed_from']['id'],run.KEY)
        o=start['initial']
        s=StrategyMemory.restore(start['agent_memory']['data'],o)
        self.assertEqual((s.version,len(s.ledger.rows),s.milestones.current),(11,1031,cycle(8)))
        self.assertEqual([x['end'] for x in s.milestones.closed],[4,8])
        self.assertFalse((folder/'transport.jsonl').stat().st_size)
        self.assertEqual(json.loads((folder/'summary.jsonl').read_bytes())['steps'],0)
        req=json.loads((folder/'first_input.json').read_bytes())
        run.verify_selection(start['config'],req,o)
        p=json.loads(req['prompt'])
        self.assertNotIn('initial_goal_basis',p)
        self.assertEqual(p['milestones'],s.milestones.context(o))
        self.assertEqual(p['initial_strategy_memo'],(run.PARENT/'source/chapter.txt').read_text())

    @unittest.skipUnless((run.OUT/'evidence.json').exists(),'local chain')
    def test_chain(self):
        def read(name):
            return json.loads((run.OUT/name).read_bytes())
        e=read('evidence.json')
        end=run.OFFSET+read('summary.jsonl')['steps']
        self.assertEqual([d['step'] for d in e['decisions']],list(range(1,end+1)))
        self.assertEqual(read('milestones.json')['closed'][:2],
                         json.loads((run.PARENT/'milestones.json').read_bytes())['closed'])
        self.assertEqual(e['terminal']['tick'],119007+read('summary.jsonl')['ticks'])
