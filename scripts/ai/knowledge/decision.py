"""Decision contexts for public observations only. No action predictions."""
from collections import Counter

from .integration import compact, context, size

CLASSIFICATION = "decision-context-v1"
SELECTOR = "public-opportunities-v1"
ASSEMBLER = "pool-assembly-v2"
# Trigger, Strategic / Planning / Tactical / Analytical ranks. Lower first.
# None excludes the context. Analytical uses the same public trigger over the window.
RULES = {
    "economy.production": ("income", 2, 3, None, 6),
    "economy.enabled": ("production_change", None, 7, 6, 4),
    "economy.growth": ("sun_shroom", None, 6, None, 6),
    "economy.sky": ("opening", 9, None, None, 9),
    "economy.payment": ("payment", None, 7, 8, 6),
    "economy.break_even": ("income", 1, 3, None, 5),
    "economy.price": ("upgrade", 4, 2, None, 4),
    "economy.shovel": ("space", 3, 3, 4, 4),
    "timing.packet": ("install", 5, 2, None, 5),
    "build.replace": ("replacement", None, 6, None, 5),
    "build.layers": ("layers", 6, 5, None, 4),
    "build.cob": ("cob_build", 4, 1, None, 2),
    "timing.cob": ("cob", None, 6, 1, 2),
    "timing.mine": ("potato_mine", None, 6, 7, 6),
    "timing.copy": ("imitater", None, 6, None, 6),
    "timing.wake": ("night", None, 5, 6, 5),
    "attack.gloom": ("gloom_shroom", 8, 6, None, 6),
    "attack.cattail": ("cattail", 8, 6, None, 6),
    "attack.winter": ("winter", None, 4, 2, 1),
    "movement.coordinates": ("geometry", None, None, 7, 3),
    "spawn.roster": ("selection", 4, 4, None, 6),
    "spawn.rows": ("water_preview", 7, 7, None, 7),
    "spawn.pool": ("pool", 0, 0, 2, 1),
    "spawn.giant": ("giant_stage", 7, 6, None, 7),
    "movement.digger": ("digger", 7, 3, 2, 2),
    "spawn.bungee": ("bungee", 7, 5, None, 4),
    "movement.bungee": ("bungee", None, 2, 1, 2),
    "movement.throw": ("giant", 8, 2, 1, 1),
    "movement.imp": ("giant", None, 5, 3, 2),
    "movement.imp_window": ("example", None, None, None, 9),
    "attack.chew": ("armor", 7, 6, 5, 3),
    "interaction.vault": ("vault", None, 6, 5, 5),
    "attack.drive": ("car", None, 5, 3, 3),
    "interaction.track": ("zamboni", None, 6, 5, 4),
    "interaction.spike": ("spike", None, 6, 5, 6),
    "attack.smash": ("giant", None, 4, 4, 3),
    "attack.jack": ("jack_in_the_box", None, 4, 1, 2),
    "attack.ball": ("catapult", 7, 1, 2, 2),
    "interaction.umbrella": ("umbrella", 6, 0, 2, 2),
    "interaction.chill": ("cold", None, 4, 3, 3),
    "interaction.freeze": ("ice", None, 5, 4, 4),
    "interaction.concurrent": ("pending", None, None, None, 9),
    "timing.sun_fade": ("sun", None, None, 9, 8),
}
DEPENDENCIES = {"movement.imp": "movement.throw", "interaction.freeze": "interaction.chill"}
TAGS = ("Strategic", "Planning", "Tactical", "Analytical")
UPGRADES = set("cob_cannon twin_sunflower winter_melon cattail spikerock gloom_shroom gatling_pea gold_magnet".split())
PRODUCTION = {"sunflower", "twin_sunflower", "sun_shroom"}
WATER = {"lily_pad", "kernel_pult", "cob_cannon", "cattail", "tall_nut", "winter_melon", "melon_pult"}
STRUCTURE = WATER | PRODUCTION | UPGRADES | {"pumpkin", "umbrella_leaf", "wall_nut"}


def taxonomy(kb, rules=RULES, dependencies=DEPENDENCIES):
    entries = {k: v for k, v in kb.entries.items() if "when" in v}
    if rules.keys() != entries.keys() or not dependencies.keys() <= rules.keys():
        raise ValueError("decision coverage")
    result = {}
    for key, (trigger, *weights) in rules.items():
        e = entries[key]
        ranks = {k: v for k, v in zip(TAGS, weights) if v is not None}
        if len(weights) != 4 or not ranks or any(type(n) is not int or n < 0 for n in ranks.values()):
            raise ValueError(key)
        allowed = e["status"] == "verified" or "confirmed" in kb.facets.get(key, {})
        result[key] = dict(trigger=trigger, ranks=ranks, requires=dependencies.get(key),
                           category=e["category"], status=e["status"], sources=e.get("facet", e)["sources"],
                           policy="blocked" if not allowed else "calculation" if trigger == "example" else "auto")
    for key, dep in dependencies.items():
        if (dep not in result or dep in dependencies or result[dep]["policy"] != "auto"
                or not result[key]["ranks"].keys() <= result[dep]["ranks"].keys()):
            raise ValueError("invalid dependency " + key)
    return result


