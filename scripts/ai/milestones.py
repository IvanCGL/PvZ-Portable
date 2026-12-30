"""milestone-v1. Model declarations and deterministic public measurements only."""
from copy import deepcopy
from pvz_ai.llm_backend import strict_json
from pvz_ai.transport import ProtocolError
import math

from knowledge.integration import compact
from objective_evidence import layer_map, uid
from resource_ledger import category, producers
from spatial_history import positions, prerequisites

VERSION = 'milestone-v1'
LEGACY = 'measurement-v1'
MEASUREMENT = 'measurement-v1.1'
UNITS = {
    'balance':'sun', 'pending':'sun', 'income':'sun', 'spent':'sun', 'net':'sun',
    'income_rate':'sun/s', 'spent_rate':'sun/s', 'stock':'sun', 'producers':'entities',
    'working_producers':'entities', 'equivalent':'units', 'count':'entities', 'working':'entities',
    'occupied':'cells', 'empty':'cells', 'rows':'rows', 'cols':'columns', 'present':'bool',
    'mowers':'lanes'
}
NOTE = """每四面已完成旗是统计周期，不限定发展时期。自主决定经济与资源、阵型与长期建设的期末目标，可另设主题或说明暂不设定的理由。目标不约束行动，改变执行方法无需改目标。独立预测期末实际值，允许未知。简短声明，不写推理过程。
milestone 为 JSON 文本，内容是操作对象数组，无变化用空数组。每项 op=ADD/KEEP/REVISE/REPLACE/ABANDON/SKIP，topic 主题，reason 理由，news 新信息，relation 与战略关系。SKIP 表示暂不设。新增用自定唯一 id，其他变更引用有效 id 和 version，REPLACE 另给 new_id。新增或改写给 description、tradeoff、rethink、conditions。conditions 是共同满足的 [指标,筛选对象,比较符,值] 列表，比较 eq/ge/le/range，范围用双端数组，状态用布尔。预测可随 KEEP 或新声明给 forecast 对象，含 values（按条件顺序，点值、范围或 null）、basis、uncertainty、change。预测不修改目标。
指标与单位 """ + compact(UNITS) + """
默认当前状态。income 实收、spent 实付、net 净额、rate 每有效战斗秒，默认本周期，可筛 scope=game 改为全局。income 可筛 source=sky/plant，spent 可筛 category=economy/offense/defense/infrastructure/consumables。stock 为在位资产含升级前置的历史投入。producers 为生产实体，working_producers 仅工作中，equivalent 为当前工作折算。count 在位实体，working 工作中，occupied/empty 占格与空格，rows/cols 占及行列数，present 存在。count 到 present 可按 type、layer、asset（公开实体ID）、rows、cols 零基列表筛选区域，任一格相交计实体一次。mowers 可用防线。无需筛选用空对象。"""


FILTER_NOTE = ("type 可用目录短名或 plant. 加短名，也可用非空列表取并集，重复只计一次，"
               "任一未知名使条件未知。空间筛选 working 可为 true 或 false，不填不限制。"
               "rows、cols 衡量物理占位，working 指公开工作标志。")


def guidance(measurement):
    if measurement not in (LEGACY, MEASUREMENT):
        raise ValueError('Unknown measurement protocol')
    return NOTE if measurement == LEGACY else NOTE+'\n'+FILTER_NOTE


def type_union(value, catalog):
    names = value if isinstance(value, list) else [value]
    if not names:
        return None
    result = set()
    for name in names:
        if not isinstance(name, str):
            return None
        short = name[6:] if name.startswith('plant.') else name
        if short not in catalog:
            return None
        result.add(short)
    return result


def point(o):
    return dict(step=o['revision'], tick=o['tick'], flags=o['wave']['flags_completed'],
                phase=o['phase'], balance=o['sun']['balance'], pending=o['sun']['pending'])


def number(x):
    return type(x) in (int,float) and abs(x)<1e100 and math.isfinite(x)


def compare(actual, op, value):
    if type(actual) is bool and op=='eq' and type(value) is bool:
        return dict(met=actual==value, delta=None)
    if number(actual):
        if op=='range' and isinstance(value,list) and len(value)==2 and all(map(number,value)) and value[0]<=value[1]:
            diff = actual-min(max(actual,value[0]),value[1])
            return dict(met=diff==0, delta=diff)
        if number(value) and op in ('eq','ge','le'):
            return dict(met={'eq':actual==value,'ge':actual>=value,'le':actual<=value}[op],delta=actual-value)
    return dict(met=None,delta=None)


