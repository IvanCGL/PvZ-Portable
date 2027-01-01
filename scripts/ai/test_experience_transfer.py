"""Offline public-state fixtures and simulated declarations. No dispatch."""
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import agent_memory
import experience_transfer as x
import goal_transfer as old
from formation_review import FormationReview
from pilot_record import steps
from pvz_ai import checkpoints
from pvz_ai.codex_cli import CodexAgent, CodexCLI, schema
from pvz_ai.stage_plan import FIELDS
from test_continuous import statement
from test_milestones import advance, obs, restored
from strategy_memory import StrategyMemory
from working_audit import audit, diagnostic


def make(opts,profile):
    with patch.object(CodexCLI,'preflight',lambda cli:cli):
        a = CodexAgent(1200,stage_planning=True,formation=FormationReview(profile),
                       mechanics=1600,mechanics_version='decision',decision_journal=True,
                       spatial_knowledge=True,spatial_history=True,melon_range=True)
    a.config.update(continuous_strategy='continuous-v1',milestone=opts,continuous_runtime=True,
                    journal_soft_v1=True)
    a.reset(1)
    return a


def roundtrip(a,o,folder):
    boundary = checkpoints.location(o)
    stage = a.stage_memory.context()
    prior = stage['prior_plan']
    receipt = dict(id='fixture',memory=stage,manifest=dict(run_id='test',boundary=boundary,
                   spent=dict(steps=o['revision']),history=[]))
    data = dict(format=agent_memory.FORMAT,checkpoint='fixture',run='test',boundary=boundary,
                history=a.history.export(),feedback=a.formation.feedback(o),events=a._last_events,
                previous=a._previous[0],committed=a._previous[1],strategy=a.strategy.export(),
                strategy_runtime=a.strategy.runtime(),audit=dict(conditions=[],deviations=[],
                versions=[dict(condition=None,stage=prior['stage'],plan=prior['intent'])]))
    path = folder/'sidecar.json'
    agent_memory.publish(path,agent_memory.seal(data))
    b = make(a.config['milestone'],a.formation.profile)
    checkpoints.install_memory(b.stage_memory,stage)
    assert agent_memory.install(b,o,receipt,path,'required')['memory_status']=='FULL'
    return b


def simulate(cfg,folder,modify=False):
    folder.mkdir()
    opts,profile=cfg
    a=make(opts,profile)
    goals=json.loads(opts['initial'])
    samples={}
    for _,d,t in steps(old.OUT/'game.jsonl'):
        o=d['before']
        i=o['revision']
        a.stage_memory.observe(o)
        choose=o['phase']=='seed_selection'
        reason=a.strategy.reason(o)
        name = ('first' if not i else 'repick') if choose else (
            'ordinary' if i==1 else 'review' if reason and 'review' not in samples else None)
        if name:
            args=(o,d['legal_actions'],1200-i,None)
            samples[name]=a.prepare_input(*args)
            if name=='repick':
                a=roundtrip(a,o,folder)
                restored=a.prepare_input(*args)
                assert dict(restored,prompt=samples[name]['prompt'])==samples[name]
                assert json.loads(restored['prompt'])==json.loads(samples[name]['prompt'])
                (folder/'restored.json').write_text(x.compact(restored))
        changes=[]
        if name=='review' and modify:
            changes=[dict(goals[0],op='REVISE',version=1,description='fixture-revised'),
                     dict(goals[1],op='ABANDON',version=1)]
        label='fixture-updated' if modify and 'review' in samples else 'fixture-original'
        plan=dict.fromkeys(FIELDS,label) if reason else None
        a.stage_memory.propose(o,i+1,plan)
        a._mechanics_pending=o
        a._review_pending=(o,d['action'])
        a._strategy_reply=dict(strategy=dict(statement('PERSIST'),primary_goal=label) if reason else None,
                               milestone=x.compact(changes))
        a.confirm_step(t)
    last=t['observation']
    _,d,_=next(steps(old.OUT.parent/'task047e/game.jsonl'))
    assert last['revision']==d['before']['revision']==624 and last['phase']=='seed_selection'
    samples['cycle']=a.prepare_input(last,d['legal_actions'],576,None)
    assert len(a.strategy.milestones.closed)==1
    for key,v in samples.items():
        (folder/(key+'.json')).write_text(x.compact(v))
    return samples


def payload(v):
    return (v['instructions']+'\n\n'+v['prompt']).encode()


def compare(folder):
    folder.mkdir()
    cfg=x.transfer_config()
    a=simulate(cfg,folder/'experience')
    b=simulate(old.transfer_config()[:2],folder/'goals_only')
    changed=simulate(cfg,folder/'modified',True)
    assert b['first']==next(steps(old.OUT/'game.jsonl'))[0]['input']
    stats={}
    for name,v in a.items():
        assert schema(v)==schema(b[name])
        p=json.loads(v['prompt'])
        base=json.loads(b[name]['prompt'])
        for k in ('initial_goal_basis','initial_strategy_memo','milestones'):
            p.pop(k,None)
            base.pop(k,None)
        assert p==base
        size=len(payload(v))
        before=len(payload(b[name]))
        stats[name]=dict(bytes=size,baseline=before,delta=size-before,sha256=x.digest(payload(v)))
    (folder/'costs.json').write_text(x.compact(stats))
    return a,b,changed


