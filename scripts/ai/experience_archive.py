"""Post-run only. No model calls or game subprocesses."""
import argparse
from collections import Counter
import json

from agent_memory import check_memory, companion
from continuous_archive import archive, timeline, verify
from experience_pilot import OUT, ROOT, check
from milestone_pilot import export
from pilot_record import stage_stats, steps
from pvz_ai.checkpoints import read_bundle
from review_loadouts import render, task043
from strategy_memory import StrategyMemory


def stages(folder,limit):
    path=folder/'game.jsonl'
    groups=stage_stats(path,limit)
    with path.open() as f:
        start=json.loads(next(f))
    state=(StrategyMemory.restore(start['agent_memory']['data'],start['initial'])
           if start.get('agent_memory') else StrategyMemory(start['config']['milestone']))
    boundaries={g['last']:g for g in groups}
    starts={g['first']:g for g in groups}
    for m,d,t in steps(path):
        if t['index']>groups[-1]['last']:
            break
        o,n=d['before'],t['observation']
        reply=json.loads(m['output'])
        if t['index'] in starts:
            stage=starts[t['index']]
            stage.update(selection=d['action'],preview=o['seed_selection']['enemy_preview'],
                         initial_plan=reply.get('stage_plan'),first_global=o['revision']+1)
        state.confirm(o,d['action'],t,reply,t['plan_resolution'])
        if t['index'] in boundaries:
            snap=state.ledger.snapshot()
            facts=state.milestones.metrics.facts(n)
            check(snap['stage']['income']==stage['received'] and
                  snap['stage']['spent']==sum(stage['spent'].values()),'Inconsistent ledger')
            stage.update(last_global=n['revision'],snapshot=snap,stock=facts['stock'],
                         board=n['plants'],memory=state.memory)
    return groups


def post(task='048b'):
    out=ROOT/('task'+task)

    def store(name,data):
        (out/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))

    path=out/'game.jsonl'
    summary=json.loads((out/'summary.jsonl').read_bytes())
    with path.open() as f:
        start=json.loads(next(f))
        receipts=[r['checkpoint'] for r in map(json.loads,f) if r['kind']=='checkpoint_saved']
    data=archive(path)
    for k,v in data.items():
        store(k+'.json',v)
    export(path,out/'milestones.json')
    (out/'timeline.html').write_text(timeline(data).replace('046 ·',task.upper()+' ·'))
    attempts=[json.loads(line) for line in (out/'transport.jsonl').read_text().splitlines()]
    use=Counter()
    for entry in attempts:
        use.update(entry.get('usage') or {})
    store('usage.json',dict(physical=len(attempts),tokens=use,
                            unknown=sum(not e.get('usage') for e in attempts)))
    if summary['steps']:
        store('stages.json',stages(out,4))
        baseline = (stages(ROOT/'task047d',2)+stages(ROOT/'task047e',2)
                    if task=='048b' else stages(OUT,4))
        store('baseline.json',baseline)
        (out/'review.html').write_text(render(task043(ROOT,task)))
    verified=[]
    for r in receipts:
        folder=out/'checkpoints'/r['id']
        receipt,o,_=read_bundle(folder,r['manifest']['compat'])
        check(receipt==r,'Unexpected receipt')
        side=json.loads(companion(folder).read_bytes())
        check_memory(side,r,o)
        s=StrategyMemory.restore(side['data'],o)
        check(s.milestones.initial==start['config']['milestone']['initial'],'Initial declaration drift')
        verified.append([o['revision'],r['id'],s.version,len(s.milestones.closed)])
    verify(path)
    store('checked.json',verified)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--task',choices=('048b','049b'),default='048b')
    post(parser.parse_args().task)
