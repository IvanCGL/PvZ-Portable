"""Task 046D adapter. Rebuild and compare the frozen batch before one offline review."""
import argparse
import json

from strategic_discovery import ROOT, SCHEMA, check, cli, compact, digest, save, submit
from objective_evidence import collect, observer, verify, projection, LEGEND

BASE = ROOT/'task046c/economy'
OUT = ROOT/'task046d'
PARTS = [(ROOT/('task046'+s),n) for s,n in zip(['','a','a-r','a-r2'],[666,1025,1390,365])]
SOURCE = '16c343bc834fb21d413452a72ea5d5aa34ef752392e887a5915d818d93f87ba0'


def prepare():
    raw = (BASE/'input.txt').read_bytes()
    prompt, facts = raw.rsplit(b'\n',1)
    schema = compact(SCHEMA).encode()
    check(digest(raw)==SOURCE and prompt==(BASE/'prompt.txt').read_bytes()
          and schema==(BASE/'schema.json').read_bytes(), 'C-E mismatch')
    meta = json.loads((BASE/'request.json').read_bytes())
    check(meta==dict(task='review',model=cli.MODEL,reasoning_effort=cli.EFFORT,timeout_seconds=300,
                     max_requests=1,application_retries=0,input_sha256=SOURCE,schema_sha256=digest(schema)), 'config')
    data = collect(PARTS)
    events = observer(PARTS,data)
    v = verify(data)
    check((v['steps'],v['selections'],v['flags'],v['outcome']['outcome'],v['cars'])==(3446,12,23,'lost',1),
          'history')
    ledger = data['resource_statistics']['ledger']
    check((data['decisions'][0]['cash']['balance'],v['total']['income'],v['total']['spent'],
           ledger[-1]['available'])==(50,47475,47525,0), 'cash')
    extra = projection(data)
    suffix = (LEGEND+'\n'+compact(extra)).encode()
    payload = raw+b'\n'+suffix
    meta['input_sha256'] = digest(payload)
    coverage = dict(observer=events, cells=len(extra['cells']), versions=len(extra['versions']),
                    slots=sum(map(len,extra['slots'])), life=len(extra['life']),
                    unavailable=['per-plant income','complete generation and expiry','continuous legality',
                                 'universal combat attribution','free-text goal completion'])
    files = {name+'.json':obj for name,obj in data.items()}
    files.update({'verification.json':v,'coverage.json':coverage,'evidence_projection.json':extra,
                  'legend.txt':LEGEND.encode(),'prompt.txt':prompt,'input.txt':payload,'schema.json':schema,
                  'original.json':facts,'request.json':meta})
    return {k:x if isinstance(x,bytes) else compact(x).encode() for k,x in files.items()}


def run(mode):
    files = prepare()
    if mode=='freeze':
        OUT.mkdir()
    manifest = dict(source='task046c/economy/input.txt', source_sha256=SOURCE,
                    strategy_sha256=digest(json.loads(files['original.json'])['initialStrategy'].encode()),
                    version='objective-evidence-v1', method='retrospective-v2 + domain-review-v1',
                    segments=[[p.name,n] for p,n in PARTS],
                    sha256={name:digest(content) for name,content in files.items()})
    files['manifest.json'] = compact(manifest).encode()
    for name,content in files.items():
        if mode=='freeze':
            save(OUT/name,content)
        check((OUT/name).read_bytes()==content,'Archive mismatch '+name)
    print(len(files['input.txt']),digest(files['input.txt']),flush=True)
    if mode=='send':
        submit(OUT,json.loads(files['request.json']),files['input.txt'],files['schema.json'])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('freeze','verify','send'))
    run(parser.parse_args().mode)
