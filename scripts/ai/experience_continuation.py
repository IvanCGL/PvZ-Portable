"""Required-memory continuation of sealed experience pilots. No fresh mode."""
import json
import sys
from pathlib import Path
from dataclasses import dataclass
import experience_source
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


@dataclass(frozen=True)
class Handoff:
    folder: Path
    output: Path
    key: str
    run_id: str
    offset: int
    trajectory: str
    source_id: str
    tick: int
    balance: int
    cells: int
    equivalent: int
    version: int

    @property
    def source(self):
        return self.folder/'checkpoints'/self.key


LEGACY = Handoff(PARENT,OUT,KEY,RUN,OFFSET,
                 '26b3dc9891059f47805199335a485a49c9c5e5602e81a97094e6155ce0a8e44e',
                 '',119007,2500,50,15,11)
THIRD = Handoff(ROOT/'task049b',ROOT/'task049c',
                '43d091169738fa846b660cf6a29e66692db7aa79211dc50f755ad9313b768f44',
                '59192be0c1904e67b593a823e0a85c07',1155,
                '1537f61b3b53cc05d6238c42b058740073ef36bc1cf79df87a31be1a8b10fb40',
                '048c-r',136607,2075,38,14,15)


def parent(handoff=LEGACY):
    path = handoff.folder/'game.jsonl'
    check(digest(path.read_bytes())==handoff.trajectory,'Parent trajectory changed')
    with path.open() as stream:
        start = json.loads(next(stream))
    cfg = start['config']
    expected = (experience_source.transfer_config(handoff.source_id)
                if handoff.source_id else configuration())
    sha = expected[1]['review_sha256'] if handoff.source_id else SHA
    check((cfg['milestone'],cfg['formation_review'])==expected
          and json.loads((handoff.folder/'verified.json').read_bytes())['source']==sha,'Transfer mismatch')
    manifest = json.loads((handoff.source/'manifest.json').read_bytes())
    receipt,o,_ = read_bundle(handoff.source,manifest['compat'])
    check_memory(json.loads(companion(handoff.source).read_bytes()),receipt,o)
    check(start['run_id']==handoff.run_id==manifest['run_id'] and o['revision']==handoff.offset,'Wrong checkpoint')
    return cfg


class Continuation(JournalAgent):
    handoff = LEGACY
    offset = LEGACY.offset

    def verify_start(self,inputs,obs,legal):
        handoff = self.handoff
        verify_selection(self.config,inputs,obs)
        p = json.loads(inputs['prompt'])
        s = self.strategy
        ms = s.milestones
        panel = p['milestones']
        side = json.loads(companion(handoff.source).read_bytes())['data']
        with (self.folder/'native.jsonl').open() as stream:
            h = json.loads(next(stream))
        check(h['event']=='begin' and h['restored'] and h['tick']==obs['tick']
              and h['episode']==obs['episode_id']=='cp'+h['run'],'Observer mismatch')
        check(obs['phase']=='seed_selection' and obs['wave']['flags_completed']==8
              and obs['tick']==handoff.tick and obs['revision']==handoff.offset and not legal
              and obs['seed_selection']['count']==10 and len(obs['seed_selection']['candidates'])==49
              and obs['sun']==dict(balance=handoff.balance,pending=0)
              and sum(m['state']=='available' for m in obs['mowers'])==6
              and len({c for x in obs['plants'] if x['occupied_layer'] for c in positions(x)})==handoff.cells
              and p['resources']['equivalent']==handoff.equivalent,'Wrong handoff')
        check(p['strategy_memory']==s.memory==side['strategy']['memory'] and s.version==handoff.version
              and p['prior_plan']['intent']==side['audit']['versions'][-1]['plan']
              and p['previous_stage']['stage']==3 and p['spatial_history']['step']==handoff.offset
              and p['seen_preview']['enemy_preview']==obs['seed_selection']['enemy_preview']
              and p['resources']==s.context(obs)['resources']
              and self.history.steps==len(s.ledger.rows)==ms.cursor==handoff.offset
              and self.calls==1 and self.transport.used==0,'Incomplete strategy restore')
        check(ms.measurement==MEASUREMENT and guidance(MEASUREMENT) in inputs['instructions']
              and ms.closed==json.loads((handoff.folder/'milestones.json').read_bytes())['closed']
              and len(ms.closed)==2 and ms.current==cycle(8) and panel==ms.context(obs)
              and not panel['active'] and len(panel['previous'])==len(ms.closed[-1]['targets']) and not panel['previous_omitted'],
              'Incorrect cycle')
        save(self.folder/'first_input.json',inputs)
        save(self.folder/'verified.json',dict(parent=handoff.run_id,checkpoint=handoff.key,header=h,offset=handoff.offset,
                                             version=s.version,request=digest(canonical(inputs))))
        print('Verified',h['run'],obs['tick'],panel['flags'],flush=True)


def run(probe,handoff=LEGACY):
    class Branch(Continuation):
        offset = handoff.offset
    Branch.handoff = handoff
    return resume(probe,parent(handoff),Branch,BUDGET,handoff.offset,handoff.source,
                  handoff.output,physical_limit=PHYSICAL)


if __name__=='__main__':
    args = sys.argv[1:]
    selected = LEGACY
    if args[:1]==['049c']:
        selected = THIRD
        args = args[1:]
    if args==['probe']:
        with patch.object(CodexCLI,'preflight',lambda self:self), patch.object(CodexCLI,'generate',side_effect=AssertionError):
            run(True,selected)
    elif args==['live']:
        raise SystemExit({'error':3,'interrupted':2}.get(run(False,selected).outcome,0))
    else:
        raise SystemExit('Expected probe or live')
