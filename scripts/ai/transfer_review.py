"""One independent milestone review from the actual transferred run only."""
import argparse
import json

from goal_transfer import OUT as RUN, FIELDS
from goal_transfer_audit import series
from milestone_review import (QUESTION, HEADING, MEASUREMENT, Milestones, check, digest,
                              evidence, package, project, projection, save, steps, submit,
                              verify_bundles, verify_trace)

OUT = RUN.parent/'task047d_r'
ASK = QUESTION.replace('由自己独立选择长期战略、制定阶段性量化目标并执行的游戏实验。',
                       '游戏实验。本次从已有的初始战略备忘录和阶段性目标开始，过程中可以自主制定和调整执行方案、战略及目标。')
NOTES = """实录从空场至统计周期正式交接，停止时仍存活。initialStrategy 是本局实际初始备忘录，initialGoals 是初始声明，无初始预测。gameplay 为公开事件压缩。reviews 依次为复查前面板 before、当次回答 strategy 和 raw、计划处理 plan 及确认后面板 after。event 从0按初始声明及后续 reviews 排序。results 和 forecasts 为本局结算，delta 为实际减目标或预测，区间内为0，区间外相对最近边界。null 未知。
endpoints 从第0步初始状态起每步一行[结束tick,已完成旗,动作代码,余额,在途,工作等效,存活投入,按初始声明顺序展开的条件读数]。代码 s选卡 p种植 c收取 w等待 f开炮。edges 按条件顺序记录满足状态变化，最后一组是共同满足状态。parents 为购买步到被消耗前置购买步的映射。assetStates 按购买步给出首次占格和后续类型、层或工作状态变化[确认步,类型,层,工作标志]。额外统计及 Observer 仅事后可查。省略逐帧和逐敌日志、单独 FOLLOW、完整合法格列表和未执行动作结果，不从这些缺口推定因果。"""
SOURCES = {
    'game.jsonl':'8a7b3c3909d7e1c33f86777a1117e3b528291067b1cd1f0db9cdef6e7c1ee40c',
    'native.jsonl':'1b7621161e46a661a2fcbc71dd72d95261e8cd5f6e5c6306cb464e64586e9aed',
    'milestones.json':'5aacd473004881d01a5d85a895c80b8b3e1764361aff37c8846846e9138ecc19',
    'memo.txt':'5efb37df6b5fe702698f9c81b5e73cc56826848969befbf5eff97a5bd9e99e2c',
    'inherited.json':'a04c78552b7cbf2dccc74d055794897b4801a2fdc3768d8d5b3de6fc73346a95',
}


def prepare():
    for name,sha in SOURCES.items():
        check(digest((RUN/name).read_bytes())==sha,'Source drift '+name)
    path = RUN/'game.jsonl'
    verify_bundles(path,RUN/'checkpoints')
    check(verify_trace(path)['reason']=='flag_limit','Incomplete cycle')
    memo = (RUN/'memo.txt').read_text()
    goals = json.loads((RUN/'inherited.json').read_bytes())
    m,_,_ = next(steps(path))
    prompt = json.loads(m['input']['prompt'])
    check(prompt['initial_strategy_memo']==memo and all(set(g)==set(FIELDS) for g in goals),
          'Invalid transferred inputs')
    summary = json.loads((RUN/'milestones.json').read_bytes())
    c, = summary['closed']
    check(summary['measurement']==MEASUREMENT and json.loads(c['events'][0]['raw'])==goals,
          'Goal mismatch')
    history = series(RUN,goals)
    data,v,counts = evidence(RUN)
    stats = data['resource_statistics']
    assets = data['asset_lifecycle']
    states = {}
    for i,x in assets.items():
        changes = states[i] = []
        for step,_,name,layer,_,flag,*_ in x['states']:
            if not changes or changes[-1][1:] != [name,layer,flag]:
                changes.append([step,name,layer,flag])
    endpoints = []
    for i,r in enumerate(history['rows']):
        code,stock = None,0
        if i:
            d,l = data['decisions'][i-1],stats['ledger'][i-1]
            check(r['step']==d['step']==i and r['balance']==l['balance'] and
                  r['equivalent']==l['equivalent'],'Ledger drift')
            code,stock = d['action']['type'][0],l['stock']
        endpoints.append([r['tick'],r['flags'],code,r['balance'],r['pending'],r['equivalent'],
                          stock,[x['actual'] for t in r['initial'] for x in t['tests']]])
    check(len(endpoints)==v['steps']+1,'Missing endpoints')
    facts = dict(initialStrategy=memo,initialGoals=goals,gameplay=project(path),
                 reviews=history['reviews'],edges=history['edges'],endpoints=endpoints,
                 objective=projection(data),total=stats['total'],stageFlows=[s['flow'] for s in stats['stages']],
                 assetStates=states,parents={i:x['parents'] for i,x in assets.items() if x['parents']},
                 observerCounts=counts,targets=c['targets'],forecasts=c['forecasts'],results=c['results'])
    return package(ASK,NOTES,facts,data,v,SOURCES)


def candidate():
    raw = (OUT/'first_review.txt').read_bytes()
    result = json.loads((OUT/'result.json').read_bytes())
    check(result['success'] and result['text_sha256']==digest(raw),'Unconfirmed response')
    section = raw.decode().partition(HEADING)[2]
    save(OUT/'candidate.txt',section.encode())
    text = section.strip()
    if text.startswith('```') and text.endswith('```'):
        text = text.partition('\n')[2][:-3].strip()
    with (RUN/'game.jsonl').open() as stream:
        initial = json.loads(next(stream))['initial']
    state = Milestones(text,MEASUREMENT)
    state.begin(initial)
    save(OUT/'candidate.json',state.current)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('freeze','verify','send','candidate'))
    mode = parser.parse_args().mode
    if mode=='candidate':
        candidate()
    else:
        files = prepare()
        if mode=='freeze':
            OUT.mkdir(mode=0o700)
        for name,content in files.items():
            if mode=='freeze':
                save(OUT/name,content)
            check((OUT/name).read_bytes()==content,'Archive mismatch '+name)
        if mode=='send':
            submit(OUT,json.loads(files['request.json']),files['input.txt'],files['schema.json'])
