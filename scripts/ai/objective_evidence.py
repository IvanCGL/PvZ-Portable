"""Offline endpoint facts. No agent decisions or counterfactual simulation."""
from collections import Counter, defaultdict
import json

from pilot_record import funds, payment, steps
from resource_ledger import category, producers, flow
from spatial_history import occupied, positions, prerequisites, TRANSIENT
from read_trajectory import check


def uid(key):
    return key.rsplit("-plant-", 1)[1]


def extend(windows, i, tick):
    if windows and windows[-1][1] == i-1:
        windows[-1][1], windows[-1][3] = i, tick
    else:
        windows.append([i, i, tick, tick])


def layer_map(obs):
    return {uid(k): p for k, p in occupied(obs).items()}


def collect(parts):
    assets, cells, cards, decisions, plans, ledger, rows = {}, {}, {}, [], [], [], []
    windows, waves, stats = defaultdict(list), [], []
    previous, seen, aliases = {}, set(), {}
    income, costs = Counter(), Counter()
    confirmed = set()
    for folder, limit in parts:
        reference = json.loads((folder/'ledger.json').read_bytes())
        stages = {s['last']: s for s in json.loads((folder/'stages.json').read_bytes())}
        losses = json.loads((folder/'departures.json').read_bytes())
        confirmed.update((uid(x['id']), x['detached']['step']) for x in losses)
        for m, d, t in steps(folder/'game.jsonl'):
            if t['index'] > limit:
                break
            i = len(rows)+1
            o, n, a = d['before'], t['observation'], d['action']
            start, stop, kind = o['tick'], n['tick'], a['type']
            old, new = layer_map(o), layer_map(n)
            check(i == n['revision'] == o['revision']+1 and (not rows or rows[-1][1] == start), 'chain')
            check({k:(p['type'], positions(p), p['hp'], p['occupied_layer']) for k,p in old.items()} ==
                  {k:(p['type'], positions(p), p['hp'], p['occupied_layer']) for k,p in previous.items()}, 'identity')
            previous = new
            if not cells:
                for r, line in enumerate(o['board']['terrain']):
                    for c, terrain in enumerate(line):
                        cells[r,c] = dict(at=[r,c], terrain=terrain, timeline=[[0,start,[]]],
                                          used=0, layers=Counter(), types=Counter(), paid=0, purchases=[])
            if kind == 'select_seeds':
                stage = len(cards)
            got, paid = payment(o,a,t)
            check(funds(n) == funds(o)+got-paid, 'cash')
            row = (start,stop,o['phase']=='playing',got,paid)
            rows.append(row)
            wave = o['wave']['spawned']
            if not waves or waves[-1][:2] != (stage,wave):
                waves.append((stage,wave,i,[]))
            waves[-1][3].append(row)
            if kind == 'select_seeds':
                cards[stage] = [dict(**s, legal=[], uses=[], cooldown=0, short=0, neither=0)
                                for s in a['seeds']]
                stage_rows, stage_cost, stage_income = [], Counter(), Counter()
            else:
                check(a in d['legal_actions'], 'illegal')
            stage_rows.append(row)
            if got:
                token = next(s for s in o['collectible_sun'] if s['id']==a['id'])
                income[token['source']] += got
                stage_income[token['source']] += got
            opts = defaultdict(list)
            for b in d['legal_actions']:
                key = b['type']
                if key == 'plant':
                    key += str(b['slot'])
                opts[key].append([b.get('target_id',b.get('id')),b.get('row'),b.get('col')])
            if kind == 'select_seeds':
                opts['select_seeds'] = [True]
            for key in opts:
                extend(windows[stage,key],i,start)
            if kind != 'select_seeds':
                for j,p in enumerate(o['seed_packets']):
                    card = cards[stage][j]
                    cool = p['cooldown_ticks'] > 0
                    short = p['cost_sun'] > o['sun']['balance']
                    card['cooldown'] += cool
                    card['short'] += short
                    if 'plant'+str(j) in opts:
                        extend(card['legal'],i,start)
                    elif not cool and not short:
                        card['neither'] += 1
            decisions.append(dict(step=i, local=t['index'], run=t['run_id'], tick=start, stage=stage,
                                  cash=o['sun'], tokens=o['collectible_sun'], packets=o['seed_packets'],
                                  features=o['board']['features'], options=opts, action=a,
                                  model_ns=None if m.get('replayed') else m.get('elapsed_ns')))
            for k,p in old.items():
                x = assets[aliases[k]]
                if p['id'] not in x['ids']:
                    x['ids'].append(p['id'])
                x['occupied'] += stop-start
                x['working'] += (stop-start)*int(p['working'])
                if k in new:
                    x['hp_drop'] += max(0,p['hp']-new[k]['hp'])
            used = defaultdict(list)
            for k,p in new.items():
                for cell in positions(p):
                    used[cell].append((k,p))
            event = next((e for e in t['events'] if e['type']=='planted'),None)
            parents = []
            if event:
                seed = event['imitates'] or event['seed']
                r,c = event['row'],event['col']
                k = uid(event['plant_id'])
                check(k not in aliases, 'id reuse')
                aliases[k] = i
                parents = [aliases[j] for j,p in old.items() if p['type']==prerequisites().get(seed)
                           and p['row']==r and c<=p['col']<c+(2 if seed=='cob_cannon' else 1) and j not in new]
                check(len(parents)==(2 if seed=='cob_cannon' else int(bool(prerequisites().get(seed)))), 'upgrade')
                same = (seed,r,c) in seen
                seen.add((seed,r,c))
                assets[i] = dict(event=event, stage=stage, flags=o['wave']['flags_completed'], ids=[event['plant_id']],
                                 seed=seed, parents=parents, chain=paid+sum(assets[j]['chain'] for j in parents),
                                 occupied=0, working=0, hp_drop=0, states=[], repeat=same, observer=[])
                costs[category(seed)] += paid
                stage_cost[category(seed)] += paid
                cells[r,c]['paid'] += paid
                cells[r,c]['purchases'].append(i)
                cards[stage][a['slot']]['uses'].append([i,start,paid])
            for k in new.keys()-old.keys():
                p = new[k]
                if k not in aliases:
                    choices = [j for j in list(old.keys()-new.keys()) + ([uid(event['plant_id'])] if event else [])
                               if assets[aliases[j]]['event']['imitates']==p['type']
                               and all(assets[aliases[j]]['event'][f]==p[f] for f in ('row','col'))]
                    check(p['imitated'] and len(choices)==1,'unmapped change')
                    aliases[k] = aliases[choices[0]]
                    assets[aliases[k]]['ids'].append(p['id'])
            live = {aliases[k] for k in new}
            for k,p in new.items():
                x = assets[aliases[k]]
                state = [p[f] for f in ('type','occupied_layer','hp','working','state','bungee_state')]
                if not x['states'] or state != x['states'][-1][2:]:
                    x['states'].append([i,stop,*state])
                x.update(last=[i,stop],cells=positions(p))
            for k in (old.keys()-new.keys()) | ({uid(event['plant_id'])} if event else set()):
                j = aliases[k]
                if j in live:
                    continue
                x = assets[j]
                if j in parents:
                    reason = 'upgrade'
                elif kind=='shovel' and uid(a['target_id'])==k:
                    reason = 'shovel'
                elif event and j!=i and (r,c) in positions(old[k]) and old[k]['type']==seed:
                    reason = 'replacement'
                elif (k,i) in confirmed:
                    reason = 'departure'
                elif x['seed'] in TRANSIENT:
                    reason = 'transient'
                else:
                    reason = 'unknown'
                x.update(exit=[i,start,stop,reason])
            for cell,z in cells.items():
                before = z['timeline'][-1][2]
                z['used'] += (stop-start)*bool(before)
                for j,layer,name in before:
                    z['layers'][layer] += stop-start
                    z['types'][name] += stop-start
                after = sorted([aliases[k],p['occupied_layer'],p['type']] for k,p in used[cell])
                if after != before:
                    z['timeline'].append([i,stop,after])
            ref = reference[t['index']-1]
            check(ref['tick']==stop and ref['balance']==n['sun']['balance'] and ref['pending']==n['sun']['pending']
                  and ref['categories']==costs and ref['by_source']==income and ref['stage_categories']==stage_cost
                  and all(ref[k]==v for k,v in producers(n).items()), 'ledger')
            counts = Counter(p['type'] for p in new.values())
            stock = sum(assets[j]['chain'] for j in live)
            ledger.append(dict(**ref, global_index=i, alive=counts, stock=stock, stage_source=dict(stage_income)))
            reply = json.loads(m['output'])
            resolution = t['plan_resolution']
            if resolution['committed'] or reply.get('strategy') or reply.get('journal') not in (None,'FOLLOW'):
                plans.append(dict(step=i, tick=start, effective=stop, version=ref['version'], prior=m['plan_before'],
                                  resolution=resolution, reply=reply, action=a))
            if t['index'] in stages:
                s = stages[t['index']]
                check(counts==s['plants'] and sum(stage_income.values())==s['received']
                      and sum(stage_cost.values())==sum(s['spent'].values()), 'stage')
                stats.append(dict(cars=sum(x['state']=='available' for x in n['mowers']),first=i-len(stage_rows)+1,last=i,flags=n['wave']['flags_completed'],
                                  flow=flow(stage_rows,stage_rows[0][0],stop), costs=dict(stage_cost),
                                  sources=dict(stage_income),stock=stock,plants=counts))
        check(t['index']>=limit,'missing transitions')
    for x in assets.values():
        if 'exit' not in x:
            x['exit'] = [None,None,None,'present']
    for z in cells.values():
        z['empty'] = rows[-1][1]-rows[0][0]-z['used']
    wave_data = [[s,w,dict(flow(v,v[0][0],v[-1][1]),first=first,last=first+len(v)-1)] for s,w,first,v in waves]
    return dict(asset_lifecycle=assets, spatial_utilization=list(cells.values()), decisions=decisions,
                opportunity_windows=dict(cards=cards, actions=[[s,k,v] for (s,k),v in windows.items()]),
                resource_statistics=dict(ledger=ledger, stages=stats, waves=wave_data,
                                         total=flow(rows,rows[0][0],rows[-1][1])),
                plan_evidence=plans, terminal=dict(flags=n['wave']['flags_completed'],outcome=n['terminal'],
                cars=sum(x['state']=='available' for x in n['mowers']),tick=stop))


