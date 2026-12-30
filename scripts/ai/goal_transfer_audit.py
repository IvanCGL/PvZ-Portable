"""Read-only comparisons after the transfer run. Outputs stay in its archive."""
import json

from goal_transfer import BASE, OUT, transfer_config, verify_request, check, save
from milestones import MEASUREMENT, Measures, evaluate
from pilot_record import steps
from resource_ledger import ResourceLedger
from strategy_memory import StrategyMemory


def transitions(series):
    """Rising/falling edges at confirmed endpoints, including the chooser."""
    changes = []
    for row in series:
        flags = [x['met'] for t in row['initial'] for x in t['tests']]
        flags.append(all(flags) if None not in flags else None)
        if not changes:
            changes = [[] for _ in flags]
        for events,flag in zip(changes,flags):
            if not events or flag!=events[-1]['met']:
                events.append(dict(step=row['step'],tick=row['tick'],met=flag))
    return changes


def series(folder, goals):
    path = folder/'game.jsonl'
    with path.open() as stream:
        start = json.loads(next(stream))
    o = start['initial']
    ledger = ResourceLedger(o)
    measures = Measures()
    rows, purchases, reviews = [], [], []
    state = StrategyMemory(start['config']['milestone'])

    def record(obs):
        f = measures.facts(obs)
        rows.append(dict(step=f['step'],tick=f['tick'],flags=f['flags'],balance=f['balance'],
                         pending=f['pending'],active=f['game']['active'],equivalent=f['equivalent'],
                         initial=[evaluate(g,f,MEASUREMENT) for g in goals]))

    record(o)
    for m,d,t in steps(path):
        reply = json.loads(m['output'])
        a,n = d['action'],t['observation']
        i = n['revision']
        check(i==len(rows),'Missing confirmation')
        trigger = state.reason(o)
        if trigger:
            panel = json.loads(m['input']['prompt'])['milestones']
            check(panel==state.milestones.context(o) and not panel['omitted'],'Panel mismatch')
            reviews.append(dict(step=i,tick=o['tick'],wave=o['wave']['spawned'],
                                flags=o['wave']['flags_completed'],trigger=trigger,before=panel['active'],
                                strategy=reply['strategy'],raw=reply.get('milestone'),plan=t['plan_resolution']))
        state.confirm(o,a,t,reply,t['plan_resolution'])
        if trigger:
            reviews[-1]['after'] = state.milestones.context(n)['active']
        ledger.confirm(a,t)
        measures.advance(o,a,t,ledger.rows[-1])
        record(n)
        if a['type']=='plant':
            packet = o['seed_packets'][a['slot']]
            purchases.append(dict(step=i,tick=o['tick'],cost=ledger.rows[-1][-1],
                                  seed=packet['imitates'] or packet['seed'],at=[a['row'],a['col']],
                                  before=o['sun']['balance'],after=n['sun']['balance']))
        o = n
    for p in purchases:
        i = p['step']
        hit = next((z for z in rows[i:] if z['balance']>=p['before']),None)
        p.update(recovery_step=hit['step'] if hit else None,
                 active_seconds=(hit['active']-rows[i-1]['active'])/100 if hit else None)
    return dict(edges=transitions(rows),rows=rows,reviews=reviews,purchases=purchases)


def audit():
    opts,profile,_ = transfer_config()
    path = OUT/'game.jsonl'
    m,d,_ = next(steps(path))
    check(m['input']==json.loads((OUT/'first_input.json').read_bytes()),'Different first payload')
    verify_request(m['input'],d['before'],opts,profile)
    initial = json.loads(opts['initial'])
    runs = {}
    for folder in (BASE,OUT):
        summary = json.loads((folder/'milestones.json').read_bytes())
        c, = summary['closed']
        check(not summary['partial'] and c['actual']['phase']=='seed_selection','Not a full cycle')
        if folder==OUT:
            check(summary['measurement']==MEASUREMENT and c['events'][0]['raw']==opts['initial'],
                  'Different inherited goals')
        runs[folder.name] = c
    sets = dict(original=runs[BASE.name]['targets'],inherited=initial,
                final=list(runs[OUT.name]['active'].values()))
    results = {name:{key:[evaluate(t,c['actual'],MEASUREMENT) for t in goals]
                     for key,goals in sets.items()} for name,c in runs.items()}
    return dict(sets=sets,comparison=results,**{p.name:series(p,initial) for p in (BASE,OUT)})


if __name__=='__main__':
    save(OUT/'transfer_audit.json',audit())
