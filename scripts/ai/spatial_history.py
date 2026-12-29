"""Incremental public endpoint evidence. No Observer input, enemy predictions or policy."""
import json
from copy import deepcopy
from functools import lru_cache

from knowledge.integration import compact, size
from spatial_inputs import mechanics

LEGACY = "public-loss-v1"
VERSION = "public-loss-v2"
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
    def __init__(self, version=VERSION):
        if version not in (LEGACY, VERSION):
            raise ValueError("Unknown spatial history version")
        self.version = version
        self.last_working = {}
        self.pending = {}
        self.departures = []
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
        if self.version == VERSION:
            for uid, p in old.items():
                if p.get("working"):
                    self.last_working[uid] = self._point(before, self.steps)
        self.steps += 1
        self.end = self.key(after)
        for r,c in {cell for p in old.values() for cell in positions(p)}:
            self.ticks[r][c] += after["tick"]-before["tick"]
        if self.version == VERSION:
            for uid, record in list(self.pending.items()):
                if uid in new or uid in exclude:
                    del self.pending[uid]
                else:
                    self._observe(uid, record, detached.get(uid), before, after)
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
                if self.version == VERSION:
                    record = dict(id=uid, type=p["type"], cells=positions(p), layer=p["occupied_layer"],
                                  hp=p["hp"], working=self.last_working.get(uid),
                                  last=self._point(before, self.steps-1),
                                  detached=self._point(after, self.steps))
                    self._observe(uid, record, q, before, after)
                    continue
                if q and (q["state"]!="squished" or q["bungee_state"]!="none"):
                    continue
                self.lost.add(uid)
                self.groups.setdefault(key,[[],0,0])[0].append([before["survival_stage"],self.steps,"压" if q else "离"])

        if self.version == VERSION:
            self.last_working = {uid: self._point(after, self.steps) if p.get("working")
                                 else self.last_working[uid] for uid, p in new.items()
                                 if p.get("working") or uid in self.last_working}

    @staticmethod
    def _point(obs, step):
        return dict(step=step, tick=obs["tick"], stage=obs["survival_stage"])

    def _observe(self, uid, record, plant, before, after):
        if plant:
            record["latest"] = dict(self._point(after, self.steps), state=plant["state"],
                                    bungee=plant["bungee_state"], hp=plant["hp"])
            if plant["state"] != "squished" or plant["bungee_state"] != "none":
                self.pending[uid] = record
                return
        self.pending.pop(uid, None)
        self.lost.add(uid)
        code = "压" if plant else "离"
        record.update(confirmed=self._point(after, self.steps), code=code)
        self.departures.append(record)
        group = self.groups.setdefault((record["type"], record["cells"]), [[], 0, 0])
        group[0].append([before["survival_stage"], self.steps, code])

    def export(self):
        return deepcopy(dict(self.full(), version=self.version, steps=self.steps, end=self.end,
                             working=self.last_working, pending=list(self.pending.values()), departures=self.departures))

    @classmethod
    def restore(cls, data, obs):
        from pvz_ai.checkpoints import remap
        data = deepcopy(data)
        h = cls(data["version"])
        old, revision, tick = data["end"]
        h.steps = data["steps"]
        h.end = h.key(obs)
        if (revision, tick) != h.end[1:] or h.version != VERSION:
            raise ValueError("History boundary or version mismatch")
        h.ticks = data["occupied"]
        for kind, cells, losses, count, hp in data["changes"]:
            h.groups[kind, tuple(map(tuple, cells))] = [losses, count, hp]
        live = {p["id"]: p for p in obs["plants"]}
        for uid, point in data["working"].items():
            mapped = remap(uid, old, obs["episode_id"])
            if mapped not in live or point["step"] > h.steps or point["tick"] > tick:
                raise ValueError("Invalid last working reference")
            h.last_working[mapped] = point
        for key, target in (("pending", h.pending), ("departures", h.departures)):
            for item in data[key]:
                uid = remap(item["id"], old, obs["episode_id"])
                record = dict(item, id=uid, cells=tuple(map(tuple, item["cells"])))
                if not item["id"].startswith(old+"-plant-") or uid in h.pending or uid in h.lost:
                    raise ValueError("Invalid or duplicate plant identity")
                if key == "pending":
                    if uid not in live or live[uid]["occupied_layer"] is not None or live[uid]["type"] != item["type"]:
                        raise ValueError("Pending plant does not match checkpoint")
                    target[uid] = record
                else:
                    if uid in live and live[uid]["occupied_layer"] is not None:
                        raise ValueError("Departed plant still occupies a layer")
                    target.append(record)
                    h.lost.add(uid)
        return h

    @staticmethod
    def key(obs):
        return obs["episode_id"],obs["revision"],obs["tick"]

    def full(self):
        return dict(occupied=self.ticks,changes=[[t,sites,*v] for (t,sites),v in self.groups.items()])

    def summary(self, obs):
        if self.end and self.key(obs)!=self.end:
            raise ValueError("Stale evidence")
        groups = sorted(self.groups.items(),key=lambda x:(-len(x[1][0]),-x[1][0][-1][1] if x[1][0] else 0,x[0]))
        info = dict(version=self.version,step=self.steps,tick=obs["tick"],revision=obs["revision"],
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
                      history_receipt=dict(version=history.version,bytes=size(part),omitted=info["omitted"],step=history.steps))
    return result
