"""Explicit opt-in pilot. Selection and gameplay require separate commands."""
import json
import sys
from dataclasses import asdict
from pathlib import Path

from continuous_pilot import BINARY, ROOT, PROMPTS, selection
from milestones import NOTE, VERSION, evaluate
from strategic_discovery import COMMON, archived, check, compact, digest, run_study, save
from strategy_memory import StrategyMemory

OUT = ROOT/'task047b'
HEADING = '## 周期声明\n'
MEMO = '## 战略备忘录\n'
PROMPT = PROMPTS['selection'].replace('## 战略备忘录。','## 周期声明、## 战略备忘录。') + (
    '\n在周期声明节为从空场起的首个四旗统计周期独立声明，直接写 milestone 数组原文，不加代码围栏。\n'+NOTE)


def config(folder):
    from formation_review import make_profile
    from strategy_memo import GUIDANCE
    inputs,text,_ = archived(folder)
    expected = '\n'.join([PROMPT,COMMON,compact(selection())]).encode()
    check(inputs==selection() and (folder/'input.txt').read_bytes()==expected, 'Unexpected selection inputs')
    body,sep,memo = text.replace("\r\n","\n").partition(MEMO)
    check(sep and memo.strip() and MEMO not in memo, 'Missing or ambiguous strategy memo')
    initial = body.partition(HEADING)[2].strip()
    base = make_profile()
    guide = base['guide'].replace('只在原有四个计划字段中','在四个计划字段中')+'\n'+GUIDANCE
    profile = dict(base,guide=guide,guide_sha256=digest(guide.encode()),
                   initial_strategy_memo=memo,memo_sha256=digest(memo.encode()))
    return dict(format=VERSION,initial=initial),profile


def export(path, output):
    """Reconstruct from complete transition lines, including an interrupted prefix."""
    from pilot_record import steps
    with path.open() as stream:
        start = json.loads(next(stream))
    cfg = start['config'].get('milestone')
    if not cfg:
        save(output,dict(enabled=False))
        return
    o = start['initial']
    s = (StrategyMemory.restore(start['agent_memory']['data'],o)
         if start.get('agent_memory') else StrategyMemory(cfg))
    ms = s.milestones
    ms.begin(o)
    timeline = []
    for call,d,t in steps(path):
        reply = json.loads(call['output'])
        s.confirm(o,d['action'],t,reply,t['plan_resolution'])
        n = t['observation']
        c = ms.closed[-1] if ms.closed and ms.closed[-1]['actual']['step']==n['revision'] else ms.current
        facts = ms.metrics.facts(n) if c is ms.current else c['actual']
        timeline.append(dict(step=n['revision'],local=t['index'],tick=n['tick'],flags=facts['flags'],
                             period=c['end'],strategy=s.version,development=(s.memory or {}).get('development_state'),
                             action=d['action'],journal=reply.get('journal'),plan=t['plan_resolution'],
                             payment=s.ledger.rows[-1][-2:],active={k:v['version'] for k,v in c['active'].items()},
                             progress=[evaluate(x,facts,ms.measurement) for x in c['targets']]))
        o = n
    partial = None
    if not ms.closed or ms.closed[-1]['actual']['step']!=o['revision']:
        partial = ms.result(o,'lost' if o['terminal']['outcome']=='lost' else 'interrupted')
    from milestones import LEGACY
    extra = {} if ms.measurement==LEGACY else dict(measurement=ms.measurement)
    save(output,dict(**extra,enabled=True,format=VERSION,run=start['run_id'],closed=ms.closed,
                     partial=partial,timeline=timeline))


def live(*, transfer=False):
    if transfer:
        from goal_transfer import prepare, verify_request
        out, opts, profile = prepare()
    else:
        out = OUT
        opts,profile = config(out/'selection')
    from formation_review import FormationReview
    from journal_continuation import (JournalAgent,Attempts,Environment,Runner,ENDLESS,Budgets,
                                      VERIFIED,inspect_binary)
    class Pilot(JournalAgent):
        offset = 0
        probe = False

        def verify_start(self,inputs,obs,legal):
            check(obs['revision']==0 and obs['phase']=='seed_selection' and not obs['plants']
                  and not obs['wave']['flags_completed'] and inputs['milestone']==VERSION,'Not fresh')
            if transfer:
                verify_request(inputs,obs,opts,profile)
                save(out/'first_input.json',inputs)
            with (out/'native.jsonl').open() as stream:
                h = json.loads(next(stream))
            check(h['event']=='begin' and not h['restored'] and h['episode']==obs['episode_id'],'Observer mismatch')

    proof = inspect_binary(BINARY,True)
    check(proof['compatible'] and proof['sha256']==VERIFIED,'Unexpected observer build')
    check(out.resolve()==ROOT.resolve()/('task047d' if transfer else 'task047b') and not any((out/k).exists() for k in
          ('game.jsonl','native.jsonl','checkpoints','summary.jsonl','responses','transport.jsonl')),
          'Expected unused directory')
    agent = Pilot(1200,stage_planning=True,mechanics=1600,mechanics_version='decision',
                  formation=FormationReview(profile),decision_journal=True,spatial_knowledge=True,
                  spatial_history=True,melon_range=True)
    agent.config.update(continuous_strategy='continuous-v1',continuous_runtime=True,journal_soft_v1=True,
                        milestone=opts,transport_v1=dict(offset=0,replay=0,limit=1200,backoff=[3,10]))
    agent.folder = out
    save(out/'preflight.json',proof)
    (out/'responses').mkdir(mode=0o700)
    path = out/'game.jsonl'
    with (out/'transport.jsonl').open('x') as audit,path.open('x') as stream:
        agent.transport = Attempts(1200,lambda x:print(json.dumps(x),file=audit,flush=True))
        env = Environment(BINARY,ROOT.parent/'assets',mode=ENDLESS,loadout='agent',catalog='full49')
        check(env.executable==BINARY.resolve() and env.resources not in out.resolve().parents,"Isolation")
        runner = Runner(env,agent,Budgets(1200,140000,5400,4),trajectory=stream,checkpoint_dir=out/'checkpoints')
        runner.observer_path = (out/'native.jsonl').resolve()
        result, = runner.run(1)
        save(out/'summary.jsonl',asdict(result))
    if path.stat().st_size:
        export(path,out/'milestones.json')
    print(result.outcome,result.reason,result.steps)
    return 2 if result.outcome=='interrupted' else 3 if result.outcome=='error' else 0


if __name__=='__main__':
    if sys.argv[1:]==['live']:
        raise SystemExit(live())
    elif sys.argv[1:]==['export']:
        export(OUT/'game.jsonl',OUT/'milestones.json')
    else:
        run_study(OUT,{'selection':PROMPT},lambda _: selection())
