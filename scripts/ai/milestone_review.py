"""Offline, one-shot review of a sealed milestone-v1 cycle."""
import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from continuous_archive import archive, verify as verify_trace
from milestone_pilot import OUT as BASE, export
from milestones import MEASUREMENT, Milestones, guidance, evaluate
from objective_evidence import collect, observer, projection, verify, LEGEND
from pilot_record import project, stage_stats, steps
from read_trajectory import verify_bundles
from strategic_discovery import COMMON, SCHEMA, check, cli, compact, digest, save, submit
from strategy_memory import StrategyMemory

OUT = BASE.parent/'task047c'
METHOD = BASE.parents[1]/'docs/ai/retrospective/MILESTONE_REVIEW_V1.md'
SOURCE = {
    'game.jsonl':'bbfe16938d5203f3c8c9b4dd93da79ecd1ea3ee75525a8dc75114554ace54a15',
    'native.jsonl':'c013e41e7111fc7e1f8aba84da86877d0beed364ab9a0b3c1156a35582e93968',
    'milestones.json':'b11a0c092d96be51fc74e4b686e7b4a42c056ba1232a9fd1066f39a443b910d1',
    'selection/first_review.txt':'8aad284c0c38171f08deda07f87cf00d9cc34b557c1d32544a09397782bb24b0'
}


def inputs():
    files = {str(p.relative_to(BASE)):digest(p.read_bytes()) for p in BASE.rglob('*') if p.is_file()}
    check(all(files[k]==v for k,v in SOURCE.items()),'Unexpected source')
    return files


def values(results):
    return [x['actual'] for r in results for x in r['tests']]


def measure():
    before = inputs()
    path = BASE/'game.jsonl'
    verify_bundles(path,BASE/'checkpoints')
    result = verify_trace(path)
    check(result['reason']=='flag_limit','Incomplete historical cycle')
    original = (BASE/'milestones.json').read_bytes()
    with TemporaryDirectory() as tmp:
        dest = Path(tmp)/'legacy.json'
        export(path,dest)
        check(dest.read_bytes()==original,'Legacy export mismatch')
    old = json.loads(original)
    c, = old['closed']
    initial = c['events'][0]['raw']
    strategy = (BASE/'selection/first_review.txt').read_text()
    check(initial==strategy.split('## 周期声明\n')[1].split('## 战略备忘录')[0].strip(),'Initial target mismatch')
    s = StrategyMemory(dict(format='milestone-v1',measurement=MEASUREMENT,initial=initial))
    ms = s.milestones
    track, reviews = [], []
    for m,d,t in steps(path):
        o,n = d['before'],t['observation']
        i = n['revision']
        reply = json.loads(m['output'])
        ms.begin(o)
        if s.reason(o):
            seen = json.loads(m['input']['prompt'])['milestones']
            reviews.append(dict(step=i,tick=o['tick'],flags=o['wave']['flags_completed'],
                                online=seen['active'],offline=ms.context(o)['active'],
                                statement=reply['strategy'],operations=reply['milestone']))
        s.confirm(o,d['action'],t,reply,t['plan_resolution'])
        facts = ms.closed[0]['actual'] if ms.closed else ms.metrics.facts(n)
        targets = ms.closed[0]['targets'] if ms.closed else ms.current['targets']
        measured = [evaluate(x,facts) for x in targets]
        prior = old['timeline'][i-1]
        check(prior['step']==i and prior['progress'][0]==measured[0],'Economic drift')
        check(all(x is not None for x in values(measured)),'Unmeasured historical condition')
        track.append(dict(step=i,tick=n['tick'],flags=facts['flags'],phase=n['phase'],
                          legacy=values(prior['progress']),offline=values(measured),pending=facts['pending'],
                          stock=facts['stock'],progress=measured))
    cycle, = ms.closed
    for key in ('events','targets','active','actual','reached'):
        check(c[key]==cycle[key], 'Cycle drift '+key)
    check(len(track)==len(old['timeline'])==653 and len(reviews)==8,'Missing endpoints')
    check(len(c['forecasts'])==len(cycle['forecasts']),'Missing forecasts')
    for x,y in zip(c['forecasts'],cycle['forecasts']):
        check(dict(x,errors=y['errors'])==y,'Prediction drift')
        if x['id']==c['targets'][0]['id']:
            check(x==y,'Economic forecast drift')
    check(before==inputs(),'Source changed')
    return dict(posthoc=True,measurement=MEASUREMENT,sources=before,cycle=cycle,track=track,
                reviews=reviews,original_results=c['results'],original_forecasts=c['forecasts'])


def evidence(base=BASE):
    path = base/'game.jsonl'
    ref = archive(path)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for file in ('game.jsonl','native.jsonl'):
            shutil.copyfile(base/file,folder/file)
        for k,v in dict(ledger=ref['ledger'],departures=ref['departures'],stages=stage_stats(path)).items():
            save(folder/(k+'.json'),v)
        parts = [(folder,len(ref['ledger']))]
        data = collect(parts)
        counts = observer(parts,data)
        return data,verify(data),counts


