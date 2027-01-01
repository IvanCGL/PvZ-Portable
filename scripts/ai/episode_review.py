"""Direct, one-shot retrospective of the sealed D/E/G episode. No gameplay imports run."""
import json
import sys

from layered_review import D, E, ROOT, HASHES, LEGEND, project_chain, read, response
from milestone_review import (METHOD, MEASUREMENT, HEADING, Milestones, guidance,
                              COMMON, SCHEMA, check, cli, compact, digest, save, submit)

G = ROOT/'task047g'
OUT = ROOT/'task047g_r'
SOURCES = {p:h for p,h in HASHES.items() if p.parent != E or p.name=='game.jsonl'}
SOURCES.update({
    G/'game.jsonl':'94a7e40ced1086861159cd26bf5a4cdb05453df5326fd9d704d36d091584c76a',
    G/'milestones.json':'06b6556836c151c28dff7a7b39b75a56d95296d9d3e9396a973e544e69749e24',
    G/'evidence.json':'09cae3a9345c4f5b20a268a240bf765674016ade48b2a61899347d04db338144',
    D/'inherited.json':'a04c78552b7cbf2dccc74d055794897b4801a2fdc3768d8d5b3de6fc73346a95',
})
QUESTION = """你刚刚完成了一次从空场开始、直至自然战败的泳池无尽游戏实验。

本次游戏从已有的初始战略备忘录及阶段性目标开始，过程中可以自主制定和调整执行方案、战略及目标。

请根据完整的游戏记录、最初的战略、历次目标与预测，完成一次独立复盘。

请自主选择你认为重要的问题、发展时期和证据，分析不同决策及其后续影响，评价原有战略假设、目标、预测与实际行动。

哪些判断得到了支持，哪些判断值得重新考虑，哪些问题仍然缺少足够的证据？

如果从空场重新开始一次同类型游戏，你会如何制定下一局的发展战略和阶段性目标？

请说明你的依据、取舍、不确定性，以及哪些未来观测可能使你重新考虑这些判断。

你可以保留原有判断，也可以自主提出其他方案。

第一部分为自主复盘正文，具体内容和组织方式由你决定。

第二部分使用独占一行的标题“## 重新开始的周期声明”，其后仅写下一局首个四旗周期的 milestone JSON 数组原文，不加代码围栏。

按照新的空场独立声明，沿用的目标也以 ADD 重新登记，不引用旧版本。"""
NOTES = """cycle.events 的 #0 为初始目标，后续按决策步。flags 为统计区间，lost 的 observed 只是中断时各目标按条件顺序的观察值，没有该周期期满结果。legal 为行动前变化点[起步,至少一格可种的槽号串(0起),合法开炮动作数]，不代表所有位置可用。states 按每波每种敌人每种状态首次决策前样本列[步,行,身体中心列,种类,状态]，不等于实际出现时刻。lastAction 为最后一次行动前后，enemies 列[行,身体中心列,种类,状态,阵营]，packets 为行动前卡牌。Observer 只列已记录的创建事件，未记录不等于未发生。"""


def prepare():
    for path,h in SOURCES.items():
        check(digest(path.read_bytes())==h,'Source drift '+path.name)
    ms = read(G/'milestones.json')
    check(ms['measurement']==MEASUREMENT and [x['end'] for x in ms['closed']]==[4,8,12,16]
          and ms['partial']['status']=='lost','Invalid periods')
    cycles = ms['closed']+[ms['partial']]
    check(json.loads(cycles[0]['events'][0]['raw'])==read(D/'inherited.json'),'Initial goals')
    data = read(G/'evidence.json')
    blocks = project_chain(data,cycles,(D,E,G),2678,extended=True)
    end = blocks[-1]['lastAction']['after']
    check(end['flags']==17 and end['terminal']==dict(done=True,outcome='lost'),'Invalid terminal')
    facts = dict(memo=(D/'memo.txt').read_text(),blocks=blocks)
    return package(facts,SOURCES)


def package(facts,sources):
    prompt = '\n'.join([QUESTION,METHOD.read_text(),guidance(MEASUREMENT),COMMON,LEGEND,NOTES])
    raw = (prompt+'\n'+compact(facts)).encode()
    check(len(raw)+30000<475000,'Review context budget')
    meta = dict(task='review',model=cli.MODEL,reasoning_effort=cli.EFFORT,timeout_seconds=420,
                max_requests=1,application_retries=0,input_sha256=digest(raw),
                schema_sha256=digest(compact(SCHEMA).encode()))
    files = {'method.md':METHOD.read_bytes(),'question.txt':QUESTION.encode(),'prompt.txt':prompt.encode(),
             'projection.json':compact(facts).encode(),'input.txt':raw,'schema.json':compact(SCHEMA).encode(),
             'request.json':compact(meta).encode()}
    files['manifest.json'] = compact(dict(sources={str(p.relative_to(ROOT.parent)):h for p,h in sources.items()},
        sizes={k:len(x) for k,x in files.items()},sha256={k:digest(x) for k,x in files.items()},
        measurement=MEASUREMENT,method='milestone-review-v1')).encode()
    return files


def candidate(OUT=OUT,D=D):
    answer = response(OUT)
    section = answer.partition(HEADING)[2]
    save(OUT/'candidate.txt',section.encode())
    raw = section.strip()
    if raw.startswith('```') and raw.endswith('```'):
        raw = raw.partition('\n')[2][:-3].strip()
    with (D/'game.jsonl').open() as f:
        initial = json.loads(next(f))['initial']
    state = Milestones(raw,MEASUREMENT)
    state.begin(initial)
    save(OUT/'candidate.json',state.current)
    print(state.current['events'][0]['issues'])


def main(prepare,OUT,D):
    check(sys.argv[1:] in (['freeze'],['verify'],['send'],['candidate']),'Invalid mode')
    mode = sys.argv[1]
    if mode=='candidate':
        candidate(OUT,D)
    else:
        files = prepare()
        if mode=='freeze':
            OUT.mkdir(mode=0o700)
        for name,content in files.items():
            if mode=='freeze':
                save(OUT/name,content)
            check((OUT/name).read_bytes()==content,'Input drift '+name)
        print(len(files['input.txt']),digest(files['input.txt']),flush=True)
        if mode=='send':
            submit(OUT,json.loads(files['request.json']),files['input.txt'],files['schema.json'])


if __name__=='__main__':
    main(prepare,OUT,D)
