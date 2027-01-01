"""Required-memory continuation of the first experience pilot. No fresh mode."""
import json
import sys
from unittest.mock import patch

from agent_memory import check_memory
from continue_milestones import resume
from experience_pilot import OUT as PARENT, configuration
from experience_transfer import SHA, verify_selection
from journal_continuation import (Budgets, CodexCLI, JournalAgent, ROOT, canonical,
                                  check, companion, digest, save)
from milestones import MEASUREMENT, cycle, guidance
from pvz_ai.checkpoints import read_bundle
from spatial_history import positions

OUT = ROOT/'task048c'
KEY = 'd6ae88920dbf14efb5ad622b194db8ec2f04e69ec0f7ed2736c1d05fdb4eab50'
RUN = '3019da0e59794b9cb07d1480928e524a'
SOURCE = PARENT/'checkpoints'/KEY
OFFSET = 1031
BUDGET = Budgets(10000,1500000,54000,None)
PHYSICAL = 11000


def parent():
    path = PARENT/'game.jsonl'
    check(digest(path.read_bytes())=='26b3dc9891059f47805199335a485a49c9c5e5602e81a97094e6155ce0a8e44e',
          'Parent trajectory changed')
    with path.open() as stream:
        start = json.loads(next(stream))
    cfg = start['config']
    check((cfg['milestone'],cfg['formation_review'])==configuration()
          and json.loads((PARENT/'verified.json').read_bytes())['source']==SHA,'Transfer mismatch')
    manifest = json.loads((SOURCE/'manifest.json').read_bytes())
    receipt,o,_ = read_bundle(SOURCE,manifest['compat'])
    check_memory(json.loads(companion(SOURCE).read_bytes()),receipt,o)
    check(start['run_id']==RUN==manifest['run_id'] and o['revision']==OFFSET,'Wrong checkpoint')
    return cfg


class Continuation(JournalAgent):
    offset = OFFSET

    def verify_start(self,inputs,obs,legal):
        verify_selection(self.config,inputs,obs)
        p = json.loads(inputs['prompt'])
        s = self.strategy
        ms = s.milestones
        panel = p['milestones']
        side = json.loads(companion(SOURCE).read_bytes())['data']
        with (self.folder/'native.jsonl').open() as stream:
            h = json.loads(next(stream))
        check(h['event']=='begin' and h['restored'] and h['tick']==obs['tick']
              and h['episode']==obs['episode_id']=='cp'+h['run'],'Observer mismatch')
        check(obs['phase']=='seed_selection' and obs['wave']['flags_completed']==8
              and obs['tick']==119007 and obs['revision']==OFFSET and not legal
              and obs['seed_selection']['count']==10 and len(obs['seed_selection']['candidates'])==49
              and obs['sun']==dict(balance=2500,pending=0)
              and sum(m['state']=='available' for m in obs['mowers'])==6
              and len({c for x in obs['plants'] if x['occupied_layer'] for c in positions(x)})==50
              and p['resources']['equivalent']==15,'Wrong handoff')
        check(p['strategy_memory']==s.memory==side['strategy']['memory'] and s.version==11
              and p['prior_plan']['intent']==side['audit']['versions'][-1]['plan']
              and p['previous_stage']['stage']==3 and p['spatial_history']['step']==OFFSET
              and p['seen_preview']['enemy_preview']==obs['seed_selection']['enemy_preview']
              and p['resources']==s.context(obs)['resources']
              and self.history.steps==len(s.ledger.rows)==ms.cursor==OFFSET
              and self.calls==1 and self.transport.used==0,'Incomplete strategy restore')
        check(ms.measurement==MEASUREMENT and guidance(MEASUREMENT) in inputs['instructions']
              and ms.closed==json.loads((PARENT/'milestones.json').read_bytes())['closed']
              and len(ms.closed)==2 and ms.current==cycle(8) and panel==ms.context(obs)
              and not panel['active'] and len(panel['previous'])==3 and not panel['previous_omitted'],
              'Incorrect cycle')
        save(self.folder/'first_input.json',inputs)
        save(self.folder/'verified.json',dict(parent=RUN,checkpoint=KEY,header=h,offset=OFFSET,
                                             version=s.version,request=digest(canonical(inputs))))
        print('Verified',h['run'],obs['tick'],panel['flags'],flush=True)


def run(probe):
    return resume(probe,parent(),Continuation,BUDGET,OFFSET,SOURCE,OUT,physical_limit=PHYSICAL)


if __name__=='__main__':
    if sys.argv[1:]==['probe']:
        with patch.object(CodexCLI,'preflight',lambda self:self), patch.object(CodexCLI,'generate',side_effect=AssertionError):
            run(True)
    elif sys.argv[1:]==['live']:
        raise SystemExit({'error':3,'interrupted':2}.get(run(False).outcome,0))
    else:
        raise SystemExit('Expected probe or live')