def extend(profile, kb):
    meta = taxonomy(kb)
    cards = profile["cards"]
    pool = kb.entries["spawn.pool"]
    values = pool["values"]
    area = f"行{'、'.join(map(str, values['rows']))}列{min(values['cols'])}..{max(values['cols'])}，含已占格"
    planning = "阶段末波可能池内升起：" + area + "，八格等权不放回，至多三次，棋盘冰冻检查可跳过。"
    variants = {"spawn.pool": dict(Strategic="阶段末波可能池内升起：" + area + "。",
                                   Planning=planning, Tactical=cards["spawn.pool"],
                                   Analytical=pool["when"] + "：" + pool["effect"] + "生成格不证明碰撞或损失来源。")}
    variants["spawn.giant"] = dict(Strategic=(
        "常规抽波须阶段可选且点数足够。两种巨人均陆路，生存允许第0行，红眼至少完成10旗。"))
    variants["economy.shovel"] = dict(Tactical="合法铲除指定实体免费，不退阳光或前置。铲香蒲留南瓜时补睡莲。")
    variants["timing.packet"] = dict(Planning=(
        "用卡后重充为刷新阈值+1。首段设卡有分类延迟，后续跳过初始延迟，重选可恢复进度。"
        "模仿者按自身进度及当前目标计算。以公开on_install_ticks和当前冷却为准。"))
    variants["spawn.roster"] = dict(Strategic=(
        "首段常规类型为普通、路障、铁桶，旗波另有旗手。后续阶段随机补充类型，"
        "无尽常规选波中蹦极仅限旗波。泳池展示另加鸭圈。预告不等于未来列表。"))
    for key, facet in kb.facets.items():
        if key in cards:
            variants.setdefault(key, {})["Analytical"] = cards[key] + "待核验：" + facet["question"]
    profile.update(assembler=ASSEMBLER, selector=SELECTOR, classification=CLASSIFICATION,
                   taxonomy=meta, variants=variants)


def public(obs, events=(), preview=None, legal=(), previous=None, review=False):
    if preview and (preview.get("episode_id"), preview.get("stage")) != (obs["episode_id"], obs["survival_stage"]):
        preview = None
    c = context(obs, events, preview)
    old, changed = previous or (None, False)
    if old and old["episode_id"] != obs["episode_id"]:
        old, changed = None, False
    packets = {p["slot"]: p.get("imitates") or p["seed"] for p in obs["seed_packets"]}
    places = [(packets[a["slot"]], a["row"]) for a in legal if a["type"] == "plant"]
    active = {p.get("imitates") or p["seed"] for p in (old or {}).get("seed_packets", []) if p["active"]}
    now = Counter(p["type"] for p in obs["plants"])
    before = Counter(p["type"] for p in (old or {}).get("plants", []))
    c.update(legal=sorted({name for name, _ in places}),
             water=sorted({name for name, row in places if row in (2, 3)}),
             shovel=any(a["type"] == "shovel" for a in legal),
             fire=any(a["type"] == "fire_cob" for a in legal),
             available=sorted({name for name, _ in places} - active),
             lost=sorted((before - now).keys()), added=sorted((now - before).keys()) if old else [],
             plan_changed=changed, review=review, sun=bool(obs.get("collectible_sun")),
             eating=any(z.get("eating") for z in obs["zombies"]),
             close=any(z.get("body_col", 9) < 2 and z.get("side") == "hostile" for z in obs["zombies"]),
             stage_preview=sorted(preview.get("enemy_preview") or []) if preview else c["preview"])
    return c


