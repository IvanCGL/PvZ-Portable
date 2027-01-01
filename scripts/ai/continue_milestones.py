"""Single continuous-v1 branch from the sealed four-flag milestone handoff."""
from collections import Counter
from dataclasses import asdict
import json
import shutil
import sys
from unittest.mock import patch

from formation_review import FormationReview
from journal_continuation import (Attempts, BINARY, Budgets, CodexCLI, ENDLESS, Environment,
                                  JournalAgent, ROOT, Runner, VERIFIED, canonical, check,
                                  companion, digest, inspect_binary, save)
from milestone_pilot import export
from milestones import MEASUREMENT, cycle, guidance

PARENT = ROOT/'task047d'
OUT = ROOT/'task047e'
KEY = 'b24187d028d775bc72f970854747a050bb9d75c935cd1bfcc75775f0f5120e06'
RUN = '56c462df494d481faef21015f0561fd5'
SOURCE = PARENT/'checkpoints'/KEY
OFFSET = 624
LIMIT = 2400
BUDGET = Budgets(LIMIT,280000,10800,12)


def parent():
    path = PARENT/'game.jsonl'
    check(digest(path.read_bytes())=='8a7b3c3909d7e1c33f86777a1117e3b528291067b1cd1f0db9cdef6e7c1ee40c',
          'Parent trajectory changed')
    with path.open() as stream:
        start = json.loads(next(stream))
    check(start['run_id']==RUN==json.loads((SOURCE/'manifest.json').read_bytes())['run_id'],
          'Unexpected branch')
    return start['config']


class Branch(JournalAgent):
    offset = OFFSET

    def verify_start(self,inputs,obs,legal):
        p = json.loads(inputs['prompt'])
        s = self.strategy
        ms = s.milestones
        panel = p['milestones']
        with (self.folder/'native.jsonl').open() as stream:
            h = json.loads(next(stream))
        check(h['event']=='begin' and h['restored'] and h['tick']==obs['tick']
              and h['episode']==obs['episode_id']=='cp'+h['run'],'Observer restore mismatch')
        check(obs['phase']=='seed_selection' and obs['wave']['flags_completed']==4
              and obs['tick']==73547 and obs['revision']==OFFSET and obs['sun']==dict(balance=2750,pending=0)
              and sum(m['state']=='available' for m in obs['mowers'])==6 and
              Counter(x['type'] for x in obs['plants'] if x['working'])==
              Counter(sunflower=9,twin_sunflower=3,cabbage_pult=6,winter_melon=6,cob_cannon=2,
                      tall_nut=2,pumpkin=1,lily_pad=10),'Wrong handoff')
        check(p['initial_strategy_memo']==(PARENT/'memo.txt').read_text()
              and p['strategy_memory']==s.memory and s.version==7
              and p['prior_plan']['intent']==json.loads(companion(SOURCE).read_bytes())['data']['audit']['versions'][-1]['plan']
              and p['previous_stage']['stage']==1 and p['spatial_history']['step']==OFFSET
              and p['seen_preview']['enemy_preview']==obs['seed_selection']['enemy_preview']
              and p['resources']==s.context(obs)['resources'] and 'action_experience' not in p
              and self.history.steps==len(s.ledger.rows)==ms.cursor==OFFSET and self.calls==1 and self.transport.used==0,
              'Incomplete strategy restore')
        check(ms.measurement==MEASUREMENT and guidance(MEASUREMENT) in inputs['instructions']
              and ms.closed==json.loads((PARENT/'milestones.json').read_bytes())['closed']
              and ms.current==cycle(4) and panel==ms.context(obs) and not panel['active']
              and len(panel['previous'])==3 and not panel['previous_omitted'],'Incorrect cycle')
        save(self.folder/'first_input.json',inputs)
        save(self.folder/'verified.json',dict(parent=RUN,checkpoint=KEY,header=h,offset=OFFSET,
                                             version=s.version,request=digest(canonical(inputs))))
        print('Verified',h['run'],obs['tick'],panel['flags'],flush=True)


def run(probe):
    cfg = parent()
    return resume(probe,cfg,Branch,BUDGET,OFFSET,SOURCE,OUT)


def resume(probe,cfg,branch,budget,offset,source,out,*,physical_limit=None):
    limit = physical_limit if physical_limit is not None else budget.max_decisions
    key = source.name
    proof = inspect_binary(BINARY,True)
    check(proof['compatible'] and proof['sha256']==VERIFIED,'Observer build')
    folder = out/('probe' if probe else '')
    agent = branch(limit,stage_planning=True,mechanics=1600,mechanics_version='decision',
                   formation=FormationReview(cfg['formation_review']),decision_journal=True,
                   spatial_knowledge=True,spatial_history=True,melon_range=True)
    agent.config.update(continuous_runtime=True,continuous_strategy='continuous-v1',
                        journal_soft_v1=True,milestone=cfg['milestone'],
                        transport_v1=dict(offset=offset,replay=0,limit=limit,backoff=[3,10]))
    for k,v in cfg.items():
        if k not in ('max_calls','cli_version','transport_v1'):
            check(canonical(v)==canonical(agent.config[k]),'Config drift '+k)
    if probe:
        out.mkdir(mode=0o700,exist_ok=True)
        folder.mkdir(mode=0o700)
    else:
        check(json.loads((out/'probe/summary.jsonl').read_bytes())['reason']=='verified','Missing probe')
    save(folder/'preflight.json',proof)
    copy = shutil.copytree(source,folder/'source'/key)
    companion(copy).parent.mkdir()
    shutil.copyfile(companion(source),companion(copy))
    agent.folder,agent.probe = folder,probe
    (folder/'responses').mkdir(mode=0o700)
    path = folder/'game.jsonl'
    with (folder/'transport.jsonl').open('x') as audit,path.open('x') as stream:
        agent.transport = Attempts(limit,lambda x:print(json.dumps(x),file=audit,flush=True))
        env = Environment(BINARY,ROOT.parent/'assets',mode=ENDLESS,loadout='agent',catalog='full49')
        runner = Runner(env,agent,budget,trajectory=stream,checkpoint_dir=folder/'checkpoints',
                        resume_checkpoint=copy,resume_memory_mode='required')
        runner.observer_path = (folder/'native.jsonl').resolve()
        result, = runner.run(1)
        save(folder/'summary.jsonl',asdict(result))
        print(result.outcome,result.reason,result.steps,result.detail,flush=True)
    if probe:
        check(result.reason=='verified' and not agent.transport.used,'Probe failed')
    elif result.steps:
        export(path,folder/'milestones.json')
    return result


if __name__=='__main__':
    if sys.argv[1:]==['probe']:
        with patch.object(CodexCLI,'preflight',lambda self:self), patch.object(CodexCLI,'generate',side_effect=AssertionError):
            run(True)
    elif sys.argv[1:]==['live']:
        raise SystemExit({'error':3,'interrupted':2}.get(run(False).outcome,0))
    else:
        raise SystemExit('Expected probe or live')
