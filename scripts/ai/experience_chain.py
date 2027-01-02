"""Reconstruct the two confirmed segments, without running the engine or model."""
from collections import Counter
import argparse
import json

from continuation_evidence import (archive, collect, observer, read, verify, verify_data)
from experience_archive import stages
from experience_continuation import LEGACY, THIRD, parent, companion, check
from pvz_ai.checkpoints import read_bundle
from survival_archive import observations, replay, write


def main(handoff=LEGACY):
    parent(handoff)
    out, offset = handoff.output, handoff.offset
    source, previous = handoff.source, handoff.folder
    path = out/'game.jsonl'
    result = read(out/'summary.jsonl')
    with path.open() as stream:
        start = json.loads(next(stream))
    check(start['memory_status']=='FULL' and start['resumed_from']['id']==source.name,'Resume')
    for p in [*source.iterdir(),companion(source)]:
        check(p.read_bytes()==(out/'source'/p.parent.name/p.name).read_bytes(),'Source drift')
    for manifest in (out/'checkpoints').glob('*/manifest.json'):
        read_bundle(manifest.parent,read(manifest)['compat'])
    verify(path)
    n = observations(path,offset)
    check(n['revision']==offset+result['steps'],'Trajectory gap')
    doc = archive(path,start=start,by_source=read(previous/'ledger.json')[-1]['by_source'])
    doc['stages'] = stages(out,result['steps'])
    for k,v in doc.items():
        write(k+'.json',v,out)
    parts = [(previous,offset),(out,result['steps'])]
    replay(parts,out,out.name.removeprefix('task').upper())
    data = collect(parts)
    counts = observer(parts,data)
    report = verify_data(data)
    write('evidence.json',data,out)
    usage = Counter()
    with (out/'transport.jsonl').open() as stream:
        for line in stream:
            usage.update(json.loads(line).get('usage') or {})
    write('checks.json',dict(report=report,observer=counts,usage=usage),out)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--task',choices=('048c','049c'),default='048c')
    main(THIRD if parser.parse_args().task=='049c' else LEGACY)
