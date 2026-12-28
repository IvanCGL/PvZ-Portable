"""Public-state-only selector. Frozen cards and receipts are outside model text."""
from hashlib import sha256
import json

from . import Knowledge, MODE

VERSION = "pool-assembly-v1"
DEFAULT_BYTES = 1600


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def size(text):
    return len(text.encode())


def freeze(budget=DEFAULT_BYTES, version="legacy", *, spatial=False):
    if type(budget) is not int or not 0 < budget <= 8192:
        raise ValueError("mechanics budget must be 1..8192 bytes")
    kb = Knowledge()
    cards = {}
    for key, e in kb.entries.items():
        if "when" not in e or e["status"] == "pending":
            continue
        fact = e.get("facet", {})
        text = fact.get("confirmed", e["effect"])
        if key == "movement.throw":
            text = text.replace("mPosX", "精灵x_px")
        elif key == "economy.production":
            text = "首次300..1250，随后2350..2500有效生产更新。普通每次25，双子两枚各25。未收不计收入，观察无生产倒数。"
        elif key == "economy.break_even":
            text = "成本50，第二枚生成2650..3750回本，第三枚5000..6250净增25。按实际收取另算。"
        elif key == "spawn.pool":
            text = "棋盘冰冻计数仍大于0则跳过。否则行2、3列5..8等权不放回，含已占格，最多三次。普通及允许的路障、铁桶池内升起，x=格左缘−25，升起计数50。"
        cards[key] = e["when"] + "：" + text
    profile = dict(manifest=kb.manifest, assembler=VERSION, budget=budget, cards=cards)
    if version == "decision":
        from .decision import extend
        extend(profile, kb)
    elif version != "legacy":
        raise ValueError(version)
    if spatial:
        from .spatial import configure
        if version != "decision":
            raise ValueError("spatial requires decision mechanics")
        configure(profile, kb)
    return dict(profile, digest=sha256(compact(profile).encode()).hexdigest())


def verify(profile):
    data = dict(profile)
    digest = data.pop("digest")
    from .decision import ASSEMBLER, CLASSIFICATION, SELECTOR
    compatible = data["assembler"] == VERSION or (data["assembler"] == ASSEMBLER and
        data["classification"] == CLASSIFICATION and data["selector"] == SELECTOR)
    return compatible and sha256(compact(data).encode()).hexdigest() == digest


def context(obs, events=(), preview=None, review=False):
    if obs.get("mode") != MODE:
        raise ValueError("mechanics require pool_survival_endless")
    choosing = obs["phase"] == "seed_selection"
    planning = choosing or obs["wave"]["spawned"] == 0
    seen = (obs.get("seed_selection") if choosing else preview) or {}
    return dict(stage=obs["survival_stage"], wave=obs["wave"]["spawned"], total=obs["wave"]["total"],
                phase="review" if review else "selection" if choosing else "planning" if planning else "combat",
                preview=sorted(seen.get("enemy_preview") or []) if planning else [],
                plants=sorted({p["type"] for p in obs["plants"]}),
                deck=sorted({name for p in obs["seed_packets"] for name in (p["seed"], p.get("imitates")) if name}),
                enemies=sorted({(z["type"], z["state"], z.get("chilled", False), z.get("frozen", False))
                                for z in obs["zombies"]}),
                events=sorted({e["type"] for e in events}))


