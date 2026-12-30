import json
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path

import goal_transfer as g
from formation_review import FormationReview
from pilot_record import steps
from pvz_ai.codex_cli import CodexCLI, CodexAgent
from strategy_memory import StrategyMemory
from milestones import FILTER_NOTE, NOTE, MEASUREMENT
from test_milestones import obs, advance, restored


@unittest.skipUnless((g.SOURCE/'candidate.txt').exists(),'Requires archived selection and candidate')
class Transfer(unittest.TestCase):
    def test_first_input(self):
        opts,profile,raw = g.transfer_config()
        self.assertEqual(json.loads(opts['initial']),[{k:x[k] for k in g.FIELDS} for x in json.loads(raw)])
        prior,d,_ = next(steps(g.BASE/'game.jsonl'))
        received=[]
        with patch.object(CodexCLI,'preflight',lambda self:self), patch.object(
                CodexCLI,'generate',lambda _,inputs:received.append(inputs) or dict(output=prior['output'])):
            agent=CodexAgent(1200,stage_planning=True,mechanics=1600,mechanics_version='decision',
                             formation=FormationReview(profile),decision_journal=True,
                             spatial_knowledge=True,spatial_history=True,melon_range=True)
            agent.config.update(continuous_strategy='continuous-v1',milestone=opts)
            agent.reset(1)
            agent.decide(d['before'],d['legal_actions'])
        new,=received
        g.verify_request(new,d['before'],opts,profile)
        a,b=map(lambda x:json.loads(x['prompt']),(new,prior['input']))
        for x in (a,b):
            x.pop('milestones')
        self.assertEqual(a,b)
        self.assertEqual(new['instructions'],prior['input']['instructions'].replace(NOTE,NOTE+'\n'+FILTER_NOTE))
        self.assertEqual(agent.strategy.milestones.current['forecasts'],[])

    def test_continuity(self):
        opts,_,_=g.transfer_config()
        s=StrategyMemory(opts)
        first=obs(0,0,'seed_selection')
        g1,_,_=json.loads(opts['initial'])
        base=dict(id=g1['id'],version=1)
        advance(s,first,obs(1),[dict(base,op='KEEP',forecast=dict(values=[None,None]))])
        two=obs(2,2,'seed_selection')
        advance(s,obs(1),two,persist=False)
        s=restored(s,two)
        advance(s,two,obs(3),[dict(g1,op='REVISE',version=1,description='test only')])
        end=obs(4,4,'seed_selection')
        advance(s,obs(3),end,persist=False)
        ms=restored(s,end).milestones
        self.assertEqual(ms.measurement,MEASUREMENT)
        c,=ms.closed
        self.assertEqual((len(c['targets']),len(c['forecasts']),c['active'][g1['id']]['version']),(4,1,2))
        self.assertEqual(c['forecasts'][0]['version'],1)
        self.assertTrue(all(e['support']=='full' for e in c['results']))

    def test_exclusive(self):
        with TemporaryDirectory() as tmp, patch.object(g,'OUT',Path(tmp)/'test'):
            g.prepare()
            with self.assertRaises(FileExistsError):
                g.prepare()
        self.assertNotIn(g.OUT.resolve(),[g.BASE.resolve(),g.SOURCE.resolve()])


@unittest.skipUnless((g.OUT/'milestones.json').exists(),'Requires completed transfer archive')
class ConfirmedRun(unittest.TestCase):
    def test_audit(self):
        from goal_transfer_audit import audit
        data = audit()
        self.assertEqual(data,json.loads((g.OUT/'transfer_audit.json').read_bytes()))
        opts,profile,_=g.transfer_config()
        cfg = []
        for folder in (g.BASE,g.OUT):
            with (folder/'game.jsonl').open() as f:
                cfg.append(json.loads(next(f))['config'])
        self.assertEqual(dict(cfg[0],milestone=opts),cfg[1])
        old,new=[next(steps(p/'game.jsonl'))[0]['input'] for p in (g.BASE,g.OUT)]
        self.assertEqual(new['instructions'],old['instructions'].replace(NOTE,NOTE+'\n'+FILTER_NOTE))
        a,b=[json.loads(x['prompt']) for x in (old,new)]
        self.assertEqual(dict(a,milestones=b['milestones']),b)
        self.assertEqual(b['initial_strategy_memo'],profile['initial_strategy_memo'])
        self.assertTrue(all(t['support']=='full' for row in data['task047d']['rows'] for t in row['initial']))
        end=json.loads((g.OUT/'milestones.json').read_bytes())['closed'][0]
        self.assertEqual(data['comparison']['task047d']['final'],
                         [end['results'][end['targets'].index(t)] for t in end['active'].values()])