class Experience(unittest.TestCase):
    def test_online_forecast_and_new_cycle(self):
        opts,_ = x.transfer_config()
        s = StrategyMemory(opts)
        goal = json.loads(opts['initial'])[0]
        first = obs(0,0,'seed_selection')
        s.context(first)
        self.assertFalse(s.milestones.current['events'][0]['issues'])
        self.assertEqual(s.milestones.current['forecasts'],[])
        note = dict(reason='fixture',news='fixture',relation='fixture')
        pred = dict(values=[None,None],basis='fixture',uncertainty='fixture',change='fixture')
        advance(s,first,obs(1),[dict(note,op='KEEP',id=goal['id'],version=1,forecast=pred)])
        boundary = obs(2,4,'seed_selection')
        advance(s,obs(1),boundary,persist=False)
        s = restored(s,boundary)
        closed, = s.milestones.closed
        self.assertEqual(closed['forecasts'][0]['values'],[None,None])
        self.assertEqual(len(closed['targets']),4)
        self.assertEqual(s.context(boundary)['milestones']['active'],[])
        fresh = dict(note,id='neutral',op='ADD',topic='fixture',description='fixture',
                     conditions=[['balance',{},'ge',0]],tradeoff='fixture',rethink='fixture')
        advance(s,boundary,obs(3,4),[fresh])
        self.assertEqual(list(s.milestones.current['active']),['neutral'])
        self.assertEqual(s.milestones.current['forecasts'],[])

    def test_source(self):
        raw=x.source()
        memo,tail,items,_=x.extract(raw)
        self.assertEqual(raw.split((x.START+'\n').encode())[1],(memo+x.END+'\n'+tail).encode())
        with self.assertRaises(ValueError):
            x.extract(raw+b' ')
        opts,profile=x.transfer_config()
        self.assertEqual(opts['measurement'],'measurement-v1.1')
        self.assertEqual(json.loads(opts['initial']),[{k:v for k,v in g.items() if k!='forecast'} for g in items])
        self.assertEqual(profile['initial_strategy_memo'],memo)
        self.assertEqual(sum(len(g['conditions']) for g in items),6)

    @unittest.skipUnless((old.OUT.parent/'task047e/game.jsonl').exists(),'requires historical fixtures')
    def test_requests(self):
        with TemporaryDirectory() as tmp:
            new,base,modified=compare(x.Path(tmp)/'sample')
        opts,profile=x.transfer_config()
        self.assertEqual(new['ordinary'],base['ordinary'])
        for k,v in new.items():
            p=json.loads(v['prompt'])
            self.assertEqual(p.get('initial_strategy_memo'),profile['initial_strategy_memo']
                             if k in ('first','repick','cycle') else None)
            self.assertEqual(p.get('initial_goal_basis'),profile['initial_goal_basis'] if k=='first' else None)
            if 'milestones' in p:
                self.assertFalse(p['milestones']['omitted'])
                self.assertTrue(all(t['prediction'] is None for t in p['milestones']['active']))
            for g in x.extract(x.source())[2]:
                self.assertNotIn(g['forecast']['basis'],payload(v).decode())
        self.assertEqual(json.loads(new['ordinary']['prompt'])['prior_plan']['intent']['stage_goal'],'fixture-original')
        p=json.loads(modified['repick']['prompt'])
        self.assertEqual(p['strategy_memory']['primary_goal'],'fixture-updated')
        active={t['id']:t for t in p['milestones']['active']}
        g,h,*_=json.loads(opts['initial'])
        self.assertNotIn(h['id'],active)
        self.assertEqual(active[g['id']]['version'],2)
        panel=json.loads(modified['cycle']['prompt'])['milestones']
        self.assertEqual((panel['flags'],panel['active']),([4,8],[]))
        self.assertNotIn(h['id'],[r[0] for r in panel['previous']])
        with self.assertRaises(ValueError):
            x.verify_selection(dict(milestone=opts,formation_review=profile,action_experience=True),
                               new['first'],dict(revision=0))

    @unittest.skipUnless((old.OUT.parent/'task047g/evidence.json').exists(),'requires complete trajectory')
    def test_history(self):
        result=audit()
        self.assertEqual((len(result['zeros']),len(result['divergent'])),(8,145))
        self.assertEqual([(i,v) for i,v,_ in result['panels']],[(2306,[10,8])])
        self.assertEqual(set(result['zeros']),{str(e['target']['plant']) for _,e in result['native']})

    def test_zero(self):
        p=dict(type='twin_sunflower',id='fixture',hp=0,working=True,occupied_layer='main',row=0,col=0,width=1)
        self.assertEqual(diagnostic(dict(plants=[p])),[2,0])
        self.assertEqual(diagnostic(dict(plants=[dict(p,working=False)])),[0,0])


if __name__=='__main__':
    unittest.main()
