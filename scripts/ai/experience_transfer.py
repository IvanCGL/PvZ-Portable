"""Explicit fresh-run configuration. No backend, gameplay or previous runtime state."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from formation_review import make_profile
from knowledge.integration import compact
from milestones import MEASUREMENT, VERSION

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'logs/task048a'
FORMAT = 'experience-transfer-v1'
COMMIT = 'd686fa14a91df1aa4cb1b22bbca2186b7665b0cc'
SHA = '4feb4fd17d8fa5430d481c60ed335c70472282c7b95504f66d54881c622602a0'
REPORT = 'docs/reports/TASK_047G_R_MODEL_REVIEW.md'
LOCAL = ROOT/'logs/task047g_r/first_review.txt'
START = '## 下一局的发展顺序与验证条件'
END = '## 重新开始的周期声明'
CORE = ('op','id','topic','description','conditions')
BASIS = ('reason','news','relation','tradeoff','rethink')
NOTICE = """以下内容来自你在此前一次完整游戏结束后自主形成的复盘及下一局计划。
这些内容包含历史经验、发展设想及尚待验证的判断。
你可以根据本局实际观测自主决定是否沿用、修改、替换或放弃其中的内容。
历史记录中的状态与事件属于此前对局。
本局已经确认的战略调整和实际观测应当得到保留。"""


def digest(raw):
    return sha256(raw).hexdigest()


def source():
    archived = (ROOT/REPORT).read_bytes()
    raw = LOCAL.read_bytes() if LOCAL.exists() else archived
    if raw != archived or digest(raw) != SHA:
        raise ValueError('047G-R original and archive must match the pinned review')
    return raw


def extract(raw):
    if digest(raw) != SHA:
        raise ValueError('Unverified experience source')
    lines = raw.decode().splitlines(keepends=True)
    start = lines.index(START+'\n')+1
    end = lines.index(END+'\n')
    memo = ''.join(lines[start:end])
    tail = ''.join(lines[end+1:])
    items = json.loads(tail)
    if not memo.strip() or len(items)!=4 or len({g['id'] for g in items})!=4 or any(
            set(g)!=set(CORE+BASIS+('forecast',)) or g['op']!='ADD'
            or len(g['conditions'])!=len(g['forecast']['values']) for g in items):
        raise ValueError('Unexpected chapter or goal fields')
    return memo,tail,items,dict(chapter=[start+1,end],declaration=[end+2,len(lines)])


def transfer_config():
    """Use the returned milestone options and formation profile together, once per fresh run."""
    memo,_,items,_ = extract(source())
    return paired(memo,items)


def paired(memo,items):
    goals = [{k:g[k] for k in CORE+BASIS} for g in items]
    basis = {g['id']:{k:g[k] for k in BASIS} for g in goals}
    profile = make_profile()
    guide = profile['guide'].replace('只在原有四个计划字段中','在四个计划字段中')+'\n'+NOTICE
    profile.update(guide=guide,guide_sha256=digest(guide.encode()),
                   initial_strategy_memo=memo,memo_sha256=digest(memo.encode()),
                   experience_transfer=FORMAT,initial_goal_basis=basis)
    return dict(format=VERSION,measurement=MEASUREMENT,initial=compact(goals)),profile


def verify_selection(config, inputs, observation):
    profile = config.get('formation_review') or {}
    if profile.get('experience_transfer') == FORMAT:
        opts, profile = transfer_config()
    else:
        from experience_source import transfer_config as from_source
        opts, profile = from_source(profile.get('source_id'))
    p = json.loads(inputs['prompt'])
    if (config.get('milestone') != opts or config.get('formation_review') != profile
            or config.get('action_experience') or 'action_experience' in p
            or p.get('initial_strategy_memo') != profile['initial_strategy_memo']
            or NOTICE not in inputs['instructions'] or 'milestones' not in p):
        raise ValueError('Missing or mixed experience transfer configuration')
    if observation['revision']:
        if 'initial_goal_basis' in p:
            raise ValueError('Repeated initial basis')
        return
    panel = p['milestones']
    initial = sorted(json.loads(opts['initial']),key=lambda g:g['id'])
    if (p.get('initial_goal_basis') != profile['initial_goal_basis']
            or any(p.get(k) for k in ('previous_stage','prior_plan','strategy_memory'))
            or panel['flags'] != [0,4] or panel['omitted'] or len(panel['active']) != len(initial)):
        raise ValueError('Incomplete or non-fresh experience transfer')
    for item, goal in zip(panel['active'],initial):
        if item != dict({k:goal[k] for k in CORE if k!='op'},version=1,
                        prediction=None,current=item['current']):
            raise ValueError('Changed goal or imported forecast')


def archive(folder):
    raw = source()
    for path in (REPORT,'docs/reports/TASK_047G_R_EXECUTION.md'):
        original = subprocess.check_output(['git','show',COMMIT+':'+path],cwd=ROOT)
        matches = original == raw if path == REPORT else ('|first_review.txt| `'+SHA+'` |').encode() in original
        if not matches:
            raise ValueError('Source commit or execution receipt mismatch')
    memo,tail,items,lines = extract(raw)
    opts,profile = transfer_config()
    files = {'chapter.txt':memo,'declaration.txt':tail,'initial.json':opts['initial'],
             'forecasts.json':compact({g['id']:g['forecast'] for g in items}),
             'config.json':compact(dict(milestone=opts,formation_review=profile))}
    manifest = dict(experiment='048A',format=FORMAT,source='047G-R',commit=COMMIT,
                    sha256=SHA,lines=lines,between=[START,END],online=CORE+BASIS,
                    measurement=MEASUREMENT,files={k:digest(v.encode()) for k,v in files.items()})
    files['manifest.json'] = compact(manifest)
    folder.mkdir(parents=True)
    for name,value in files.items():
        (folder/name).write_bytes(value.encode())


if __name__=='__main__':
    archive(OUT/'source')
