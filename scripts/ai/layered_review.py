"""Offline, paired review. The only model-derived input is three frozen local texts."""
from collections import Counter
import json
import sys

from milestone_review import METHOD, COMMON, SCHEMA, cli, submit, save, check, digest, compact
from objective_evidence import uid, layer_map
from pilot_record import steps

ROOT = METHOD.parents[3]/'logs'
D,E,OUT = [ROOT/name for name in ('task047d','task047e','task047f')]
HASHES = {
    D/'game.jsonl':'8a7b3c3909d7e1c33f86777a1117e3b528291067b1cd1f0db9cdef6e7c1ee40c',
    E/'game.jsonl':'7876327267b7db21f35ba1b24c5dda589a7ada8ca5334c905d571b2bb0f254d1',
    E/'milestones.json':'c35793927dbabd4b8966011a4bf8e194ea003845652be173d5c347aa9591b397',
    E/'evidence.json':'39a3bfaadbf3c4b6c0440538f78ec177cc290531edc8c426a453b44d6e63db60',
    D/'memo.txt':'5efb37df6b5fe702698f9c81b5e73cc56826848969befbf5eff97a5bd9e99e2c',
    METHOD:'7e1b973dbd3befa386249ff749422c82fa6446bfb5a159294000fd39e4a2abd6',
}
LOCAL = ('B1','B2','B3')
GLOBAL = """请根据这次泳池无尽从空场到记录截止的同一局材料独立复盘。截止时仍存活。请自主选择重要问题、时期和证据，跨期检验判断，说明哪些问题仍无法回答。若有附录意见，请独立检验，允许采纳、修正或拒绝。分别考虑从当前状态继续和从空场重新开始时的目标与方案，说明取舍及可证伪条件。允许维持现有判断。"""
PART = """请独立复盘所给的一段泳池无尽记录。只依据本段可见材料，自主选择重要问题、时期和证据。请为后续阅读者概括本段，保留重要判断的步号、适用条件、未决问题及可能在以后出现的影响和检验方式。未来结果未知，不必推定存在问题。"""
LEGEND = """同局连续记录，每四旗统计一次，不指定发展阶段。行列从0，100 tick/秒，#为全局确认步。前为决策前，后为确认后。memo为初始备忘录，entry为入段时已知信息。附加统计仅事后可查，不能当作当时所知。
stage含流量、前后余额、段内极值、末在位链投入与板面。active为有效战斗刻。cards按槽列[卡名,使用次数,可合法种植的决策端点数]。board按[购买步,类型,行,列,层,宽,HP,工作标志]，多格只列原点。
waves按行动前已生成波数，列[波,起止步,实收,实付,末余额,各敌种最近一次样本]，样本为[种类,取得最小身体中心列的决策前步号,行,列,状态]，只含本体存活敌方，地下、反向等不必然构成突破。contacts为同种同行连续观测啃食的[首末决策前步,行,种类,同时啃食最大数]，不指定受害者。
life逐笔列[购买步,类型,行,列,实付,含前置链投入,前置步,退出步或0,退出类,本段端点可见掉血,本段Observer创建次数]。carry为期初在位资产的同期记录，勿重复计费。departure非主动离场不认定原因，transient不保证生效，unknown未知。投射物创建不代表命中。changes列[步,确认后余额,在途,等效产能,车数]，保留期初、支付、离场、产能或车辆变化与交接。shots列[发射步,炮购买步,瞄准行,列]。actions从本期首步起每步一个字符，s选卡、c收阳、w等待、p种植、f开炮、x铲除。details逐次[步,推进tick数,实收,确认余额]，按连续相同后三项游程压缩，仅列变化。缺少逐帧、完整合法动作和未执行结果。
plans按确认步，strategy按[步,版本,声明]，journal按[步,关系,理由,取舍,恢复条件]省略单独FOLLOW。均为当时意图。cycle含原始目标操作及测量，按条件顺序，工作筛选不等于就绪。rows按占位行，delta为实际减目标或最近预测边界，区间内0，null未知。"""
RUBRIC = """先核验三周期经济恒等、全部购买及离场、敌情样本与边界、目标和声明覆盖。先冻结共同事实及全部模板。
以全局回答为单位逐项核对跨期主张的两个端点、证据准确性、竞争解释和未知，追踪局部判断保留、遗漏、修正及误传。
区分继续与重开，保留相反判断。记录计算成本，不按篇幅或观点数判优。一次配对不推断普遍因果。"""


def read(path):
    return json.loads(path.read_bytes())


def project():
    for path,h in HASHES.items():
        check(digest(path.read_bytes())==h,'Source drift '+path.name)
    return project_chain(read(E/'evidence.json'),read(E/'milestones.json')['closed'],(D,E),1655)


