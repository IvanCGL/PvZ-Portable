"""Offline source integrity, chooser parity and simulated continuation."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import experience_pilot as pilot
import experience_source as v2
import experience_transfer as v1
from pilot_record import steps
from pvz_ai.codex_cli import CodexCLI
from test_experience_transfer import simulate, payload

NEW = '048c-r'
OLD = '047g-r'
LOCAL = pilot.ROOT/'task048c_r'


def first(name):
    call, decision, _ = next(steps(pilot.OUT/'game.jsonl'))
    with patch.object(CodexCLI,'preflight',lambda c:c), patch.object(CodexCLI,'generate',side_effect=AssertionError):
        a = pilot.make(name)
        a.reset(1)
        o = decision['before']
        a.stage_memory.observe(o)
        request = a.prepare_input(o,decision['legal_actions'],pilot.PHYSICAL,None)
    with TemporaryDirectory() as tmp:
        a.folder = Path(tmp)
        (a.folder/'native.jsonl').write_text(json.dumps(dict(event='begin',episode=o['episode_id'],restored=False)))
        a.verify_start(request,o,[])
        if json.loads((a.folder/'verified.json').read_bytes())['source'] != v2.load(name)[0]['sha256']:
            raise AssertionError('Wrong source receipt')
    return call['input'],request


def cost(request):
    p = json.loads(request['prompt'])
    panel = p.get('milestones',{})
    return dict(total=len(payload(request)),sha256=v2.digest(payload(request)),
                **{k:len(v2.compact(p[k]).encode()) if k in p else 0
                   for k in ('initial_strategy_memo','initial_goal_basis','milestones')},
                active=len(v2.compact(panel['active']).encode()) if panel.get('active') else 0)


def samples(folder):
    folder.mkdir()
    stats = {}
    for name in (OLD,NEW):
        examples = simulate(v2.transfer_config(name),folder/name)
        _,request = first(name)
        (folder/name/'pilot.json').write_text(v2.compact(request))
        stats[name] = {k:cost(v) for k,v in dict(examples,pilot=request).items()}
    (folder/'costs.json').write_text(v2.compact(stats))


class Sources(unittest.TestCase):
    def test_old(self):
        spec,tail,items,(opts,profile) = v2.load(OLD)
        memo,original,goals,_ = v1.extract(v1.source())
        self.assertEqual((memo,original,goals),(profile['initial_strategy_memo'],tail,items))
        self.assertEqual(opts,v1.transfer_config()[0])
        self.assertEqual(profile['initial_goal_basis'],v1.transfer_config()[1]['initial_goal_basis'])

    def test_ranges(self):
        raw = '标题\n甲\n[]'.encode()
        spec = dict(sha256=v2.digest(raw),chapter=dict(lines=[2,2],sha256=v2.digest('甲\n'.encode())),
                    declaration=dict(bytes=[len(raw)-2,len(raw)],sha256=v2.digest(b'[]')))
        self.assertEqual(v2.extract(raw,spec),('甲\n','[]'))
        with self.assertRaises(ValueError):
            v2.extract(raw+b' ',spec)
        for change in (dict(sha256='bad'),dict(lines=[2,3]),dict(lines=[0,1]),dict(bytes=[0,1])):
            with self.assertRaises(ValueError):
                v2.extract(raw,dict(spec,chapter={**spec['chapter'],**change}))

    def test_schema(self):
        g = v2.load(NEW)[2][0]
        for n in (0,1,3,6):
            goals = [dict(g,id=str(i)) for i in range(n)]
            self.assertEqual(v2.validate(v2.compact(goals)),goals)
        with self.assertRaisesRegex(ValueError,'omit'):
            v2.validate(v2.compact([dict(g,id=str(i)) for i in range(40)]))
        for items in ([g,g],[dict(g,op='KEEP')],[dict(g,conditions=[])],
                      [dict(g,conditions=[['rows',{'working':1},'eq',1]],forecast=dict(g['forecast'],values=[1]))],
                      [dict(g,forecast={})],[dict(g,reason='')],[dict(g,extra=True)]):
            with self.assertRaises(ValueError):
                v2.validate(v2.compact(items))

    def test_new(self):
        spec,tail,items,(opts,profile) = v2.load(NEW)
        self.assertEqual((len(items),sum(len(g['conditions']) for g in items)),(5,8))
        self.assertEqual(json.loads(opts['initial']),[{k:g[k] for k in v2.CORE+v2.BASIS} for g in items])
        self.assertEqual(profile['initial_goal_basis'],{g['id']:{k:g[k] for k in v2.BASIS} for g in items})
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/'archive'
            v2.archive(NEW,folder)
            self.assertEqual((folder/'declaration.txt').read_bytes(),tail.encode())
            with self.assertRaises(FileExistsError):
                v2.archive(NEW,folder)

    @unittest.skipUnless(LOCAL.exists(),'requires local review')
    def test_local_freeze(self):
        def read(name):
            return json.loads((LOCAL/name).read_bytes())
        spec,tail,items,(_,profile) = v2.load(NEW)
        raw = (LOCAL/'first_review.txt').read_bytes()
        self.assertEqual(raw,(v2.ROOT/spec['report']).read_bytes())
        self.assertEqual(read('result.json')['text_sha256'],spec['sha256'])
        for k,h in read('manifest.json')['sha256'].items():
            self.assertEqual(v2.digest((LOCAL/k).read_bytes()),h)
        s = read('slice.json')
        chapter = (LOCAL/'chapter.txt').read_bytes()
        self.assertEqual(raw[s['start']:s['start']+s['length']],chapter)
        self.assertEqual(v2.digest(chapter),s['sha256'])
        self.assertEqual(chapter.partition(b'\n')[2],profile['initial_strategy_memo'].encode())
        self.assertEqual(tail.encode(),(LOCAL/'candidate.txt').read_bytes())
        state = read('candidate.json')
        self.assertEqual(state,read('comparison.json')['048c_r'])
        self.assertEqual(items,json.loads(state['events'][0]['raw']))

    @unittest.skipUnless((pilot.OUT/'game.jsonl').exists(),'requires fresh fixture')
    def test_pilot(self):
        old,reproduced = first(OLD)
        self.assertEqual(old,reproduced)
        _,request = first(NEW)
        self.assertEqual(request['instructions'],old['instructions'])
        p,q = [json.loads(x['prompt']) for x in (request,old)]
        self.assertEqual(set(p),set(q))
        self.assertEqual({k for k in p if p[k]!=q[k]},
                         {'initial_strategy_memo','initial_goal_basis','milestones'})
        opts,profile = v2.transfer_config(NEW)
        panel = p['milestones']
        self.assertEqual((len(panel['active']),panel['omitted']),(5,0))
        self.assertTrue(all(g['prediction'] is None and None not in g['current'] for g in panel['active']))
        p['initial_strategy_memo']+='!'
        with self.assertRaises(ValueError):
            v1.verify_selection(dict(milestone=opts,formation_review=profile),
                                dict(request,prompt=v2.compact(p)),dict(revision=0))

    @unittest.skipUnless((pilot.ROOT/'task047e/game.jsonl').exists(),'requires archived fixtures')
    def test_later(self):
        cfg = v2.transfer_config(NEW)
        with TemporaryDirectory() as tmp:
            plain = simulate(cfg,Path(tmp)/'plain')
            changed = simulate(cfg,Path(tmp)/'changed',True)
            old = simulate(v2.transfer_config(OLD),Path(tmp)/'old')
        self.assertEqual(old['ordinary'],plain['ordinary'])
        for k,x in plain.items():
            p = json.loads(x['prompt'])
            self.assertEqual(p.get('initial_strategy_memo'),cfg[1]['initial_strategy_memo']
                             if k in ('first','repick','cycle') else None)
            self.assertEqual('initial_goal_basis' in p,k=='first')
            self.assertFalse(p.get('milestones',{}).get('omitted'))
        self.assertEqual(json.loads(plain['cycle']['prompt'])['milestones']['active'],[])
        p = json.loads(changed['repick']['prompt'])
        self.assertEqual(p['strategy_memory']['primary_goal'],'fixture-updated')
        active = {g['id']:g['version'] for g in p['milestones']['active']}
        self.assertEqual(active['opening-supply'],2)
        self.assertNotIn('opening-fire',active)
