"""Read-only public endpoint / native event cross-check. Never imported by the agent."""
import json
from pathlib import Path

from milestones import Measures, evaluate, MEASUREMENT
from pilot_record import steps
from resource_ledger import producers

ROOT = Path(__file__).resolve().parents[2]/'logs'


def diagnostic(o):
    # Sensitivity analysis only. Leave the actual working flag intact.
    actual = producers(o)
    positive = producers(dict(o, plants=[p for p in o['plants'] if p['hp'] > 0]))
    return [actual['equivalent'], positive['equivalent']]


def audit():
    base = ROOT/'task047g'
    evidence = json.loads((base/'evidence.json').read_bytes())
    ledger = evidence['resource_statistics']['ledger']
    result = dict(endpoints=0, reviews=0, zeros={}, divergent=[], panels=[], native=[], coins={}, cycles=[])
    for segment in 'deg':
        folder = ROOT/('task047'+segment)
        with (folder/'native.jsonl').open() as stream:
            for line in stream:
                event = json.loads(line)
                if (event.get('target') or {}).get('hp') == 0:
                    result['native'].append([segment,event])
        for m,d,t in steps(folder/'game.jsonl'):
            before,o = d['before'],t['observation']
            i = o['revision']
            assert i == result['endpoints']+1 and o['tick']==ledger[i-1]['tick']
            result['endpoints'] = i
            req = json.loads(m['input']['prompt'])
            assert sorted((p[7],p[4],p[10]) for p in req['state']['plants']) == sorted(
                (p['id'],p['hp'],p['working']) for p in before['plants'])
            if 'resources' in req:
                result['reviews'] += 1
                pair = diagnostic(before)
                assert req['resources']['equivalent'] == pair[0]
                if pair[0]!=pair[1]:
                    result['panels'].append([i,pair,req['milestones']])
            pair = diagnostic(o)
            assert pair[0] == ledger[i-1]['equivalent'] == Measures().facts(o)['equivalent']
            if pair[0]!=pair[1]:
                result['divergent'].append([i,*pair])
                for coin in o['collectible_sun']:
                    if coin['source']=='plant':
                        result['coins'].setdefault(coin['id'],[i,coin])
            for p in o['plants']:
                if p['hp']==0:
                    key = p['id'].split('-plant-')[-1]
                    z = result['zeros'].setdefault(key,dict(kind=p['type'],site=[p['row'],p['col']],steps=[]))
                    z['steps'].append([i,o['tick'],p['working']])
    assert result['endpoints']==len(ledger)==2678
    for start,x in evidence['asset_lifecycle'].items():
        for entity in x['ids']:
            k = entity.split('-plant-')[-1]
            if k in result['zeros']:
                result['zeros'][k].update(purchase=start,exit=x['exit'],observer=x['observer'])
    ms = json.loads((base/'milestones.json').read_bytes())
    for c in ms['closed']+[ms['partial']]:
        f = c['actual']
        diag = dict(f,equivalent=diagnostic(f)[1],
                    plants=[dict(p,working=p['working'] and p['hp']>0) for p in f['plants']])
        diag['working_producers'] = sum(producers(diag)[k] for k in ('normal','twin'))
        def values(facts):
            return [evaluate(t,facts,MEASUREMENT) for t in c['targets']]
        assert values(f)==c['results']
        result['cycles'].append(dict(step=f['step'],status=c['status'],actual=values(f),positive=values(diag)))
    return result


if __name__ == '__main__':
    out = ROOT/'task048a'
    out.mkdir(exist_ok=True)
    data = audit()
    (out/'working.json').write_text(json.dumps(data,ensure_ascii=False))