def priorities(c, formation=False):
    board, deck = set(c["plants"]), set(c["deck"])
    plants = board | deck
    enemies = set(c["preview"]) | {z[0] for z in c["enemies"]}
    events = set(c["events"])
    chooser = c["phase"] == "selection"
    planning = c["phase"] in ("planning", "selection")
    ranks = {}

    def add(rank, *keys):
        for key in keys:
            ranks[key] = min(rank, ranks.get(key, rank))

    if c["wave"] >= c["total"] - 1 and c["total"]:
        add(0, "spawn.pool")
    if enemies & {"gargantuar", "redeye_gargantuar", "imp"}:
        add(1, "movement.throw", "movement.imp", "attack.smash")
    if "bungee" in enemies:
        add(0, "movement.bungee", "interaction.umbrella")
        add(3, "spawn.bungee")
    if "catapult" in enemies:
        add(1, "attack.ball", "interaction.umbrella")
    if enemies & {"screen_door", "newspaper", "ladder"} and (chooser or "winter_melon" in plants):
        add(1, "attack.winter")
    for enemy, key in (("digger", "movement.digger"), ("jack_in_the_box", "attack.jack"),
                       ("zamboni", "interaction.track")):
        if enemy in enemies:
            add(2, key)
    if enemies & {"zamboni", "catapult"}:
        add(3, "attack.drive", "interaction.spike")
    if enemies & {"dolphin_rider", "pole_vaulter", "pogo"} and (chooser or "tall_nut" in plants):
        add(4, "interaction.vault")
    if ("ice_shroom" in deck and enemies) or any(z[3] for z in c["enemies"]):
        add(2, "interaction.freeze", "interaction.chill")
    elif any(z[2] for z in c["enemies"]) and enemies & {"imp", "digger", "bobsled", "zamboni", "bungee"}:
        add(3, "interaction.chill")
    if enemies & {"imp", "bungee", "zamboni", "digger"} and "ice_shroom" in deck:
        add(1, "interaction.chill", "interaction.freeze")
    if "cob_fired" in events or "cob_cancelled" in events:
        add(2, "timing.cob")
    if "shoveled" in events:
        add(2, "economy.shovel")
    if "cob_cannon" in plants and (planning or "kernel_pult" in board and "cob_cannon" in deck):
        if not (chooser and formation):
            add(4, "build.cob", "economy.price")
        if "umbrella_leaf" in plants:
            add(4, "interaction.umbrella")
    if (chooser and c["stage"] == 0) or ("sunflower" in deck and (planning or c["wave"] <= 3)):
        add(3, "economy.production", "economy.break_even", "economy.payment", "economy.shovel")
    if "sun_shroom" in deck and planning:
        add(3, "economy.growth", "timing.wake")
    if planning and "twin_sunflower" in plants:
        add(5, "build.replace")
    if planning:
        for seed, key in (("imitater", "timing.copy"), ("potato_mine", "timing.mine"),
                          ("gloom_shroom", "attack.gloom"), ("cattail", "attack.cattail")):
            if seed in plants:
                add(6, key)
    return ranks


def assemble(profile, contexts, before, formation=False, review=False):
    if profile["assembler"] != VERSION:
        from .decision import assemble as decision_assemble
        return decision_assemble(profile, contexts, before, formation, review)
    ranks = {}
    for c in contexts:
        for key, rank in priorities(c, formation).items():
            ranks[key] = min(rank, ranks.get(key, rank))
    # UTF-8 wire delta including JSON delimiters. Never cut a clause in half.
    prefix = '\n' if review else ',\n"mechanics":'
    header = "泳池机制，零基行列，时间为有效ticks。现价和合法动作优先。"
    cards, omitted, fragment = {}, [], ""
    for key in sorted(ranks, key=lambda key: (ranks[key], key == "movement.imp", key)):
        if ((key == "movement.imp" and "movement.throw" not in cards)
                or (key == "interaction.freeze" and "interaction.chill" not in cards)):
            omitted.append(key)
            continue
        candidate = dict(cards)
        candidate[key] = profile["cards"][key]
        text = prefix + compact(dict(note=header, facts=candidate))
        if size(text) <= profile["budget"]:
            cards, fragment = candidate, text
        else:
            omitted.append(key)
    return dict(version=profile["manifest"]["version"], assembler=VERSION, digest=profile["digest"],
                contexts=contexts, selected=list(cards), omitted_budget=omitted, fragment=fragment,
                bytes=size(fragment), before_bytes=before, after_bytes=before + size(fragment))


def inject(inputs, profile, obs, events=(), preview=None, legal=(), previous=None):
    prompt = inputs["prompt"]
    if not prompt.endswith("\n}"):
        raise ValueError("unexpected prompt encoding")
    if profile["assembler"] == VERSION:
        public = context(obs, events, preview)
    else:
        from .decision import public as decision_context
        public = decision_context(obs, events, preview, legal, previous)
    receipt = assemble(profile, [public],
                       size(inputs["instructions"] + "\n\n" + prompt), "formation_input_version" in inputs)
    return dict(inputs, prompt=prompt[:-2] + receipt["fragment"] + "\n}", mechanics=receipt)


def replay(inputs, profile, state, events, preview, legal=(), previous=None):
    log = inputs.get("mechanics")
    if profile is None:
        return log is None and "mechanics" not in json.loads(inputs["prompt"])
    if not log:
        return False
    base = dict(inputs)
    del base["mechanics"]
    base["prompt"] = inputs["prompt"][:-2-len(log["fragment"])] + "\n}"
    return ("mechanics" not in json.loads(base["prompt"]) and
            compact(inject(base, profile, state, events, preview, legal, previous)) == compact(inputs))


def review_contexts(path, windows, version="legacy"):
    contexts = []
    previous = None
    with path.open() as stream:
        for row in map(json.loads, stream):
            if version == "decision" and row["kind"] == "decision":
                previous = row["before"], False
            if row["kind"] != "transition" or windows and not any(a <= row["index"] <= b for a, b in windows):
                continue
            if version == "decision":
                from .decision import public
                contexts.append(public(row["observation"], row["events"], previous=previous, review=True))
            else:
                contexts.append(context(row["observation"], row["events"], review=True))
    return contexts