def observer(parts, data):
    from observe_mechanics import integrity
    ids = {uid(k):x for x in data['asset_lifecycle'].values() for k in x['ids']}
    offset = 0
    counts = Counter()
    for folder, limit in parts:
        path = folder/'native.jsonl'
        errors = []
        header, = integrity(path, errors)
        check(not errors and header['run']==data['decisions'][offset]['run'], 'observer chain')
        offset += limit
        end = data['resource_statistics']['ledger'][offset-1]['tick']
        with path.open() as stream:
            for line in stream:
                e = json.loads(line)
                field = {'created':'source', 'trigger':'umbrella', 'hurt':'target'}.get(e['event'])
                if not field or e['tick'] > end:
                    continue
                p = e.get(field) or {}
                x = ids.get(str(p.get('plant')))
                if x is None:
                    counts['unmapped'] += 1
                    continue
                check(x['event']['tick']<=e['tick'] and all(x['event'][k]==p[k] for k in ('row','col')),
                      'observer source')
                x['observer'].append([header['run'],e['seq'],e['tick'],e['rule'],e['event'],e.get('shot')])
                counts[e['rule']+'/'+e['event']] += 1
    return counts


def verify(data):
    stats = data['resource_statistics']
    assets = data['asset_lifecycle']
    decisions = data['decisions']
    cards = data['opportunity_windows']['cards']
    paid = sum(x['event']['cost_sun'] for x in assets.values())
    check(paid==stats['total']['spent']==sum(z['paid'] for z in data['spatial_utilization']), 'cash allocation')
    check(len(assets)==sum(d['action']['type']=='plant' for d in decisions), 'purchase count')
    check({p for x in assets.values() for p in x['parents']}==
          {i for i,x in assets.items() if x['exit'][-1]=='upgrade'}, 'chain allocation')
    check(sum(x['chain'] for x in assets.values() if x['exit'][-1]!='upgrade')==paid, 'chain cash')
    for key in ('spent','income','active','net','ticks'):
        check(sum(s['flow'][key] for s in stats['stages'])==stats['total'][key]==
              sum(f[key] for _,_,f in stats['waves']), 'scales '+key)
    for stage, group in cards.items():
        for j, c in enumerate(group):
            endpoints = [i for first,last,_,_ in c['legal'] for i in range(first,last+1)]
            actual = [d['step'] for d in decisions if d['stage']==stage and 'plant'+str(j) in d['options']]
            check(endpoints==actual and all(i in endpoints for i,_,_ in c['uses']), 'legal windows')
    check(sorted(i for group in cards.values() for c in group for i,_,_ in c['uses'])==sorted(assets),'uses')
    for s in stats['stages']:
        end = s['last']
        live = [x for i,x in assets.items() if i<=end and (x['exit'][0] or end+1)>end]
        check(sum(x['chain'] for x in live)==s['stock'] and len(live)==sum(s['plants'].values()), 'stock')
    return dict(steps=len(decisions), selections=len(cards), assets=len(assets), total=stats['total'],
                exits=Counter(x['exit'][-1] for x in assets.values()), **data['terminal'])


