"""Read-only D/E/G chain reconstruction after the G engine has stopped."""
from collections import Counter
import json

from continuation_evidence import (History, archive, attach_research, collect, generate,
                                   observer, playback, read, render, stage_stats, timeline,
                                   verify, verify_data)
from pilot_record import steps
from survival_milestones import OFFSET, OUT, SOURCE, check, companion, parent, previous
from strategy_memory import StrategyMemory


def write(name, obj, folder=OUT):
    (folder/name).write_text(json.dumps(obj,ensure_ascii=False))


def observations(path, offset=OFFSET):
    folder = path.parent
    boards, samples = {}, []
    for call,d,t in steps(path):
        o,n = d['before'],t['observation']
        i = n['revision']
        check(i==offset+t['index']==call['journal_validation']['step'],'global step')
        if o['phase']=='seed_selection':
            boards[o['revision']] = o
        if n['phase']=='seed_selection':
            bundle, = (p.parent for p in (folder/'checkpoints').glob('*/manifest.json')
                       if read(p)['boundary']['revision']==i)
            state = StrategyMemory.restore(read(companion(bundle))['data'],n)
            check(state.milestones.cursor==len(state.ledger.rows)==i,'checkpoint continuity')
        ready = {a['target_id'] for a in d['legal_actions'] if a['type']=='fire_cob'}
        legal = Counter(a['slot'] for a in d['legal_actions'] if a['type']=='plant')
        samples.append(dict(step=i,phase=o['phase'],tick=o['tick'],end=n['tick'],sun=o['sun'],
                            cobs=[[x['id'],x['state'],x['id'] in ready] for x in o['plants']
                                  if x['type']=='cob_cannon'],
                            cards=[[p['imitates'] or p['seed'],p['cooldown_ticks'],p['cost_sun'],
                                    legal[p['slot']]] for p in o['seed_packets']],
                            cars=[m['row'] for m in o['mowers'] if m['state']=='available'],
                            hostile=[[z['type'],z['row'],z['body_col'],z['state'],z['eating'],z['id']]
                                     for z in o['zombies'] if z['side']=='hostile' and z['health']['body']>0]))
    boards[i] = n
    write('boards.json',boards,folder)
    write('action_windows.json',samples,folder)
    return n


def replay(parts, destination=OUT, label="047G"):
    page = playback(destination.parent,tuple(('Journal',folder/'game.jsonl') for folder,_ in reversed(parts)))
    combined = dict(ledger=[],reviews=[])
    for folder,count in parts:
        offset = len(combined['ledger'])
        for k in combined:
            rows = read(folder/(k+'.json'))
            combined[k].extend(dict(x,step=x['step']+offset) for x in rows)
        check(len(combined['ledger'])==offset+count,'timeline gap')
    (destination/'timeline.html').write_text(timeline(combined).replace('046 ·',label+' ·'))
    for run,(folder,count) in zip(page['runs'],reversed(parts)):
        with (folder/'game.jsonl').open() as f:
            base = json.loads(next(f))['initial']['revision']
        run['task'] = folder.name[4:].upper()+' (+'+str(base)+')'
        run['journal'] = generate(folder/'game.jsonl')
        check(run['journal']['sha256']==run['sha256'] and len(run['frames'])==count+1,'frame mismatch')
        attach_research(dict(runs=[run]),folder/'native.jsonl')
    (destination/'review.html').write_text(render(page).replace('<body>',
        '<body><a href="timeline.html">全局战略时间线</a> · 全局步 = 本段步 + 括号内偏移'))


def main():
    parent()
    path = OUT/'game.jsonl'
    result = read(OUT/'summary.jsonl')
    with path.open() as f:
        start = json.loads(next(f))
    check(start['memory_status']=='FULL' and start['resumed_from']['id']==SOURCE.name,'resume')
    for p in [*SOURCE.iterdir(),companion(SOURCE)]:
        check(p.read_bytes()==(OUT/'source'/p.parent.name/p.name).read_bytes(),'source drift')
    verify(path)
    n = observations(path)
    check(n['revision']==OFFSET+result['steps'],'trajectory gap')
    history = History.restore(start['agent_memory']['data']['history'],start['initial'])
    doc = archive(path,start=start,by_source=read(previous.OUT/'ledger.json')[-1]['by_source'])
    doc['stages'] = stage_stats(path,limit=result['steps'],history=history)
    for k,v in doc.items():
        write(k+'.json',v)
    parts = [(previous.PARENT,previous.OFFSET),(previous.OUT,OFFSET-previous.OFFSET),(OUT,result['steps'])]
    replay(parts)
    data = collect(parts)
    counts = observer(parts,data)
    print(verify_data(data),counts)
    write('evidence.json',data)


if __name__=='__main__':
    main()
