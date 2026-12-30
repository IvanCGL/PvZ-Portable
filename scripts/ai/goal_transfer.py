"""Single fresh run. Only explicitly allowed declaration fields cross the boundary."""
import json
import sys

from milestone_pilot import OUT as BASE, config, check, digest, save, compact, live, export
from milestones import MEASUREMENT, VERSION, guidance

SOURCE = BASE.parent/'task047c'
OUT = BASE.parent/'task047d'
FIELDS = ('op','id','topic','description','conditions')


def transfer_config():
    raw = (SOURCE/'candidate.txt').read_bytes()
    text = (SOURCE/'first_review.txt').read_bytes()
    check(digest(text)=='28a21fce5bdf1315d74adddef34f11464635ebaafbeb9829970f094e3465887e'
          and digest(raw)=='eecdfcbad2ad918375635bca8261722274de16585add3c7ac72648796d715422'
          and text.split('## 重新开始的周期声明\n'.encode())[-1]==raw,'Candidate provenance')
    check(digest((BASE/'selection/first_review.txt').read_bytes())==
          '8aad284c0c38171f08deda07f87cf00d9cc34b557c1d32544a09397782bb24b0','Strategy provenance')
    _,profile = config(BASE/'selection')
    goals = [{k:op[k] for k in FIELDS} for op in json.loads(raw)]
    check(len(goals)==len({g['id'] for g in goals})==3 and all(g['op']=='ADD' for g in goals)
          and sum(len(g['conditions']) for g in goals)==5,'Goal projection mismatch')
    return dict(format=VERSION,measurement=MEASUREMENT,initial=compact(goals)),profile,raw


def verify_request(inputs,obs,opts,profile):
    p = json.loads(inputs['prompt'])
    panel = p['milestones']
    check(obs['sun']['balance']==50 and p['initial_strategy_memo']==profile['initial_strategy_memo']
          and guidance(MEASUREMENT) in inputs['instructions'] and not panel['omitted']
          and len(panel['active'])==3 and not p.get('prior_plan') and not p.get('previous_stage'),
          'Unexpected initial context')
    for a,g in zip(panel['active'],sorted(json.loads(opts['initial']),key=lambda g:g['id'])):
        check(a==dict({k:g[k] for k in FIELDS if k!='op'},version=1,current=a['current'],prediction=None)
              and len(a['current'])==len(g['conditions']) and None not in a['current'],'Incomplete transfer')


def prepare():
    opts,profile,raw = transfer_config()
    OUT.mkdir(mode=0o700)
    save(OUT/'source.txt',raw)
    save(OUT/'inherited.json',opts['initial'].encode())
    save(OUT/'memo.txt',profile['initial_strategy_memo'].encode())
    save(OUT/'transfer.json',dict(fields=FIELDS,source=digest(raw),memo=profile['memo_sha256'],
         inherited=digest(opts['initial'].encode()),measurement=MEASUREMENT))
    return OUT,opts,profile


if __name__=='__main__':
    if sys.argv[1:]==['live']:
        raise SystemExit(live(transfer=True))
    if sys.argv[1:]==['export']:
        export(OUT/'game.jsonl',OUT/'milestones.json')
    else:
        raise SystemExit('Expected live or export')
