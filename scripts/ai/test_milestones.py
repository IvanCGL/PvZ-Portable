"""Engineering-only synthetic targets. Never loaded by an experiment."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from milestones import Milestones, Measures, compare, evaluate, read_metric, VERSION, NOTE, point
from strategy_memory import StrategyMemory
from pilot_record import steps
from evidence_review import PARTS, OUT
from pvz_ai.codex_cli import schema, BackendError
from test_continuous import statement
from test_journal_soft import decoded, CORE, INPUT
from milestone_pilot import export, PROMPT, PROMPTS

TEST = dict(topic='engineering-test',id='synthetic',op='ADD',conditions=[['balance',{},'ge',9]],
            forecast=dict(values=[7],basis='test',uncertainty='test',change='test'))
CONFIG = dict(format=VERSION,initial=json.dumps([TEST]))


def obs(i,flags=0,phase='playing'):
    return dict(episode_id='test',revision=i,tick=i*100,survival_stage=flags//2,
                wave=dict(flags_completed=flags),phase=phase,terminal=dict(done=phase=='lost',
                outcome='lost' if phase=='lost' else None),board=dict(terrain=[['grass']*3]*2),
                plants=[],sun=dict(balance=0,pending=0),collectible_sun=[],mowers=[])


def advance(s,o,n,edits=(),persist=True):
    a = dict(type='select_seeds' if o['phase']=='seed_selection' else 'wait')
    t = dict(observation=n,executed_ticks=100,events=[])
    reply = dict(milestone=json.dumps(edits),strategy=statement('PERSIST' if persist else 'TEMPORARY'))
    s.confirm(o,a,t,reply,dict(cancelled=False,committed=True))


def restored(s,n):
    data = dict(boundary=n,strategy=s.export(),strategy_runtime=s.runtime())
    return StrategyMemory.restore(json.loads(json.dumps(data)),n)


class Tests(unittest.TestCase):
    def test_selection(self):
        from unittest.mock import patch
        from milestone_pilot import config, compact, COMMON, HEADING, MEMO
        inputs = {'engineering-test': True}
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/'input.txt').write_text('\n'.join([PROMPT,COMMON,compact(inputs)]))
            body = HEADING+CONFIG['initial']+'\n'+MEMO+'engineering-test memo'
            with patch('milestone_pilot.selection',return_value=inputs), patch(
                    'milestone_pilot.archived',return_value=(inputs,body,'test')):
                opts,profile = config(folder)
            self.assertEqual(opts,CONFIG)
            self.assertEqual(profile['initial_strategy_memo'],'engineering-test memo')
            self.assertNotIn('synthetic',PROMPT)

    def test_versions(self):
        m = Milestones(CONFIG['initial'])
        o = obs(0)
        m.begin(o)
        m.apply([dict(op='KEEP',id='synthetic',version=1,forecast=dict(values=[[1,3]]))],o,2,'test')
        self.assertEqual(m.context(o)['active'][0]['prediction'],[[1,3]])
        for version,value in enumerate([20,0],1):
            m.apply([dict(op='REVISE',version=version,id='synthetic',
                          conditions=[['balance',{},'ge',value]])],o,version+2,'test')
        self.assertIsNone(m.context(o)['active'][0]['prediction'])
        result=m.result(o,'interrupted')
        self.assertEqual([t['tests'][0]['delta'] for t in result['results']],[-9,-20,0])
        self.assertEqual([p['errors'][0]['delta'] for p in result['forecasts']],[-7,-1])
        m.apply([dict(TEST,op='REPLACE',version=3,new_id='replacement')],o,5,'test')
        m.apply([dict(op='ABANDON',id='replacement',version=1)],o,6,'test')
        self.assertFalse(m.current['active'])
        self.assertEqual(len(m.current['targets']),4)
        self.assertEqual(len(result['targets']),3)

    def test_auxiliary(self):
        m=Milestones('invalid')
        o=obs(0)
        m.begin(o)
        m.apply([TEST,dict(TEST,op='KEEP',version=10),None,dict(op='SKIP',topic='engineering-test')],o,1,'test')
        self.assertIn([1,'stale or missing reference'],m.current['events'][-1]['issues'])
        self.assertEqual(len(m.current['targets']),1)
        m.apply([dict(TEST,id='test2',forecast=None,conditions=[['not_supported',{},'ge',0]])],o,2,'test')
        self.assertIsNone(m.result(o,'lost')['results'][1]['met'])
        self.assertTrue(m.current['events'][-1]['issues'])
        inputs=dict(INPUT,milestone=VERSION,strategic_review=True)
        answer=dict(CORE,strategy=statement('TEMPORARY'),journal='FOLLOW')
        self.assertIsNone(decoded(answer,inputs)[0]['milestone'])
        self.assertEqual(decoded(dict(answer,milestone='bad'),inputs)[0]['choice'],1)
        with self.assertRaises(BackendError):
            decoded(dict(answer,choice=5,milestone='bad'),inputs)

    def test_multiple_topics(self):
        m=Milestones([TEST,dict(TEST,id='synthetic2',topic='engineering-test2',
            conditions=[['balance',{},'range',[0,1]],['present',{},'eq',False],['empty',{},'le',6]])])
        o=obs(0)
        m.begin(o)
        result=m.result(o,'interrupted')
        self.assertTrue(result['results'][1]['met'])
        self.assertFalse(result['results'][0]['met'])
        self.assertIsNone(compare(0,'range',[5,0])['met'])
        self.assertIsNone(compare(False,'eq',0)['met'])
        self.assertIsNone(read_metric('income_rate',{},result['actual']))

    def test_boundary(self):
        s=StrategyMemory(CONFIG)
        start=obs(0,0,'seed_selection')
        self.assertEqual(len(s.context(start)['milestones']['active']),1)
        advance(s,start,obs(1))
        two=obs(2,2,'seed_selection')
        advance(s,obs(1),two,persist=False)
        s=restored(s,two)
        self.assertEqual(s.context(two)['milestones']['flags'],[0,4])
        advance(s,two,obs(3),[dict(TEST,op='KEEP',version=1)])
        self.assertEqual(s.version,2)
        self.assertEqual(len(s.milestones.current['targets']),1)
        transition=obs(4,4,'stage_transition')
        advance(s,obs(3),transition,persist=False)
        four=obs(5,4,'seed_selection')
        advance(s,transition,four,persist=False)
        self.assertEqual(s.milestones.closed[0]['actual']['step'],5)
        self.assertEqual(s.milestones.closed[0]['reached']['step'],4)
        self.assertEqual(len(s.milestones.closed[0]['forecasts']),2)
        s=restored(s,four)
        self.assertFalse(s.context(four)['milestones']['active'])
        self.assertTrue(s.context(four)['milestones']['previous'])
        advance(s,four,obs(6,4),[TEST])
        advance(s,obs(6,4),obs(7,8,'seed_selection'),persist=False)
        self.assertEqual([x['end'] for x in s.milestones.closed],[4,8])
        self.assertEqual(s.milestones.closed[1]['actual']['cycle']['active'],100)

    def test_stable(self):
        m=Milestones(CONFIG['initial'])
        o=obs(0)
        first=m.context(o)
        for i in range(500):
            m.apply([],o,i,'test')
        self.assertEqual(m.context(o),first)
        self.assertFalse(StrategyMemory().milestones)

    def test_sizes(self):
        s=StrategyMemory(CONFIG)
        from journal_contract import instructions
        inputs=dict(instructions=instructions(),prompt='{\n}',stage_schema_version='stage-plan-v1',journal=True,
                    choice_count=1,min_ticks=100,max_ticks=1000)
        history=type('Test',(),dict(steps=0))()
        print('selection delta',len(PROMPT.encode())-len(PROMPTS['selection'].encode()))
        for phase,elapsed in [('seed_selection',0),('playing',12000),('playing',0)]:
            other=StrategyMemory()
            s.elapsed=other.elapsed=elapsed
            a,b=[x.attach(inputs,obs(0,0,phase),history) for x in (s,other)]
            if not elapsed and phase=='playing':
                self.assertEqual(a,b)
            print(phase,elapsed,sum(len(a[k].encode())-len(b[k].encode()) for k in ['instructions','prompt']),
                  len(json.dumps(schema(a)))-len(json.dumps(schema(b))))

    def test_partial_export(self):
        for phase,status in [('playing','interrupted'),('lost','lost')]:
            with TemporaryDirectory() as temp:
                p=Path(temp)/'game'
                rows=[dict(initial=obs(0,0,'seed_selection'),config=dict(milestone=CONFIG),run_id='test',kind='episode_start'),
                      dict(kind='model_call',index=1,output=json.dumps(dict(strategy=statement('PERSIST'),milestone='[]'))),
                      dict(kind='decision',index=1,action=dict(type='select_seeds')),
                      dict(kind='transition',index=1,observation=obs(1,0,phase),executed_ticks=100,
                           events=[],plan_resolution=dict(committed=True,cancelled=False))]
                p.write_text(''.join(json.dumps(x)+'\n' for x in rows))
                export(p,p.with_suffix('.json'))
                data=json.loads(p.with_suffix('.json').read_text())
                self.assertEqual(data['partial']['status'],status)
                self.assertEqual(data['timeline'][0]['active'],{'synthetic':1})


@unittest.skipUnless((OUT/'resource_statistics.json').exists(),'local public history required')
class History(unittest.TestCase):
    def test_chain(self):
        ledger=json.loads((OUT/'resource_statistics.json').read_bytes())['ledger']
        with TemporaryDirectory() as temp:
            dest=Path(temp)/'legacy'
            export(PARTS[0][0]/'game.jsonl',dest)
            self.assertEqual(json.loads(dest.read_bytes()),dict(enabled=False))
        m=Milestones('[]')
        last=0
        for folder,limit in PARTS:
            from resource_ledger import ResourceLedger
            local=None
            for call,d,t in steps(folder/'game.jsonl'):
                if t['index']>limit:
                    break
                o,n=d['before'],t['observation']
                local=local or ResourceLedger(o)
                local.confirm(d['action'],t)
                m.confirm(o,d['action'],t,local.rows[-1],{},None,None)
                i=n['revision']
                self.assertEqual(i,last+1)
                last=i
                ref=ledger[i-1]
                facts=m.metrics.facts(n) if not m.closed or m.closed[-1]['actual']['step']!=i else m.closed[-1]['actual']
                for k in ('balance','pending','equivalent','stock'):
                    self.assertEqual(facts[k],ref[k],(i,k))
                self.assertEqual(facts['game']['sources'],ref['by_source'])
                self.assertEqual(facts['game']['costs'],ref['categories'])
                for k in ('income','spent','net','active'):
                    self.assertEqual(facts['game'][k],ref['total'][k])
                if i==666:
                    self.assertEqual(read_metric('count',dict(type='cob_cannon'),facts),6)
                    self.assertEqual(read_metric('occupied',dict(type='cob_cannon'),facts),12)
                    self.assertEqual(read_metric('present',dict(layer='base',rows=[3]),facts),True)
                if n['phase']=='seed_selection':
                    m=Milestones.restore(json.loads(json.dumps(m.export())),n)
        self.assertEqual(len(m.closed),5)
        for c in m.closed+[m.result(n,'lost')]:
            x=c['actual']
            self.assertFalse(c['targets'])
            print(c['status'],x['flags'],x['step'],x['tick'],x['cycle']['income'],x['cycle']['spent'],
                  x['balance'],x['pending'],x['stock'],x['equivalent'],len(x['plants']),x['mowers'])

    def test_offline_pipeline(self):
        # No target assigned to history. Only exercise the optional transport field.
        from unittest.mock import patch
        from run_continuous import make_agent
        from pvz_ai.codex_cli import CodexCLI
        from agent_memory import build
        from read_trajectory import read_episodes
        source=PARTS[0][0]/'game.jsonl'
        with patch.object(CodexCLI,'preflight',lambda self:self):
            agent=make_agent()
        agent.config.update(milestone=dict(format=VERSION,initial='[]'),continuous_runtime=True)
        agent.reset(1)
        receipts=[]
        sizes={}
        def replay(_,inputs):
            out=json.loads(call['output'])
            if inputs.get('strategic_review'):
                out['milestone']='[]'
                self.assertIn(NOTE,inputs['instructions'])
                self.assertIn('milestones',json.loads(inputs['prompt']))
            else:
                self.assertNotIn('milestone',schema(inputs)['properties'])
            sizes[call['index']]=sum(len(inputs[k].encode())-len(call['input'][k].encode())
                                     for k in ('instructions','prompt'))
            return dict(output=json.dumps(out))
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.jsonl'
            with patch.object(CodexCLI,'generate',replay),source.open() as src,path.open('w') as dst:
                for row in map(json.loads,src):
                    if row['kind']=='episode_start':
                        row['config'].update(milestone=agent.config['milestone'],continuous_runtime=True)
                    if row['kind']=='model_call':
                        call=row
                        continue
                    if row['kind']=='decision':
                        decision=agent.decide(row['before'],row['legal_actions'])
                        self.assertEqual(decision.action,row['action'])
                        sent,=agent.drain_calls()
                        call.update(input=sent['input'],output=sent['output'])
                        print(json.dumps(call),file=dst)
                    if row['kind']=='transition':
                        agent.confirm_step(row)
                        obs_at=row['observation']
                    if row['kind']=='checkpoint_saved':
                        receipts.append((row['checkpoint'],obs_at,agent.strategy.milestones.export()))
                    print(json.dumps(row),file=dst)
            with path.open() as stream:
                result,=read_episodes(stream)
            self.assertEqual(result['reason'],'flag_limit')
            self.assertEqual(len(receipts),2)
            for receipt,n,live in receipts:
                data=build(path,receipt)['data']
                recovered=StrategyMemory.restore(data,n)
                self.assertEqual(recovered.milestones.export(),live)
            self.assertEqual(sum(v==0 for v in sizes.values()),659)
            print('wire',[(k,v) for k,v in sizes.items() if v])
