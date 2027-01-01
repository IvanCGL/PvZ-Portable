"""Reconstruct the two confirmed segments, without running the engine or model."""
from collections import Counter
import json

from continuation_evidence import (archive, collect, observer, read, verify, verify_data)
from experience_archive import stages
from experience_continuation import OUT, OFFSET, SOURCE, PARENT, parent, companion, check
from pvz_ai.checkpoints import read_bundle
from survival_archive import observations, replay, write


def main():
    parent()
    path = OUT/'game.jsonl'
    result = read(OUT/'summary.jsonl')
    with path.open() as stream:
        start = json.loads(next(stream))
    check(start['memory_status']=='FULL' and start['resumed_from']['id']==SOURCE.name,'Resume')
    for p in [*SOURCE.iterdir(),companion(SOURCE)]:
        check(p.read_bytes()==(OUT/'source'/p.parent.name/p.name).read_bytes(),'Source drift')
    for manifest in (OUT/'checkpoints').glob('*/manifest.json'):
        read_bundle(manifest.parent,read(manifest)['compat'])
    verify(path)
    n = observations(path,OFFSET)
    check(n['revision']==OFFSET+result['steps'],'Trajectory gap')
    doc = archive(path,start=start,by_source=read(PARENT/'ledger.json')[-1]['by_source'])
    doc['stages'] = stages(OUT,result['steps'])
    for k,v in doc.items():
        write(k+'.json',v,OUT)
    parts = [(PARENT,OFFSET),(OUT,result['steps'])]
    replay(parts,OUT,'048C')
    data = collect(parts)
    counts = observer(parts,data)
    report = verify_data(data)
    write('evidence.json',data,OUT)
    usage = Counter()
    with (OUT/'transport.jsonl').open() as stream:
        for line in stream:
            usage.update(json.loads(line).get('usage') or {})
    write('checks.json',dict(report=report,observer=counts,usage=usage),OUT)


if __name__=='__main__':
    main()
