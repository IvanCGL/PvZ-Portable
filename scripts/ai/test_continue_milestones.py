import json
import unittest

from continue_milestones import BUDGET, KEY, LIMIT, OFFSET, OUT, PARENT, parent
from milestones import MEASUREMENT, cycle
from strategy_memory import StrategyMemory


class ContinuationTest(unittest.TestCase):
    def test_budget(self):
        self.assertEqual((BUDGET.max_decisions,BUDGET.max_ticks,BUDGET.max_seconds,
                          BUDGET.evaluation_flag_cap,LIMIT),(2400,280000,10800,12,2400))

    @unittest.skipUnless((OUT/'probe/verified.json').exists(),'local sealed probe')
    def test_probe(self):
        folder = OUT/'probe'
        with (folder/'game.jsonl').open() as stream:
            start = json.loads(next(stream))
        self.assertEqual(start['resumed_from']['id'],KEY)
        self.assertEqual(start['config']['milestone'],parent()['milestone'])
        o = start['initial']
        state = StrategyMemory.restore(start['agent_memory']['data'],o)
        ms = state.milestones
        self.assertEqual(ms.current,cycle(4))
        self.assertEqual(ms.measurement,MEASUREMENT)
        self.assertEqual(ms.closed,json.loads((PARENT/'milestones.json').read_bytes())['closed'])
        self.assertEqual((o['revision'],len(state.ledger.rows),state.version),(OFFSET,OFFSET,7))
        p = json.loads(json.loads((folder/'first_input.json').read_bytes())['prompt'])
        self.assertEqual(p['milestones'],ms.context(o))
        self.assertEqual(p['initial_strategy_memo'],(PARENT/'memo.txt').read_text())
        self.assertFalse((folder/'transport.jsonl').stat().st_size)

    @unittest.skipUnless((OUT/'milestones.json').exists(),'completed local branch')
    def test_real_handoffs(self):
        from pilot_record import steps
        from continue_milestones import companion
        from milestones import evaluate
        archive = json.loads((OUT/'milestones.json').read_bytes())
        self.assertIsNone(archive['partial'])
        self.assertEqual([c['end'] for c in archive['closed']],[4,8,12])
        panels = []
        for m,d,t in steps(OUT/'game.jsonl'):
            o,n = d['before'],t['observation']
            self.assertEqual(n['revision'],OFFSET+t['index'])
            self.assertEqual(m['journal_validation']['step'],n['revision'])
            if o['phase']=='seed_selection':
                flags = o['wave']['flags_completed']
                panel = json.loads(m['input']['prompt'])['milestones']
                panels.append(flags)
                if flags%4==0:
                    self.assertEqual(panel['active'],[])
                    previous = archive['closed'][flags//4-1]
                    self.assertEqual(panel['previous'],[
                        [x['id'],x['conditions'],[r['actual'] for r in evaluate(x,previous['actual'])['tests']]]
                        for x in sorted(previous['active'].values(),key=lambda x:x['id'])])
                else:
                    self.assertEqual(panel['flags'],[flags-2,flags+2])
                    self.assertTrue(panel['active'])
            if n['phase']=='seed_selection':
                key, = (p.parent for p in (OUT/'checkpoints').glob('*/manifest.json')
                        if json.loads(p.read_bytes())['boundary']['revision']==n['revision'])
                s = StrategyMemory.restore(json.loads(companion(key).read_bytes())['data'],n)
                self.assertEqual(s.milestones.closed,archive['closed'][:n['wave']['flags_completed']//4])
                self.assertEqual(len(s.ledger.rows),n['revision'])
        self.assertEqual(panels,[4,6,8,10])
        self.assertEqual((n['phase'],n['wave']['flags_completed']),('seed_selection',12))