LEGEND = """同局补表。全局步从1起，坐标从0起，时长ticks，100 ticks/秒。金额为阳光。表中同名指标均由历史端点或事件统计，非理论值。
stages按选卡顺序[首末步,playing起点区间tick总长,拾取天降,拾取植物,支付按生产/常驻攻击/防御/底座/消耗类,同种同原点非首次购买支出,末占格资产链投入,末工作等效产能,末可用车数]。费用按类型非动机。重复购买是支出子集。链投入含已转入的升级前置，不是重建价或余额。生产等效为工作普通数加两倍工作双子数。单株产出、未见资源及过期量未知。
life每次种植一项[原actions对应全局步,首次确认退出占格步或0仍在,原因,工作ticks,同实体端点降血和,有记录的created/trigger/hurt次数串]。原因d公开非主动离场不指认攻击者，s铲，u升级消耗，t一次性类型离场不保证生效，?不明，p仍在。模仿变身合并。Observer仅部分规则记录，末字段用c投射物创建、t触发、h受击后接次数，空串表示无对应记录，不能推断无贡献。工作与占用时长按每个区间起点状态求和，短时变化可漏。
cells按行优先54格[任层占用ticks,主层ticks,底座ticks,保护ticks,附加层ticks,占格组合变化次数,原点实付,非主动离场涉及次数]，多格费用仅原点，空格不代表能种。
slots每阶段按实际选卡顺序[使用次数,支付,首次使用步,最后使用步,有合法种植位置端点数,连续合法端点段数,最长段首末步,冷却端点数,余额不足端点数]。无步用0，两个限制可重叠。取实际行动前合法表，不代表端点间每帧合法，未带卡不在表内。
versions按战略确认顺序[确认步,该步至下版前拾取,支出,该段末存活链投入,末余额,末在途]。按时间关联，不推断行动意图或目标达成。"""