def demand(c):
    choose = c["phase"] == "selection"
    first = choose and c["stage"] == 0
    start = c["phase"] == "planning"
    planning = choose or start
    visible = {z[0] for z in c["enemies"]}
    preview = set(c["stage_preview"]) | set(c["preview"])
    enemies = visible | (preview if planning else set())
    board, deck, legal = map(set, (c["plants"], c["deck"], c["legal"]))
    plants = deck | board
    lost, added, fresh = map(set, (c["lost"], c["added"], c["available"]))
    events = set(c["events"])
    # A prerequisite disappearing during an upgrade is not itself evidence of damage.
    replaced = {kb_seed for result, kb_seed in (("twin_sunflower", "sunflower"), ("cob_cannon", "kernel_pult"),
                ("winter_melon", "melon_pult"), ("cattail", "lily_pad")) if result in added}
    rebuild = bool((lost - replaced) & STRUCTURE)
    change = rebuild or c["plan_changed"] or "shoveled" in events
    water = set(c["water"]) & WATER
    cob = "cob_cannon" in deck and ("cob_cannon" in legal or "kernel_pult" in legal and
          ("kernel_pult" in water | board | fresh or change or "cob_cannon" not in board))
    construct = bool(change or cob or (fresh | added) & STRUCTURE)
    emergency = c["close"] or bool(visible & {"gargantuar", "redeye_gargantuar", "bungee", "jack_in_the_box"})
    scenes = [k for k, v in (("initial", first), ("selection", choose), ("stage", start),
              ("construction", construct and not choose), ("combat", not planning),
              ("emergency", emergency), ("reconstruction", rebuild), ("review", c["review"])) if v]
    signals = {}

    def offer(name, flag, tags):
        if flag:
            signals.setdefault(name, set()).update(tags)

    def threat(name, kinds):
        offer(name, kinds & visible, "T")
        offer(name, planning and kinds & preview, "P")

    offer("opening", first, "S")
    offer("selection", choose, "S")
    offer("install", planning or rebuild or c["plan_changed"] and fresh, "P")
    offer("pool", first or water and (construct or water - {"lily_pad"} or
          "lily_pad" not in board or legal == {"lily_pad"}), "S")
    offer("pool", (planning and not first) or rebuild and plants & WATER, "P")
    if c["total"] and c["wave"] >= c["total"] - 1:
        signals["pool"] = {"T"}  # Includes the spatial fact even when rebuilding.
    offer("water_preview", planning and preview & {"dolphin_rider", "snorkel", "balloon"}, "S")
    offer("giant_stage", choose and c["stage"] > 0, "S")
    offer("giant_stage", planning and preview & {"gargantuar", "redeye_gargantuar"}, "P")
    offer("digger", choose and not first, "S")
    offer("income", choose or start and plants & PRODUCTION or
          "sunflower" in legal and (c["wave"] <= 3 or "lily_pad" in added), "S")
    offer("income", (change and plants & PRODUCTION) or (fresh | added | lost) & PRODUCTION, "P")
    offer("production_change", (lost | added) & PRODUCTION or change and board & PRODUCTION, "P")
    offer("space", choose or "income" in signals or change or added & STRUCTURE, "S" if first else "P")
    offer("space", not emergency and c["shovel"] and board & PRODUCTION and (cob or
          "umbrella_leaf" in fresh or "pumpkin" in fresh), "T")
    offer("payment", first or c["sun"] and bool(fresh), "P" if first else "T")
    offer("sun", c["sun"] and not legal, "T")
    offer("upgrade", choose or plants & UPGRADES and (start or change or cob or fresh & UPGRADES), "P")
    offer("replacement", (start or change) and plants & (UPGRADES - {"cob_cannon"}) or
          fresh & UPGRADES, "P")
    offer("layers", planning or change or fresh & WATER, "P")
    offer("cob_build", choose or "cob_cannon" in plants and (start or change or cob), "P")
    offer("cob", c["fire"] and visible or events & {"cob_fired", "cob_cancelled"}, "T")
    offer("cob", (start or "cob_cannon" in added) and "cob_cannon" in plants, "P")
    for seed in ("potato_mine", "imitater", "sun_shroom", "gloom_shroom", "cattail"):
        offer(seed, seed in plants and (planning or seed in added | fresh), "P")
    offer("night", plants & {"coffee_bean", "ice_shroom", "gloom_shroom", "sun_shroom"} and (planning or change), "P")
    offer("armor", (planning or change) and plants & {"pumpkin", "tall_nut", "wall_nut"}, "P")
    offer("armor", "ladder" in visible or c["eating"] and "pumpkin" in board, "T")
    threat("giant", {"imp", "gargantuar", "redeye_gargantuar"})
    threat("car", {"catapult", "zamboni"})
    for name in ("digger", "bungee", "catapult", "zamboni", "jack_in_the_box"):
        threat(name, {name})
    if "tall_nut" in plants or choose:
        threat("vault", {"pole_vaulter", "dolphin_rider", "pogo"})
    if choose or "winter_melon" in plants:
        threat("winter", {"screen_door", "newspaper", "ladder"})
    if choose or plants & {"spikeweed", "spikerock"}:
        threat("spike", {"zamboni", "catapult"})
    threat("umbrella", {"bungee", "catapult"})
    if "umbrella_leaf" in legal and (change or "umbrella_leaf" in fresh or "catapult" in preview):
        offer("umbrella", True, "P")
        offer("catapult", "catapult" in preview, "P")
    offer("geometry", visible & {"imp", "digger"} and c["close"], "T")
    frozen = any(z[3] for z in c["enemies"])
    ice = "ice_shroom" in deck and enemies or frozen
    offer("ice", ice, "P" if planning else "T")
    offer("cold", ice or any(z[2] for z in c["enemies"]) and
          visible & {"imp", "digger", "bobsled", "zamboni", "bungee"}, "P" if planning else "T")
    if c["review"]:
        offer("geometry", visible, "A")
        offer("space", "shoveled" in events, "A")
        offer("armor", "pumpkin" in lost, "A")
    return scenes, signals