def read_metric(name, f, facts, measurement=MEASUREMENT, issues=None):
    if not isinstance(name,str) or name not in UNITS or not isinstance(f,dict):
        return None
    if name in ('income','spent','net','income_rate','spent_rate'):
        allowed = {'scope'}
        if name=='income':
            allowed.add('source')
        if name=='spent':
            allowed.add('category')
        scope = f.get('scope','cycle')
        if set(f)-allowed or scope not in ('cycle','game'):
            return None
        r = facts[scope]
        if 'source' in f:
            return r['sources'].get(f['source'],0) if f['source'] in ('plant','sky') else None
        if 'category' in f:
            return r['costs'].get(f['category'],0) if f['category'] in (
                'economy','defense','infrastructure','offense','consumables') else None
        return r[name]
    if name not in ('count','working','occupied','empty','rows','cols','present'):
        return facts.get(name) if not f else None
    def unknown(reason):
        if issues is not None:
            issues.append(reason)
        return None

    modern = measurement == MEASUREMENT
    if set(f)-{'rows','cols','type','layer','asset'}-({'working'} if modern else set()):
        return None
    if 'layer' in f and f['layer'] not in ('main','base','armor','overlay'):
        return None
    types = None
    if 'type' in f:
        if modern:
            types = type_union(f['type'], facts['catalog'])
            if not types:
                return unknown('invalid or unknown type in union')
        elif f['type'] not in facts['catalog']:
            return None
        else:
            types = {f['type']}
    if 'working' in f and type(f['working']) is not bool:
        return unknown('working requires boolean')
    area = facts['area']
    for axis,n in [('rows',0),('cols',1)]:
        if axis in f:
            values = f[axis]
            if not isinstance(values,list) or not values or not all(type(v) is int and v in {c[n] for c in area} for v in values):
                return None
            area = [c for c in area if c[n] in values]
    cells = set()
    count = work = 0
    if 'asset' in f and (not isinstance(f['asset'],str) or f['asset'] not in facts['known']):
        return None
    for p in facts['plants']:
        if 'asset' in f and uid(f['asset'])!=uid(p['id']):
            continue
        if (types is not None and p['type'] not in types) or f.get('layer',p['occupied_layer'])!=p['occupied_layer']:
            continue
        hit = set(positions(p)).intersection(map(tuple,area))
        if hit:
            flag = p.get('working')
            if modern and ('working' in f or name=='working') and type(flag) is not bool:
                return unknown('public working state unavailable')
            if 'working' in f and f['working'] is not flag:
                continue
            cells.update(hit)
            count += 1
            work += int(bool(flag))
    return dict(count=count,working=work,present=bool(count),occupied=len(cells),empty=len(area)-len(cells),
                rows=len({c[0] for c in cells}),cols=len({c[1] for c in cells}))[name]


def totals():
    return dict(income=0,spent=0,active=0,sources={},costs={})


def summarize(row):
    def rate(k):
        return row[k]*100/row['active'] if row['active'] else None
    return dict(deepcopy(row),net=row['income']-row['spent'],income_rate=rate('income'),spent_rate=rate('spent'))


class Measures:
    def __init__(self):
        self.game = totals()
        self.cycle = totals()
        self.chains = {}
        self.known = []
        self.complete = True

    def advance(self,o,a,t,row):
        start,end,playing,got,paid = row
        old,new = layer_map(o),layer_map(t['observation'])
        e = next((e for e in t['events'] if e['type']=='planted'),None)
        if e:
            seed = e['imitates'] or e['seed']
            need = prerequisites().get(seed)
            parents = [k for k,p in old.items() if k not in new and p['type']==need and p['row']==e['row']
                       and p['col']-e['col'] in range(2 if seed=='cob_cannon' else 1)]
            if need and len(parents)!=(2 if seed=='cob_cannon' else 1):
                self.complete = False
            self.chains[uid(e['plant_id'])] = paid+sum(self.chains.get(k,0) for k in parents)
        for k,p in new.items():
            if k not in self.chains and p.get('imitated'):
                sources = [j for j,q in old.items() if j not in new and q.get('imitates')==p['type']
                           and positions(q)==positions(p)]
                if e and e.get('imitates')==p['type'] and all(e[z]==p[z] for z in ('row','col')):
                    sources.append(uid(e['plant_id']))
                if len(sources)==1 and sources[0] in self.chains:
                    self.chains[k] = self.chains[sources[0]]
            if k not in self.chains:
                self.complete = False
            if p['id'] not in self.known:
                self.known.append(p['id'])
        self.chains = {k:v for k,v in self.chains.items() if k in new}
        for r in (self.game,self.cycle):
            r['active'] += (end-start)*playing
            r['income'] += got
            r['spent'] += paid
            if got:
                source = next(s['source'] for s in o['collectible_sun'] if s['id']==a['id'])
                r['sources'][source] = r['sources'].get(source,0)+got
            if paid:
                group = category(seed)
                r['costs'][group] = r['costs'].get(group,0)+paid

    def facts(self,o):
        plants = list(layer_map(o).values())
        prod = [p for p in plants if category(p['type'])=='economy']
        return dict(**point(o),game=summarize(self.game),cycle=summarize(self.cycle),
                    stock=sum(self.chains.values()) if self.complete else None,
                    producers=len(prod),working_producers=sum(bool(p['working']) for p in prod),
                    equivalent=producers(o)['equivalent'],mowers=sum(m['state']=='available' for m in o['mowers']),
                    area=[[i,j] for i,line in enumerate(o['board']['terrain']) for j in range(len(line))],
                    plants=plants,known=list(self.known),catalog=list(prerequisites()))