def projection(data):
    stats = data['resource_statistics']
    ledger = stats['ledger']
    assets = data['asset_lifecycle']
    life, cells, slots, stages, versions = [], [], [], [], []
    for i,x in assets.items():
        count = Counter(e[4][0] for e in x['observer'])
        code = '?' if x['exit'][-1]=='unknown' else x['exit'][-1][0]
        life.append([i,x['exit'][0] or 0,code,x['working'],x['hp_drop'],
                     ''.join(k+str(v) for k,v in sorted(count.items()))])
    for z in data['spatial_utilization']:
        cells.append([z['used'],*[z['layers'].get(k,0) for k in ('main','base','armor','overlay')],len(z['timeline'])-1,z['paid'],
                      sum(x['exit'][-1]=='departure' and any(tuple(z['at'])==tuple(c) for c in x.get('cells',())) for x in assets.values())])
    for group,s in zip(data['opportunity_windows']['cards'].values(),stats['stages']):
        a,b = s['first'],s['last']
        stages.append([a,b,s['flow']['active'],s['sources'].get('sky',0),s['sources'].get('plant',0),
                       [s['costs'].get(k,0) for k in ('economy','offense','defense','infrastructure','consumables')],
                       sum(x['event']['cost_sun'] for i,x in assets.items() if a<=i<=b and x['repeat']),
                       s['stock'],ledger[b-1]['equivalent'],s['cars']])
        slots.append([])
        for c in group:
            u,w = c['uses'],c['legal']
            longest = max(w,key=lambda v:v[1]-v[0],default=[0,0])
            slots[-1].append([len(u),sum(r[2] for r in u),u[0][0] if u else 0,u[-1][0] if u else 0,
                              sum(y-x+1 for x,y,_,_ in w),len(w),*longest[:2],c['cooldown'],c['short']])
    points = [p['step'] for p in data['plan_evidence'] if p['reply'].get('strategy')]
    for a,b in zip(points,points[1:]+[len(ledger)+1]):
        end = ledger[b-2]
        versions.append([a,*[end['total'][k]-(ledger[a-2]['total'][k] if a>1 else 0) for k in ('income','spent')],
                         end['stock'],end['balance'],end['pending']])
    return dict(stages=stages,life=life,cells=cells,slots=slots,versions=versions)
