"""Offline checks only. Never call live() from these tests."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experience_pilot import BUDGET, PHYSICAL, OUT, ROOT, make
from pilot_record import steps
from pvz_ai.codex_cli import CodexCLI


class PilotTests(unittest.TestCase):
    @unittest.skipUnless((ROOT/'task048a/source/config.json').exists(),'requires frozen source')
    @patch.object(CodexCLI,'preflight',lambda cli:cli)
    def test_gate(self):
        self.assertEqual(BUDGET.evaluation_flag_cap,8)
        self.assertGreater(PHYSICAL,BUDGET.max_decisions)
        a=make()
        a.reset(1)
        d=next(steps(ROOT/'task047d/game.jsonl'))[1]
        o=d['before']
        a.stage_memory.observe(o)
        inputs=a.prepare_input(o,d['legal_actions'],PHYSICAL,None)
        with TemporaryDirectory() as tmp:
            a.folder=Path(tmp)
            header=dict(event='begin',episode=o['episode_id'],restored=True)
            native=a.folder/'native.jsonl'
            native.write_text(json.dumps(header))
            with self.assertRaises(ValueError):
                a.verify_start(inputs,o,[])
            native.write_text(json.dumps(dict(header,restored=False)))
            p=json.loads(inputs['prompt'])
            p['milestones']['active'].pop()
            with self.assertRaises(ValueError):
                a.verify_start(dict(inputs,prompt=json.dumps(p)),o,[])
            a.verify_start(inputs,o,[])
            self.assertEqual(json.loads((a.folder/'first_input.json').read_bytes()),inputs)

    @unittest.skipUnless((OUT/'checked.json').exists(),'requires verified run')
    def test_actual_handoffs(self):
        expected=json.loads((OUT/'first_input.json').read_bytes())
        panels=[]
        for m,d,t in steps(OUT/'game.jsonl'):
            if m['index']==1:
                self.assertEqual(expected,m['input'])
            if d['before']['phase']=='seed_selection':
                panel=json.loads(m['input']['prompt'])['milestones']
                panels.append((panel['flags'],len(panel['active'])))
        self.assertEqual(panels,[([0,4],4),([0,4],4),([4,8],0),([4,8],3)])
        self.assertEqual(t['observation']['phase'],'seed_selection')
        self.assertEqual(t['observation']['wave']['flags_completed'],8)
        self.assertEqual(t['index'],json.loads((OUT/'checked.json').read_bytes())[-1][0])
