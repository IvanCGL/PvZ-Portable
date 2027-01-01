"""One opt-in fresh run. No selection model, checkpoint import or post-game model."""
from dataclasses import asdict
import json
import sys

import experience_transfer as transfer
from formation_review import FormationReview
from journal_continuation import (JournalAgent, Attempts, Environment, Runner, ENDLESS, Budgets,
                                  VERIFIED, inspect_binary, fingerprint)
from milestone_pilot import BINARY, ROOT, check, save

OUT = ROOT/'task048b'
PHYSICAL = 3300
BUDGET = Budgets(3000,400000,18000,8)


def configuration():
    opts,profile = transfer.transfer_config()
    frozen = (transfer.OUT/'source/config.json').read_bytes()
    check(transfer.digest(frozen)=='c7be71b72170998e40410a0bff51c33f9c320f9d8d42eabdf8c3f120048d577d'
          and json.loads(frozen)==dict(milestone=opts,formation_review=profile),'Transfer source mismatch')
    return opts,profile


class Pilot(JournalAgent):
    offset = 0
    probe = False

    def verify_start(self,inputs,obs,legal):
        transfer.verify_selection(self.config,inputs,obs)
        check(obs['revision']==0 and obs['phase']=='seed_selection' and not obs['plants']
              and not obs['wave']['flags_completed'] and obs['sun']==dict(balance=50,pending=0)
              and self.history.steps==0 and not self.strategy.version and self.strategy.ledger is None
              and not self.strategy.milestones.current['forecasts'],'Expected empty fresh state')
        with (self.folder/'native.jsonl').open() as stream:
            h = json.loads(next(stream))
        check(h['event']=='begin' and not h['restored'] and h['episode']==obs['episode_id'],'Observer mismatch')
        save(self.folder/'first_input.json',inputs)
        save(self.folder/'verified.json',dict(header=h,config=fingerprint(self.config),
             request=fingerprint(inputs),state=fingerprint(obs),source=transfer.SHA))


def make():
    opts,profile = configuration()
    agent = Pilot(PHYSICAL,stage_planning=True,mechanics=1600,mechanics_version='decision',
                  formation=FormationReview(profile),decision_journal=True,spatial_knowledge=True,
                  spatial_history=True,melon_range=True)
    agent.config.update(continuous_strategy='continuous-v1',continuous_runtime=True,journal_soft_v1=True,
                        milestone=opts,transport_v1=dict(offset=0,replay=0,limit=PHYSICAL,backoff=[3,10]))
    check(agent.config['model']=='gpt-6.2-sol' and agent.config['reasoning_effort']=='low','Model mismatch')
    return agent


def live():
    check(not OUT.exists(),'Archive already exists')
    proof = inspect_binary(BINARY,True)
    check(proof['compatible'] and proof['sha256']==VERIFIED,'Unexpected observer build')
    agent = make()
    env = Environment(BINARY,ROOT.parent/'assets',mode=ENDLESS,loadout='agent',catalog='full49')
    check(env.executable==BINARY.resolve() and env.resources not in OUT.resolve().parents,'Isolation')
    OUT.mkdir(mode=0o700)
    transfer.archive(OUT/'source')
    agent.folder = OUT
    save(OUT/'preflight.json',proof)
    (OUT/'responses').mkdir(mode=0o700)
    with (OUT/'transport.jsonl').open('x') as audit,(OUT/'game.jsonl').open('x') as stream:
        agent.transport = Attempts(PHYSICAL,lambda x:print(json.dumps(x),file=audit,flush=True))
        runner = Runner(env,agent,BUDGET,trajectory=stream,checkpoint_dir=OUT/'checkpoints')
        runner.observer_path = (OUT/'native.jsonl').resolve()
        result, = runner.run(1)
        save(OUT/'summary.jsonl',asdict(result))
    print(result.outcome,result.reason,result.steps)
    return 2 if result.outcome=='interrupted' else 3 if result.outcome=='error' else 0


if __name__=='__main__' and sys.argv[1:]==['live']:
    raise SystemExit(live())
