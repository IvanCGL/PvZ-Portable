"""Pinned single-generation transfer. Source ranges refer to original UTF-8 bytes."""
import argparse
import re
import subprocess

from experience_transfer import BASIS, CORE, ROOT, compact, digest, paired
from milestones import MEASUREMENT, VERSION, Milestones, UNITS, compare, read_metric, strict_json

FORMAT = 'experience-transfer-v2'
SOURCES = ROOT/'docs/ai/strategy/sources'


def extract(raw, spec):
    if digest(raw) != spec['sha256']:
        raise ValueError('Review digest mismatch')
    parts = []
    previous = 0
    for key in ('chapter', 'declaration'):
        locator = spec[key]
        units = set(locator) - {'sha256'}
        if units not in ({'lines'}, {'bytes'}):
            raise ValueError('Expected exactly one range for '+key)
        lo, hi = locator[next(iter(units))]
        if type(lo) is not int or type(hi) is not int:
            raise ValueError('Invalid range for '+key)
        if 'lines' in units:
            lines = raw.splitlines(keepends=True)
            if not 1 <= lo <= hi <= len(lines):
                raise ValueError('Invalid line range for '+key)
            lo, hi = len(b''.join(lines[:lo-1])), len(b''.join(lines[:hi]))
        if not previous <= lo < hi <= len(raw):
            raise ValueError('Invalid or overlapping range for '+key)
        part = raw[lo:hi]
        if not part.strip() or digest(part) != locator['sha256']:
            raise ValueError('Empty or modified '+key)
        parts.append(part.decode())
        previous = hi
    return tuple(parts)


def validate(text):
    items = strict_json(text)
    if not isinstance(items, list):
        raise ValueError('Expected an array of fresh declarations')
    fields = set(CORE+BASIS)
    for i,g in enumerate(items):
        if (not isinstance(g,dict) or set(g)-{'forecast'} != fields or g['op']!='ADD'
                or any(not isinstance(g[k],str) or not g[k].strip() for k in fields-{'conditions'})):
            raise ValueError(f'Invalid fresh ADD or unsupported fields at index {i}')
        if not isinstance(g['conditions'],list):
            raise ValueError(f'Invalid conditions at index {i}')
        for c in g['conditions']:
            if (not isinstance(c,list) or len(c)!=4 or not isinstance(c[0],str)
                    or c[0] not in UNITS or not isinstance(c[1],dict)
                    or compare(False if UNITS[c[0]]=='bool' else 0,c[2],c[3])['met'] is None):
                raise ValueError(f'Invalid measurement at index {i}: {c!r}')
    # Exercise the real declaration/forecast parser before removing predictions.
    sample = dict(revision=0,tick=0,phase='seed_selection',wave=dict(flags_completed=0),
                  sun=dict(balance=50,pending=0),plants=[],
                  mowers=[],board=dict(terrain=[[0]*9]*6))
    state = Milestones(text,MEASUREMENT)
    state.begin(sample)
    issues = state.current['events'][0]['issues']
    if issues:
        raise ValueError(f'Invalid milestone declaration: {issues}')
    facts = state.metrics.facts(sample)
    # Exercise rate filters even though the actual fresh state has no elapsed time.
    for scope in ('game','cycle'):
        facts[scope].update(income_rate=0,spent_rate=0)
    for g in items:
        for metric,filters,_,_ in g['conditions']:
            if read_metric(metric,filters,facts,MEASUREMENT) is None:
                raise ValueError(f'Unsupported fresh measurement: {metric} {filters}')
    online = [{k:g[k] for k in CORE+BASIS} for g in items]
    panel = Milestones(compact(online),MEASUREMENT).context(sample)
    if panel['omitted']:
        raise ValueError(f"Initial panel would omit {panel['omitted']} goals")
    return items


def load(name):
    if not isinstance(name,str) or not re.fullmatch('[a-z0-9_-]+',name):
        raise ValueError('Invalid source id')
    spec = strict_json((SOURCES/(name+'.json')).read_text(encoding='utf8'))
    if (spec['id'],spec['format'],spec['milestone'],spec['measurement']) != (
            name,FORMAT,VERSION,MEASUREMENT):
        raise ValueError('Incompatible source manifest')
    path = spec['report']
    if not re.fullmatch('[0-9a-f]{40}',spec['commit']) or not (ROOT/path).resolve().is_relative_to(ROOT/'docs'):
        raise ValueError('Invalid source commit or path')
    raw = subprocess.check_output(['git','show',spec['commit']+':'+path],cwd=ROOT)
    if (ROOT/path).read_bytes()!=raw:
        raise ValueError('Working copy differs from source commit')
    memo, tail = extract(raw,spec)
    items = validate(tail)
    opts, profile = paired(memo,items)
    profile.update(experience_transfer=FORMAT,source_id=name,review_sha256=spec["sha256"],
                   source_manifest_sha256=digest(compact(spec).encode()))
    return spec,tail,items,(opts,profile)


def transfer_config(name):
    return load(name)[-1]


def archive(name,folder):
    spec,tail,items,(opts,profile) = load(name)
    files = {'chapter.txt':profile['initial_strategy_memo'],'declaration.txt':tail,
             'initial.json':opts['initial'],'source.json':compact(spec),
             'forecasts.json':compact({g['id']:g['forecast'] for g in items if 'forecast' in g}),
             'config.json':compact(dict(milestone=opts,formation_review=profile))}
    files['manifest.json'] = compact({k:digest(v.encode()) for k,v in files.items()})
    folder.mkdir(parents=True,mode=0o700)
    for k,v in files.items():
        (folder/k).write_bytes(v.encode())


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source',required=True)
    parser.add_argument('--output',required=True)
    args = parser.parse_args()
    if not re.fullmatch('[a-z0-9_-]+',args.output):
        parser.error('Expected a new directory name under logs/')
    output = ROOT/'logs'/args.output
    if output.exists():
        parser.error('Output already exists')
    archive(args.source,output/'source')