def project_chain(data,cycles,folders,length,*,extended=False):
    data['asset_lifecycle'] = assets = {int(i):x for i,x in data['asset_lifecycle'].items()}
    stats = data['resource_statistics']
    ledger = stats['ledger']
    owner = {uid(k):i for i,x in assets.items() for k in x['ids']}
    by_step = {}
    chooser = {}
    for folder in folders:
        for m,d,t in steps(folder/'game.jsonl'):
            o,n,a = d['before'],t['observation'],d['action']
            i = n['revision']
            check(i==len(by_step)+1 and data['decisions'][i-1]['action']==a
                  and ledger[i-1]['tick']==n['tick'],'Trace mismatch')
            if a["type"]=="select_seeds":
                chooser[i] = json.loads(m["input"]["prompt"])
            by_step[i] = (o,n,a,json.loads(m['output']),m['plan_proposed'] if t['plan_resolution']['committed'] else None)
    check(len(by_step)==length,'Incomplete chain')

    def board(o):
        return sorted([owner[k],p['type'],p['row'],p['col'],p['occupied_layer'],p['width'],p['hp'],p['working']]
                      for k,p in layer_map(o).items())

    blocks = []
    for j,c in enumerate(cycles):
        first = stats['stages'][2*j]['first']
        last = c['actual']['step']
        start = by_step[first][0]
        begin,end = start['tick'],by_step[last][1]['tick']
        def life(i):
            x = assets[i]
            z = x['event']
            exit_step,_,_,reason = x['exit']
            states = [s for s in x['states'] if s[0]<=last]
            hp = sum(max(0,a[4]-b[4]) for a,b in zip(states,states[1:]) if b[0]>=first)
            created = sum(begin<r[2]<=end and r[4]=='created' for r in x['observer'])
            return [i,x['seed'],z['row'],z['col'],z['cost_sun'],x['chain'],x['parents'],
                    *([exit_step,reason] if exit_step and exit_step<=last else [0,'present']),hp,created]
        entry = dict(board=board(start),balance=start['sun'],tick=begin)
        if j:
            for key in ('strategy_memory','prior_plan','milestones'):
                entry[key] = chooser[first][key]
        block = dict(flags=[c['start'],c['end']],steps=[first,last],entry=entry,
                     carry=[life(p[0]) for p in entry['board']],
                     life=[life(i) for i in sorted(assets) if first<=i<=last],
                     cycle=dict(events=[[v['decision_step'],v['raw']] for v in c['events']],
                                targets=c['targets'],results=c['results'],forecasts=c['forecasts']),
                     stages=[],strategy=[],plans=[],journal=[],shots=[],changes=[],contacts=[],actions="",details=[])
        exits = {x[7] for x in block['life']+block['carry']}
        last_contact = {}
        for k in range(2*j,min(2*j+2,len(stats['stages']))):
            st = stats['stages'][k]
            a,b = st['first'],st['last']
            cards = [[x['seed']+(':'+x['imitates'] if x['imitates'] else ''),len(x['uses']),
                      sum(v[1]-v[0]+1 for v in x['legal'])]
                     for x in data['opportunity_windows']['cards'][str(k)]]
            cash = [by_step[a][0]['sun']['balance']]+[l['balance'] for l in ledger[a-1:b]]
            stage = dict(st,preview=by_step[a][0]['seed_selection']['enemy_preview'],cards=cards,
                         cash=[cash[0],cash[-1],min(cash),max(cash)],board=board(by_step[b][1]),waves=[])
            if extended:
                stage['legal'] = []
                stage['states'] = []
            block['stages'].append(stage)
            for stage_no,w,v in stats['waves']:
                if stage_no!=k:
                    continue
                nearest = {}
                states = {}
                for i in range(v['first'],v['last']+1):
                    o,n,act,reply,plan = by_step[i]
                    block['actions'] += 'x' if act['type']=='shovel' else act['type'][0]
                    income = ledger[i-1]['total']['income']-(ledger[i-2]['total']['income'] if i>1 else 0)
                    item = [n['tick']-o['tick'],income,n['sun']['balance']]
                    if not block['details'] or block['details'][-1][1:]!=item:
                        block['details'].append([i,*item])
                    if extended:
                        options = data['decisions'][i-1]['options']
                        slots = ''.join(str(slot) for slot in range(len(cards)) if 'plant'+str(slot) in options)
                        row = [slots,len(options.get('fire_cob',[]))]
                        if not stage['legal'] or stage['legal'][-1][1:]!=row:
                            stage['legal'].append([i,*row])
                    eat = Counter()
                    for z in o['zombies']:
                        if z['side']!='hostile' or z['health']['body']<=0:
                            continue
                        row,kind,col = z['row'],z['type'],z['body_col']
                        if kind not in nearest or col<nearest[kind][2]:
                            nearest[kind] = [i,row,col,z['state']]
                        if extended:
                            states.setdefault((kind,z['state']),[i,row,round(col,3)])
                        if z['eating']:
                            eat[row,kind]+=1
                    for key,count in sorted(eat.items()):
                        x = last_contact.get(key)
                        if not x or x[1]!=i-1:
                            x = last_contact[key] = [i,i,*key,0]
                            block['contacts'].append(x)
                        x[1],x[-1] = i,max(x[-1],count)
                    if plan:
                        block['plans'].append([i,plan])
                    if reply.get('strategy'):
                        block['strategy'].append([i,ledger[i-1]['version'],reply['strategy']])
                    jr = reply.get('journal')
                    if isinstance(jr,dict):
                        block['journal'].append([i,*[jr.get(key) for key in ('relation','reason','tradeoff','resume_when')]])
                    if act['type']=='fire_cob':
                        block['shots'].append([i,owner[uid(act['target_id'])],act['row'],act['col']])
                    l = ledger[i-1]
                    cars = sum(x['state']=='available' for x in n['mowers'])
                    if i in (a,b) or i in exits or i in assets or l['equivalent']!=ledger[i-2]['equivalent'] or n['mowers']!=o['mowers']:
                        block['changes'].append([i,l['balance'],l['pending'],l['equivalent'],cars])
                if extended:
                    stage['states'].extend([*v,*k] for k,v in states.items())
                stage['waves'].append([w,v['first'],v['last'],v['income'],v['spent'],ledger[v['last']-1]['balance'],
                    [[name,i,row,round(col,3),state] for name,(i,row,col,state) in sorted(nearest.items())]])
        if extended:
            block['cycle']['status'] = c['status']
            if c['status']!='complete':
                block['cycle']['observed'] = [[x['actual'] for x in t['tests']]
                                               for t in block['cycle'].pop('results')]
                block['cycle']['forecasts'] = [{k:v for k,v in x.items() if k!='errors'}
                                               for x in c['forecasts']]
            if last==length:
                def edge(o):
                    return dict(tick=o['tick'],flags=o['wave']['flags_completed'],wave=o['wave']['spawned'],
                                phase=o['phase'],terminal=o['terminal'],sun=o['sun'],board=board(o),
                                cars=[[m['row'],m['state']] for m in o['mowers']],
                                enemies=[[z['row'],round(z['body_col'],3),z['type'],z['state'],z['side']]
                                         for z in o['zombies']])
                block['lastAction'] = dict(before=edge(by_step[last][0]),after=edge(by_step[last][1]))
                block['lastAction']['packets'] = by_step[last][0]['seed_packets']
        blocks.append(block)
    return blocks