QUESTION = """你刚刚完成了一次由自己独立选择长期战略、制定阶段性量化目标并执行的游戏实验。请根据最初的战略、目标、历次预测和实际游戏记录，完成独立复盘。自主划分发展时期，分析不同主题的关系，评价原有战略假设、目标、预测和实际行动。哪些判断得到支持、需要重新考虑或仍缺证据？衡量方式是否适合希望实现的状态，实际结果与先前预期有何差异？
如果从空场重新开始同类型实验，你会如何制定下一次的发展目标和战略？请说明依据、取舍、不确定性及可能改变判断的条件。
第一部分为自主复盘正文。第二部分用独占一行的标题“## 重新开始的周期声明”，其后仅写首个四旗周期的 milestone JSON 数组原文，不加代码围栏。以新空场独立声明，沿用的目标也以 ADD 重新登记，不引用旧版本。"""
HEADING = '## 重新开始的周期声明'
NOTES = """实录为从空场到完整统计周期交接，记录停止时仍存活。initialStrategy 为初始原文，gameplay 为公开事件压缩。reviews 每次决定前的 online 是当时目标面板，statement 和 operations 是当次回答，offline 为事后按原结构重算，绝非当时已知读数。original_results 与 original_forecasts 为原结算；results 与 forecasts 为事后重测。event 从0按初始声明及后续 reviews 排序。delta 为实际减目标或预测，区间内为0，区间外相对最近边界。null 未知。
endpoints 按确认步顺序从1起，每行[结束tick,已完成旗,动作代码,余额,在途,工作等效,存活投入,按目标声明顺序展开的事后阵型条件读数]。代码 s选卡 p种植 c收取 w等待 f开炮。阵型的 rows 遵循原结构化筛选，仅物理在位，工作状态可另查实体和棋盘。parents 为购买步到被消耗前置购买步的映射。assetStates 按购买步给出首次占格和后续类型、层或工作状态变化[确认步,类型,层,工作标志]。额外统计及 Observer 仅事后可查。省略逐帧和逐敌日志、单独 FOLLOW、完整合法格列表和未执行动作结果，不从这些缺口推定因果。"""


def prepare():
    post = measure()
    check((OUT/'posthoc.json').read_bytes()==compact(post).encode(),'Posthoc drift')
    data,v,counts = evidence()
    stats = data['resource_statistics']
    c = post['cycle']
    extra = projection(data)
    assets = data['asset_lifecycle']
    states = {}
    for i,x in assets.items():
        changes = states[i] = []
        for step,_,name,layer,_,flag,*_ in x['states']:
            if not changes or changes[-1][1:] != [name,layer,flag]:
                changes.append([step,name,layer,flag])
    endpoints = []
    for r,l,d in zip(post['track'],stats['ledger'],data['decisions']):
        check(r['step']==d['step'] and r['stock']==l['stock'] and
              r['offline'][:2]==[l['equivalent'],l['balance']], 'Ledger drift')
        endpoints.append([r['tick'],r['flags'],d['action']['type'][0],l['balance'],l['pending'],
                          l['equivalent'],l['stock'],r['offline'][2:]])
    check(len(endpoints)==v['steps'],'Missing evidence')
    facts = dict(initialStrategy=(BASE/'selection/first_review.txt').read_text(),
                 gameplay=project(BASE/'game.jsonl'),reviews=post['reviews'],
                 endpoints=endpoints,objective=extra,total=stats['total'],
                 stageFlows=[s['flow'] for s in stats['stages']],assetStates=states,
                 parents={i:x['parents'] for i,x in assets.items() if x['parents']},
                 observerCounts=counts,targets=c['targets'],forecasts=c['forecasts'],results=c['results'],
                 original_results=post['original_results'],original_forecasts=post['original_forecasts'])
    return package(QUESTION,NOTES,facts,data,v,post['sources'],posthoc=digest(compact(post).encode()))


def package(question,notes,facts,data,v,sources,**metadata):
    method = METHOD.read_text()
    prompt = '\n'.join([question,method,guidance(MEASUREMENT),COMMON,notes,LEGEND])
    payload = (prompt+'\n'+compact(facts)).encode()
    schema = compact(SCHEMA).encode()
    meta = dict(task='review',model=cli.MODEL,reasoning_effort=cli.EFFORT,timeout_seconds=300,
                max_requests=1,application_retries=0,input_sha256=digest(payload),schema_sha256=digest(schema))
    files = {'input.txt':payload,'schema.json':schema,'request.json':meta,'prompt.txt':prompt.encode(),
             'method.md':method.encode(),'projection.json':facts,'evidence.json':data,'checks.json':v}
    files = {k:x if isinstance(x,bytes) else compact(x).encode() for k,x in files.items()}
    files['manifest.json'] = compact(dict(measurement=MEASUREMENT,method='milestone-review-v1',
        evidence='objective-evidence-v1',sources=sources,**metadata,
        sizes={k:len(compact(x).encode()) for k,x in facts.items()},
        sha256={k:digest(x) for k,x in files.items()})).encode()
    return files


def candidate():
    result = json.loads((OUT/'result.json').read_bytes())
    text = (OUT/'first_review.txt').read_bytes()
    check(result['success'] and digest(text)==result['text_sha256'],'Invalid review')
    raw = text.decode().partition(HEADING+'\n')[2]
    save(OUT/'candidate.txt',raw.encode())
    initial = json.loads(next((BASE/'game.jsonl').open()))['initial']
    state = Milestones(raw)
    state.begin(initial)
    facts = state.metrics.facts(initial)
    save(OUT/'candidate.json',dict(hypothetical=True,measurement=MEASUREMENT,
         declarations=state.current,empty_board_probe=[evaluate(t,facts) for t in state.current['targets']]))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('measure','freeze','verify','send','candidate'))
    mode = parser.parse_args().mode
    if mode=='measure':
        OUT.mkdir(exist_ok=True)
        save(OUT/'posthoc.json',measure())
    elif mode=='candidate':
        candidate()
    else:
        files = prepare()
        for name,content in files.items():
            if mode=='freeze':
                save(OUT/name,content)
            check((OUT/name).read_bytes()==content,'Archive mismatch '+name)
        print(len(files['input.txt']),digest(files['input.txt']),flush=True)
        if mode=='send':
            submit(OUT,json.loads(files['request.json']),files['input.txt'],files['schema.json'])
