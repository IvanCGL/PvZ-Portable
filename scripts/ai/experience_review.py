"""One direct review of the sealed B/C episode, without loading a game."""
import json

from episode_review import MEASUREMENT, ROOT, check, digest, main, package, project_chain, read
from experience_transfer import verify_selection

B, C, OUT = (ROOT/name for name in ('task048b','task048c','task048c_r'))
PIN = {
    B/'game.jsonl':'26b3dc9891059f47805199335a485a49c9c5e5602e81a97094e6155ce0a8e44e',
    C/'game.jsonl':'76a4d9c233b2446b4bc9299640c3ffab4c8dad3235a2a080b547cc3e7702dd43',
    C/'milestones.json':'5224e9254118342008e98152ab197643bd31d507ec0213de2471052eadeef431',
    C/'evidence.json':'af4965e6962abca6110db1ef6e8fd813512ba596c76a53db772487fb19403a55',
}


def header(folder,run):
    with (folder/'game.jsonl').open() as stream:
        h = json.loads(next(stream))
        call = next(x for x in map(json.loads,stream) if x['kind']=='model_call')
    check(h['run_id']==run and call['input']==read(folder/'first_input.json'),'First request')
    verify_selection(h['config'],call['input'],h['initial'])
    return h,json.loads(call['input']['prompt'])


def encode(blocks):
    """Dictionary-code recurring categorical fields without dropping samples."""
    enemies, plants = [], []

    def index(items, value):
        if value not in items:
            items.append(value)
        return items.index(value)

    def board(rows):
        for row in rows:
            row[1:6] = [index(plants,[row[1],row[4],row[5]]),row[2],row[3]]

    for b in blocks:
        board(b['entry']['board'])
        for s in b['stages']:
            board(s['board'])
            for wave in s['waves']:
                for z in wave[-1]:
                    z[:] = [index(enemies,[z[0],z[-1]]),*z[1:-1]]
            for z in s['states']:
                z[3:] = [index(enemies,z[3:])]
        if 'lastAction' in b:
            for key in ('before','after'):
                board(b['lastAction'][key]['board'])
    return dict(legend='下列字典下标均从0起。waves样本压缩为[敌码,步,行,列]，states为[步,行,列,敌码]。敌码查enemies[种类,状态]。所有board压缩为[购买步,植物码,行,列,HP,工作标志]，植物码查plants[类型,层,宽]。initial_goal_basis为首次请求中对应目标依据。',
                enemies=enemies, plants=plants)


def prepare():
    sources = dict(PIN)
    for folder in (B,C):
        for name in ('native.jsonl','first_input.json','milestones.json'):
            sources.setdefault(folder/name,digest((folder/name).read_bytes()))
    for path,h in PIN.items():
        check(digest(path.read_bytes())==h,'Source drift '+str(path))
    b,p = header(B,'3019da0e59794b9cb07d1480928e524a')
    c,_ = header(C,'cabcfb7cfcc547d7bf59f83183be374c')
    resume = c['resumed_from']
    check(c['memory_status']=='FULL' and resume['manifest']['run_id']==b['run_id']
          and resume['id']=='d6ae88920dbf14efb5ad622b194db8ec2f04e69ec0f7ed2736c1d05fdb4eab50'
          and c['initial']['revision']==1031 and c['initial']['tick']==119007,'Boundary')
    for key in set(b['config'])|set(c['config']):
        if key not in ('max_calls','transport_v1'):
            check(b['config'][key]==c['config'][key],'Changed '+key)
    ms = read(C/'milestones.json')
    cycles = ms['closed']+[ms['partial']]
    check(ms['measurement']==MEASUREMENT and ms['closed'][:2]==read(B/'milestones.json')['closed']
          and [(v['start'],v['end'],v['status']) for v in cycles]==
          [(i,i+4,'complete' if i<20 else 'lost') for i in range(0,24,4)],'Cycle continuity')
    check(json.loads(cycles[0]['events'][0]['raw'])==json.loads(b['config']['milestone']['initial']),
          'Inherited declaration')
    blocks = project_chain(read(C/'evidence.json'),cycles,(B,C),2723,extended=True)
    ranges = [[1,660],[661,1031],[1032,1431],[1432,1949],[1950,2551],[2552,2723]]
    check([v['steps'] for v in blocks]==ranges and all(len(v['actions'])==hi-lo+1
          for v,(lo,hi) in zip(blocks,ranges)),'Incomplete coverage')
    end = blocks[-1]['lastAction']['after']
    check(end['tick']==306301 and end['flags']==20 and end['terminal']==dict(done=True,outcome='lost'),
          'Invalid terminal')
    return package(dict(memo=p['initial_strategy_memo'],initial_goal_basis=p['initial_goal_basis'],
                        codes=encode(blocks),blocks=blocks),sources)


if __name__=='__main__':
    main(prepare,OUT,B)
