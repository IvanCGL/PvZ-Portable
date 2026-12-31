"""Read only the two confirmed segments, retaining global and branch-local indices."""
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from continue_milestones import OUT, OFFSET, PARENT, KEY, companion, check, parent
from continuous_archive import archive, verify, timeline
from decision_journal import generate
from objective_evidence import collect, observer, verify as verify_data
from pilot_record import steps, stage_stats
from read_trajectory import verify_bundles
from review_loadouts import collect as playback, render, attach_research
from spatial_history import History
from strategy_memory import StrategyMemory


def read(path):
    return json.loads(path.read_bytes())


def derived(folder):
    path = folder/'game.jsonl'
    with path.open() as stream:
        start = json.loads(next(stream))
    history = History.restore(start['agent_memory']['data']['history'],start['initial'])
    previous = read(PARENT/'ledger.json')[-1]['by_source']
    doc = archive(path,start=start,by_source=previous)
    doc['stages'] = stage_stats(path,limit=4,history=history)
    for k,v in doc.items():
        (folder/(k+'.json')).write_text(json.dumps(v,ensure_ascii=False))
    parts = [(PARENT,OFFSET),(folder,len(doc['ledger']))]
    data = collect(parts)
    return doc,data,parts


def verify_local(path):
    parent()
    for file in [*list((PARENT/'checkpoints'/KEY).iterdir()),companion(PARENT/'checkpoints'/KEY)]:
        check(file.read_bytes()==(OUT/'source'/file.parent.name/file.name).read_bytes(),'Parent drift')
    with TemporaryDirectory() as tmp:
        for base in (OUT/'source',OUT/'checkpoints'):
            for manifest in base.glob('*/manifest.json'):
                shutil.copytree(manifest.parent,Path(tmp)/manifest.parent.name)
        verify_bundles(path,Path(tmp))
    verify(path)
    for _,_,t in steps(path):
        n = t['observation']
        if n['phase']=='seed_selection':
            key, = (m.parent for m in (OUT/'checkpoints').glob('*/manifest.json')
                    if read(m)['boundary']['revision']==n['revision'])
            state = StrategyMemory.restore(read(companion(key))['data'],n)
            check(state.milestones.cursor==n['revision'],'Checkpoint cursor')


def main():
    path = OUT/'game.jsonl'
    verify_local(path)
    doc,data,parts = derived(OUT)
    counts = observer(parts,data)
    checks = verify_data(data)
    print(checks,counts)
    (OUT/'evidence.json').write_text(json.dumps(data,ensure_ascii=False))
    (OUT/'timeline.html').write_text(timeline(doc).replace('046 ·','047E ·'))
    replay(parts)


def replay(parts):
    page = playback(OUT.parent,tuple(('Journal',folder/'game.jsonl') for folder,_ in reversed(parts)))
    for run,(folder,_) in zip(page['runs'],reversed(parts)):
        run['task'] = folder.name[4:].upper()
        run['journal'] = generate(folder/'game.jsonl')
        check(run['journal']['sha256']==run['sha256'],'Journal source mismatch')
        attach_research(dict(runs=[run]),folder/'native.jsonl')
    check([len(x['frames']) for x in page['runs']]==[k+1 for _,k in reversed(parts)],'Frame count')
    (OUT/'review.html').write_text(render(page).replace('<body>', '<body><a href="timeline.html">047E 续段战略时间线</a>'))


if __name__=='__main__':
    main()