def assemble(profile, contexts, before, formation=False, review=False):
    meta = profile["taxonomy"]
    scenes, candidates, omitted = set(), {}, {}
    for c in contexts:
        modes, signals = demand(c)
        scenes.update(modes)
        for key, rule in meta.items():
            trigger = rule["trigger"]
            if trigger not in signals:
                continue
            for tag, rank in rule["ranks"].items():
                if tag != "Analytical" and (review or tag[0] not in signals[trigger]):
                    continue
                if tag == "Analytical" and not review:
                    continue
                if tag == "Strategic" and key == "spawn.giant" and "initial" not in modes:
                    rank -= 4
                if tag == "Strategic" and "selection" in modes and "initial" not in modes and trigger == "income":
                    rank += 3
                if tag == "Tactical" and key == "movement.imp" and any(z[0] == "imp" for z in c["enemies"]):
                    rank -= 2
                if tag == "Tactical" and "emergency" in modes:
                    rank -= 12
                if tag == "Tactical" and key == "spawn.pool":
                    rank -= 3
                if tag == "Planning" and (key == "spawn.pool" or "reconstruction" in modes):
                    rank -= 1
                if tag == "Tactical" and key == "timing.cob":
                    rank -= 4
                if tag == "Planning" and key == "economy.price" and "cob_build" in signals:
                    rank -= 1
                if key not in candidates or rank < candidates[key]["rank"]:
                    candidates[key] = dict(context=tag, rank=rank, trigger=trigger)
    strategic = {}
    if not review and "spatial" in profile and (
            "selection" in scenes or any(c.get("major") for c in contexts)):
        strategic = {**profile["spatial"]["short"], **profile["spatial"]["facts"]}
        scenes.add("spatial")
        for rank, key in enumerate(("spawn.rows", "spawn.pool", "timing.cob")):
            candidates[key] = dict(context="Strategic", rank=-50+rank, trigger=profile["spatial"]["version"])
    for key, rule in meta.items():
        if rule["policy"] != "auto":
            omitted[key] = rule["policy"]
        elif formation and key in {"build.cob", "build.layers", "economy.price", "build.replace"}:
            omitted[key] = "duplicate"
        elif key not in candidates:
            omitted[key] = "information" if rule["trigger"] in {"winter", "cob", "geometry"} else "scene"
    prefix = '\n' if review else ',\n"mechanics":'
    header = "泳池通则，非本局预报。零基行列，有效ticks。现价与合法表优先。"
    facts, fragment, used = {}, "", {}
    for key in sorted(candidates, key=lambda k: (candidates[k]["rank"], k)):
        if key in omitted or key in facts:
            continue
        if strategic and key == "spawn.giant" and "spawn.rows" in facts:
            omitted[key] = "duplicate"
            continue
        dep = meta[key]["requires"]
        if dep and (dep in omitted or dep not in candidates):
            omitted[key] = "dependency"
            continue
        batch = [dep, key] if dep and dep not in facts else [key]
        trial = dict(facts)
        for name in batch:
            tag = candidates[name]["context"]
            trial[name] = strategic.get(name) or profile["variants"].get(name, {}).get(tag, profile["cards"][name])
        text = prefix + compact(dict(note=header, facts=trial))
        if size(text) > profile["budget"]:
            omitted[key] = "budget" if not facts or len(batch) > 1 or size(
                prefix + compact(dict(note=header, facts={key: trial[key]}))) > profile["budget"] else "priority"
            continue
        fragment, facts = text, trial
        for name in batch:
            used[name] = candidates[name]["context"]
    return dict(version=profile["manifest"]["version"], assembler=ASSEMBLER,
                classification=CLASSIFICATION, selector=SELECTOR, digest=profile["digest"],
                scenes=sorted(scenes), contexts=contexts, candidates=candidates, used=used,
                selected=list(facts), omitted=omitted,
                omitted_budget=[k for k, reason in omitted.items() if reason in ("budget", "priority")],
                fragment=fragment, bytes=size(fragment), before_bytes=before, after_bytes=before + size(fragment))
