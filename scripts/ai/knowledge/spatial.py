"""Planning-only variants of frozen facts. Ordinary combat and review stay unchanged."""
from .integration import assemble, size

VERSION = "planning-space-v1"


def configure(profile, kb):
    rows = kb.entries["spawn.rows"]
    values = rows["values"]
    land = ",".join(map(str, values["land_rows"]))
    water = ",".join(map(str, values["water_rows"]))
    giant = kb.entries["spawn.giant"]["values"]
    sources = ["spawn.rows", "spawn.giant", "movement.throw", "movement.imp", "movement.digger"]
    if (any(kb.entries[k]["status"] != "verified" for k in sources)
            or "同排生成" not in kb.entries["movement.throw"]["effect"]
            or "装填动画" not in kb.entries["timing.cob"]["facet"]["confirmed"]):
        raise ValueError("Recheck spatial sources")
    facts = {
        "spawn.rows": (f"列0..8，陆行{land}，水行{water}。常规选行：矿工、普通巨人及红眼巨人、冰车、投篮车仅陆，"
                       f"潜水、海豚仅水。巨人常规抽波须可选且点数够，红眼至少{giant['redeye_min_flags']}旗。巨人抛小鬼时同排生成。"
                       "常规限制不推断特殊生成、换行或攻击范围。"),
        "spawn.pool": profile["variants"]["spawn.pool"]["Strategic"],
        "timing.cob": "炮arming倒数归零才进入loading，装填动画完成才ready，以合法发射为准。"
    }
    # Short forms only when the existing selector already requested the rule.
    short = {
        "economy.payment": "可付balance+pending，未点不计。扣balance可暂负，点击在途只计一次，入账封顶。",
        "spawn.roster": "首段普通/路障/铁桶，旗波另有旗手，后段随机补充，常规蹦极限旗波。泳池展示加鸭圈，预告非未来列表。",
        "timing.mine": "地雷1500有效倒数后升起，动画结束才武装。",
        "attack.ball": "投篮车x≤650有弹有目标时投，发射复查同排在地非刺且落后车≥100的最左列。实际取同行横交>8首候选，按覆盖/主/甲/底选层，无伞扣75。",
        "interaction.umbrella": "在地活伞行列差各≤1，篮球按碰撞实体原点（炮左格）查，未触发启动计5步，反射态消球。蹦极按准星查伞返回。覆盖仅几何。",
        "economy.break_even": "新向日葵50，连续更新全拾无截顶忽略延迟底座，第二枚2650..3750回本，第三枚5000..6250净25。",
        "economy.production": "新株首产300..1250，以后2350..2500有效生产更新，单25双2×25，未收不计，无倒数观察。",
        "timing.packet": "重充=阈值+1，首段分类延迟，后段免初延可续进度，模仿者按自身进度及目标。看on_install_ticks及当前冷却。",
        "economy.shovel": "铲除免费不退款，铲香蒲仍有南瓜则补睡莲。",
        "movement.imp": "小鬼飞行每步x−3，落地动画完才普通行走，飞行及落地中不普通啃食。",
        "movement.throw": "敌巨人有头未定身携鬼可行动，本体血<半且精灵x_px>400才投。动画0.74尝试释放，起点X−133高88，D=max(40,X−360)，原D>140减随机0..100。",
    }
    for name in short.keys() | facts.keys():
        rule = kb.entries[name]
        if rule["status"] != "verified" and not rule.get("facet", {}).get("confirmed"):
            raise ValueError(f"Missing verified basis for {name}")
    profile["spatial"] = dict(version=VERSION, facts=facts, short=short, row_sources=sources)


def planning_input(inputs, profile):
    """Reassemble a recorded decision request for explicit major planning, never double inject."""
    old = inputs["mechanics"]
    prompt = inputs["prompt"]
    if not prompt.endswith(old["fragment"]+"\n}") or "spatial" not in profile:
        raise ValueError("Missing original receipt or spatial profile")
    base = prompt[:-2-len(old["fragment"])] + "\n}"
    contexts = [dict(c, major=True) for c in old["contexts"]]
    receipt = assemble(profile, contexts, size(inputs["instructions"]+"\n\n"+base),
                       "formation_input_version" in inputs)
    return dict(inputs, mechanics=receipt, prompt=base[:-2]+receipt["fragment"]+"\n}")
