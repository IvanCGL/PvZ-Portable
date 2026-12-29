"""Incremental public endpoint evidence. No Observer input, enemy predictions or policy."""
import json
from functools import lru_cache

from knowledge.integration import compact, size
from spatial_inputs import mechanics

VERSION = "public-loss-v1"
LIMIT = 3072
RANGE = "pool-melon-v1"
SPLASH = ("普通西瓜与冰西瓜溅射仅落点同行及邻行（行差≤1），还须横向框重叠≥0且伤害类别适用。"
          "冰西瓜减速受目标状态和免疫限制。")
NOTE = ("本段运行公开累计。occupied逐行列任一层占用约ticks，按区间起点。changes每项为"
        "[种名,占格,[离场总数,最近若干[零基阶段,确认步,压扁或其他离场]],存续降血区间数,降血合计]。"
        "多格按实体计，排除铲除、升级消耗、一次性或变形类离场。来源未知，端点可漏记，无记录不证明安全。")
TRANSIENT = set(("cherry_bomb potato_mine squash doom_shroom jalapeno ice_shroom "
                 "tangle_kelp coffee_bean hypno_shroom blover grave_buster imitater").split())


@lru_cache(maxsize=1)
def prerequisites():
    return {k:v[1] for k,v in mechanics()["plants"].items()}


def occupied(obs):
    return {p["id"]:p for p in obs["plants"] if p["occupied_layer"] is not None}


def positions(p):
    return tuple((p["row"],p["col"]+d) for d in range(p["width"]))


class History:
    def __init__(self):
        self.steps = 0
        self.end = None
        self.ticks = [[0]*9 for _ in range(6)]
        self.groups = {}
        self.lost = set()

    def confirm(self, before, step):
        after = step["observation"]
        if (before["episode_id"] != after["episode_id"] or after["revision"] != before["revision"]+1
                or self.end and self.end != self.key(before)):
            raise ValueError("Nonconsecutive public endpoints")
        old, new = occupied(before), occupied(after)
        detached = {p["id"]:p for p in after["plants"] if p["occupied_layer"] is None}
        exclude = set()
        for event in step["events"]:
            if event["type"] == "shoveled":
                exclude.add(event["target_id"])
            if event["type"] == "planted":
                t = event.get("imitates") or event["seed"]
                need = prerequisites().get(t)
                if need:
                    exclude.update(uid for uid,p in old.items() if p["type"] == need and
                                   p["row"] == event["row"] and
                                   p["col"]-event["col"] in range(2 if t=="cob_cannon" else 1))
        self.steps += 1
        self.end = self.key(after)
        for r,c in {cell for p in old.values() for cell in positions(p)}:
            self.ticks[r][c] += after["tick"]-before["tick"]
        for uid,p in sorted(old.items(),key=lambda pair:(pair[1]["row"],pair[1]["col"],pair[1]["type"])):
            key = p["type"],positions(p)
            if uid in new:
                hp = p["hp"]-new[uid]["hp"]
                if hp > 0:
                    group = self.groups.setdefault(key,[[],0,0])
                    group[1] += 1
                    group[2] += hp
            elif uid not in exclude and uid not in self.lost and p["type"] not in TRANSIENT:
                q = detached.get(uid)
                if q and (q["state"]!="squished" or q["bungee_state"]!="none"):
                    continue
                self.lost.add(uid)
                self.groups.setdefault(key,[[],0,0])[0].append([before["survival_stage"],self.steps,"压" if q else "离"])

    @staticmethod
    def key(obs):
        return obs["episode_id"],obs["revision"],obs["tick"]

    def full(self):
        return dict(occupied=self.ticks,changes=[[t,sites,*v] for (t,sites),v in self.groups.items()])

    def summary(self, obs):
        if self.end and self.key(obs)!=self.end:
            raise ValueError("Stale evidence")
        groups = sorted(self.groups.items(),key=lambda x:(-len(x[1][0]),-x[1][0][-1][1] if x[1][0] else 0,x[0]))
        info = dict(version=VERSION,step=self.steps,tick=obs["tick"],revision=obs["revision"],
                    note=NOTE,occupied=self.ticks,changes=[],omitted=len(groups))
        for (t,sites),(losses,count,hp) in groups:
            info["changes"].append([t,sites,[len(losses),losses[-4:]],count,hp])
            info["omitted"] -= 1
            if size(fragment(info)) > LIMIT:
                info["changes"].pop()
                info["omitted"] += 1
                break
        return info


def fragment(info):
    return ',\n"spatial_history":'+compact(info)


def augment(inputs, config, obs, history):
    result = dict(inputs)
    if "melon_range" in config:
        rules = json.loads(inputs["prompt"])["plant_rules"]
        if {"winter_melon","melon_pult"} & rules.keys():
            result.update(melon_range=RANGE,instructions=SPLASH+"\n"+inputs["instructions"])
    if history and history.steps and obs["phase"]=="seed_selection":
        info = history.summary(obs)
        part = fragment(info)
        result.update(prompt=result["prompt"][:-2]+part+"\n}",
                      history_receipt=dict(version=VERSION,bytes=size(part),omitted=info["omitted"],step=history.steps))
    return result
