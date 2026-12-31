"""Offline probe and uncapped continuation of the twelve-flag handoff."""
import json
import sys
from unittest.mock import patch

import continue_milestones as previous
from journal_continuation import (Budgets, CodexCLI, JournalAgent, ROOT, canonical,
                                  check, companion, digest, save)
from milestones import MEASUREMENT, cycle, guidance

OUT = ROOT/'task047g'
KEY = 'a3c9f0433caff7620ae84cef8d76536489f9636ea0a8de7f1f504bede62ab62a'
RUN = '5bc0a436bffa412ca33401955d8012d0'
SOURCE = previous.OUT/'checkpoints'/KEY
OFFSET = 1655
BUDGET = Budgets(10000,1500000,54000,None)


def parent():
    previous.parent()
    path = previous.OUT/'game.jsonl'
    check(digest(path.read_bytes())=='7876327267b7db21f35ba1b24c5dda589a7ada8ca5334c905d571b2bb0f254d1',
          'Parent trajectory changed')
    with path.open() as stream:
        start = json.loads(next(stream))
    check(start['resumed_from']['id']==previous.KEY and
          start['run_id']==RUN==json.loads((SOURCE/'manifest.json').read_bytes())['run_id'],
          'Unexpected chain')
    return start['config']


class Survival(JournalAgent):
    offset = OFFSET

    def verify_start(self,inputs,obs,legal):
        p = json.loads(inputs['prompt'])
        s = self.strategy
        ms = s.milestones
        panel = p['milestones']
        side = json.loads(companion(SOURCE).read_bytes())['data']
        with (self.folder/'native.jsonl').open() as stream:
            h = json.loads(next(stream))
        check(h['event']=='begin' and h['restored'] and h['tick']==obs['tick']
              and h['episode']==obs['episode_id']=='cp'+h['run'],'Observer mismatch')
        plants = [x for x in obs['plants'] if x['working']]
        winter = [x for x in plants if x['type']=='winter_melon']
        check(obs['phase']=='seed_selection' and obs['wave']['flags_completed']==12
              and obs['tick']==191079 and obs['revision']==OFFSET and legal==[]
              and obs['seed_selection']['count']==10 and len(obs['seed_selection']['candidates'])==49
              and obs['sun']==dict(balance=50,pending=0)
              and sum(m['state']=='available' for m in obs['mowers'])==6
              and sum(x['type']=='cob_cannon' for x in plants)==2
              and len(winter)==7 and len({x['row'] for x in winter})==6
              and sum({'sunflower':1,'twin_sunflower':2}.get(x['type'],0) for x in plants)==8,
              'Wrong handoff')
        check(p['initial_strategy_memo']==(previous.PARENT/'memo.txt').read_text()
              and p['strategy_memory']==s.memory and s.version==18
              and p['prior_plan']['intent']==side['audit']['versions'][-1]['plan']
              and p['previous_stage']['stage']==5 and p['spatial_history']['step']==OFFSET
              and p['seen_preview']['enemy_preview']==obs['seed_selection']['enemy_preview']
              and p['resources']==s.context(obs)['resources'] and 'action_experience' not in p
              and self.history.steps==len(s.ledger.rows)==ms.cursor==OFFSET
              and self.calls==1 and self.transport.used==0,'Incomplete strategy restore')
        check(ms.measurement==MEASUREMENT and guidance(MEASUREMENT) in inputs['instructions']
              and ms.closed==json.loads((previous.OUT/'milestones.json').read_bytes())['closed']
              and len(ms.closed)==3 and ms.current==cycle(12) and panel==ms.context(obs)
              and not panel['active'] and len(panel['previous'])==2 and not panel['previous_omitted'],
              'Incorrect cycle')
        save(self.folder/'first_input.json',inputs)
        save(self.folder/'verified.json',dict(parent=RUN,checkpoint=KEY,header=h,offset=OFFSET,
                                             version=s.version,request=digest(canonical(inputs))))
        print('Verified',h['run'],obs['tick'],panel['flags'],flush=True)


def run(probe):
    return previous.resume(probe,parent(),Survival,BUDGET,OFFSET,SOURCE,OUT)


if __name__=='__main__':
    if sys.argv[1:]==['probe']:
        with patch.object(CodexCLI,'preflight',lambda self:self), patch.object(CodexCLI,'generate',side_effect=AssertionError):
            run(True)
    elif sys.argv[1:]==['live']:
        raise SystemExit({'error':3,'interrupted':2}.get(run(False).outcome,0))
    else:
        raise SystemExit('Expected probe or live')