def evaluate(target, facts, measurement=MEASUREMENT):
    tests = []
    for c in target['conditions']:
        name,f,op,value = c if isinstance(c,list) and len(c)==4 else (None,None,None,None)
        issues = []
        actual = read_metric(name,f,facts,measurement,issues)
        tests.append(dict(**({'issues':issues} if issues else {}),actual=actual,unit=UNITS.get(name) if isinstance(name,str) else None,
                          **compare(actual,op,value)))
    measured = sum(x['met'] is not None for x in tests)
    return dict(tests=tests, support='unknown' if not measured else 'full' if measured==len(tests) else 'partial',
                met=all(x['met'] for x in tests) if measured and measured==len(tests) else None)


def cycle(first):
    return dict(start=first,end=first+4,events=[],targets=[],forecasts=[],active={},status='open')


class Milestones:
    def __init__(self, initial, measurement=MEASUREMENT):
        guidance(measurement)
        self.measurement = measurement
        self.initial = initial
        self.current = cycle(0)
        self.closed = []
        self.metrics = Measures()
        self.cursor = 0
        self.reached = None

    def begin(self,o):
        if not self.cursor and not self.current['events']:
            self.apply(self.initial,o,0,'initial')

    def apply(self,raw,o,strategy,trigger):
        c = self.current
        event = dict(**point(o),strategy=strategy,trigger=trigger,raw=deepcopy(raw),issues=[],changes=[])
        event['decision_step'] = 0 if trigger=='initial' else o['revision']+1
        c['events'].append(event)
        try:
            changes = strict_json(raw) if isinstance(raw,str) else raw
            compact(changes).encode()
            if not isinstance(changes,list):
                raise ValueError
        except (TypeError,ValueError,RecursionError,ProtocolError):
            event['issues'].append('invalid array, retained existing state')
            return
        for index,item in enumerate(changes):
            if not isinstance(item,dict):
                event['issues'].append([index,'invalid item'])
                continue
            op,key = item.get('op'),item.get('id')
            missing = [k for k in ('reason','news','relation') if not item.get(k)]
            if op in ('ADD','REVISE','REPLACE'):
                missing += [k for k in ('description','tradeoff','rethink','topic') if not item.get(k)]
            if missing:
                event['issues'].append([index,'metadata absent',missing])
            if op=='SKIP':
                continue
            if op not in ('KEEP','ADD','REVISE','REPLACE','ABANDON') or not isinstance(key,str) or not key.strip():
                event['issues'].append([index,'invalid operation or id'])
                continue
            old = c['active'].get(key)
            if op!='ADD' and (not old or type(item.get('version'))!=int or item['version']!=old['version']):
                event['issues'].append([index,'stale or missing reference'])
                continue
            dest = item.get('new_id') if op=='REPLACE' else key
            if op in ('ADD','REPLACE') and (not isinstance(dest,str) or not dest.strip()
                    or any(t['id']==dest for t in c['targets'])):
                event['issues'].append([index,'missing or reused id'])
                continue
            if op in ('ADD','REVISE','REPLACE'):
                conditions = item.get('conditions')
                if not isinstance(conditions,list) or not conditions:
                    if not item.get('description'):
                        event['issues'].append([index,'missing target'])
                        continue
                    conditions = []
                    event['issues'].append([index,'unmeasured declaration'])
                new = dict(id=dest,version=old['version']+1 if op=='REVISE' else 1,conditions=conditions,
                           topic=item.get('topic'),description=item.get('description'),event=len(c['events'])-1)
                c['targets'].append(new)
                c['active'][dest] = new
            if op in ('ABANDON','REPLACE'):
                del c['active'][key]
            new = c['active'].get(dest)
            event['changes'].append(dict(op=op,before=old,after=new,index=index))
            if 'forecast' in item and new:
                pred = item['forecast']
                values = pred.get('values') if isinstance(pred,dict) else None
                if not isinstance(values,list) or len(values)!=len(new['conditions']):
                    event['issues'].append([index,'invalid forecast shape'])
                    continue
                missing = [k for k in ('basis','uncertainty','change') if not pred.get(k)]
                if missing:
                    event['issues'].append([index,'forecast metadata absent',missing])
                clean = []
                for v in values:
                    if v is None or type(v) is bool or number(v) or (
                            isinstance(v,list) and len(v)==2 and all(map(number,v)) and v[0]<=v[1]):
                        clean.append(v)
                    else:
                        event['issues'].append([index,'unknown prediction',len(clean)])
                        clean.append(None)
                c['forecasts'].append(dict(id=dest,version=new['version'],values=clean,
                                           event=len(c['events'])-1,index=index))

    def context(self,o):
        self.begin(o)
        c = self.current
        facts = self.metrics.facts(o)
        out = dict(flags=[c['start'],c['end']],cycle=facts['cycle'],active=[])
        for t in sorted(c['active'].values(),key=lambda t:t['id']):
            pred = next((p for p in reversed(c['forecasts']) if (p['id'],p['version'])==(t['id'],t['version'])),None)
            item = dict(id=t['id'],version=t['version'],topic=t['topic'],description=t['description'],
                        conditions=t['conditions'],current=[x['actual'] for x in evaluate(t,facts,self.measurement)['tests']],
                        prediction=pred['values'] if pred else None)
            if len(compact(out['active']+[item]).encode())<=3000:
                out['active'].append(item)
        out['omitted'] = len(c['active'])-len(out['active'])
        if self.closed and o['phase']=='seed_selection' and o['wave']['flags_completed']==c['start']:
            last = self.closed[-1]
            out['previous'] = []
            for t in sorted(last['active'].values(),key=lambda t:t['id']):
                item = [t['id'],t['conditions'],[x['actual'] for x in evaluate(t,last['actual'],self.measurement)['tests']]]
                if len(compact(out['previous']+[item]).encode())<=1800:
                    out['previous'].append(item)
            out['previous_omitted'] = len(last['active'])-len(out['previous'])
        return out

    def confirm(self,o,a,t,row,reply,version,trigger):
        if self.cursor!=o['revision'] or t['observation']['revision']!=self.cursor+1:
            raise ValueError('Nonconsecutive milestone state')
        self.begin(o)
        n = t['observation']
        if trigger:
            self.apply(reply.get('milestone'),o,version,trigger)
        self.metrics.advance(o,a,t,row)
        self.cursor = n['revision']
        if n['wave']['flags_completed']>=self.current['end']:
            if not self.reached:
                self.reached = point(n)
            if n['phase']=='seed_selection' or n['terminal']['done']:
                self.closed.append(self.result(n,'complete'))
                self.current = cycle(self.current['end'])
                self.metrics.cycle = totals()
                self.reached = None

    def result(self,o,status):
        facts = self.metrics.facts(o)
        c = deepcopy(self.current)
        results = [evaluate(t,facts,self.measurement) for t in c['targets']]
        for p in c['forecasts']:
            i = next(i for i,t in enumerate(c['targets']) if (t['id'],t['version'])==(p['id'],p['version']))
            p['errors'] = [compare(x['actual'],'range' if isinstance(v,list) else 'eq',v)
                           for x,v in zip(results[i]['tests'],p['values'])]
        return dict(c,status=status,actual=facts,reached=self.reached,results=results)

    def export(self):
        return deepcopy(dict(**(dict(measurement=self.measurement) if self.measurement!=LEGACY else {}),
                             format=VERSION,initial=self.initial,current=self.current,closed=self.closed,
                             metrics=vars(self.metrics),cursor=self.cursor,reached=self.reached))

    @classmethod
    def restore(cls,x,o):
        from pvz_ai.checkpoints import require
        require(x['format']==VERSION and x['cursor']==o['revision'] and
                x['current']['start']==4*len(x['closed'])==o['wave']['flags_completed']//4*4
                and all(c['end']==4*(i+1) and c['status']=='complete' for i,c in enumerate(x['closed'])),
                'Milestone checkpoint mismatch')
        require(x['current']['end']==x['current']['start']+4 and x['current']['status']=='open'
                and all(ev['step']<=o['revision'] and ev['tick']<=o['tick']
                        for c in x['closed']+[x['current']] for ev in c['events'])
                and all(c['actual']['step']<=o['revision'] and c['actual']['flags']==c['end']
                        for c in x['closed']), 'Invalid milestone history')
        s = cls(x['initial'],x.get('measurement',LEGACY))
        s.metrics.__dict__.update(deepcopy(x['metrics']))
        for key in ('current','closed','cursor','reached'):
            setattr(s,key,deepcopy(x[key]))
        for p in layer_map(o).values():
            if p['id'] not in s.metrics.known:
                s.metrics.known.append(p['id'])
        return s