def frozen():
    blocks = project()
    files = {'rubric.txt':RUBRIC,'schema.json':compact(SCHEMA),'method.md':METHOD.read_text(),
             'sources.json':compact({str(p.relative_to(ROOT.parent)):h for p,h in HASHES.items()}),
             'config.json':compact(dict(model=cli.MODEL,reasoning_effort=cli.EFFORT,
                                        timeout_seconds=420,application_retries=0,max_requests=1,task='review'))}
    for name,parts in [('A',blocks),*zip(LOCAL,[[x] for x in blocks])]:
        prompt = '\n'.join([GLOBAL if name=='A' else PART,files['method.md'],COMMON,LEGEND])
        files[name+'.txt'] = prompt+'\n'+compact(dict(memo=(D/'memo.txt').read_text(),blocks=parts))
    files['appendix.txt'] = '\n附录：各段独立复盘意见，仅为待核查的观点，按时间排序。\n'
    files['manifest.json'] = compact({k: digest(x.encode()) for k,x in files.items()})
    return {k:x.encode() for k,x in files.items()}


def response(folder):
    result = read(folder/'result.json')
    text = (folder/'first_review.txt').read_bytes()
    check(result['success'] and digest(text)==result['text_sha256'] and
          read(folder/'first_response.json')['review']==text.decode(),'Invalid review')
    return text.decode()


def payload(name,files):
    if name=='C':
        return files['A.txt']+files['appendix.txt']+compact([response(OUT/x) for x in LOCAL]).encode()
    return files[name+'.txt']


def main(mode):
    files = frozen()
    if mode=='freeze':
        OUT.mkdir(mode=0o700)
        for k,v in files.items():
            save(OUT/k,v)
    for k,v in files.items():
        check((OUT/k).read_bytes()==v,'Input drift '+k)
    for name in ('A',*LOCAL,'C'):
        folder = OUT/name
        if mode=='freeze' or (mode=='verify' and not folder.exists()):
            continue
        raw = payload(name,files)
        schema = files['schema.json']
        meta = dict(json.loads(files['config.json']),input_sha256=digest(raw),schema_sha256=digest(schema))
        if mode=='send' and not folder.exists():
            folder.mkdir(mode=0o700)
            save(folder/'input.txt',raw)
            save(folder/'request.json',meta)
            print(name,len(raw),flush=True)
            submit(folder,meta,raw,schema)
        check(read(folder/'request.json')==meta and (folder/'input.txt').read_bytes()==raw
              and read(folder/'result.json')['input_sha256']==digest(raw),'Request mismatch')
        response(folder)
        print(name,'sealed',flush=True)


if __name__=='__main__':
    check(sys.argv[1:] in (['freeze'],['verify'],['send']),'Expected freeze, verify or send')
    main(sys.argv[1])
