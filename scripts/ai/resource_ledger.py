"""Public endpoints only. Cash events occur at the start of a confirmed action."""
from collections import Counter
from dataclasses import dataclass

from pilot_record import funds, payment
from spatial_history import occupied, positions, TRANSIENT

BUCKETS = {
    "economy": "sunflower twin_sunflower sun_shroom",
    "defense": "umbrella_leaf wall_nut tall_nut pumpkin garlic",
    "infrastructure": "lily_pad flower_pot",
    "consumables": " ".join(TRANSIENT - {"imitater"}),
    "offense": ("peashooter snow_pea chomper repeater puff_shroom fume_shroom scaredy_shroom "
                "threepeater spikeweed torchwood sea_shroom split_pea starfruit "
                "cactus cabbage_pult kernel_pult melon_pult gatling_pea gloom_shroom cattail "
                "winter_melon cob_cannon spikerock"),
}


def category(name):
    return next((k for k, names in BUCKETS.items() if name in names.split()), "other")


def producers(obs):
    plants = [p for p in occupied(obs).values() if category(p["type"]) == "economy"]
    working = Counter(p["type"] for p in plants if p["working"])
    return dict(normal=working["sunflower"], twin=working["twin_sunflower"],
                equivalent=working["sunflower"] + 2*working["twin_sunflower"],
                cells=len({c for p in plants for c in positions(p)}))


def flow(rows, start, end, seconds=None):
    # [start,end), clip duration, never prorate a payment across a boundary.
    income = spent = active = 0
    for t, stop, playing, got, paid in rows:
        if stop <= start or t >= end:
            continue
        if playing:
            active += min(end, stop) - max(start, t)
        if start <= t < end:
            income += got
            spent += paid
    duration = end - start
    rates = [v * 100 / active if active else None for v in (income, spent, income-spent)]
    return dict(ticks=duration, active=active, income=income, spent=spent, net=income-spent,
                rates=rates, short=active < (seconds*100 if seconds else 1))


class ResourceLedger:
    def __init__(self, initial):
        self.obs = initial
        self.rows = []
        self.stage_start = initial["tick"]
        self.buckets = Counter()
        self.stage_buckets = Counter()
        self.peak = producers(initial)["cells"]
        self.peak_equivalent = producers(initial)["equivalent"]
        self.assets = {}
        self.removed = []
        self.adjustment = 0

    def confirm(self, action, transition):
        o, n = self.obs, transition["observation"]
        if (o["episode_id"] != n["episode_id"] or n["revision"] != o["revision"]+1
                or n["tick"] != o["tick"]+transition["executed_ticks"]):
            raise ValueError("Nonconsecutive confirmation")
        got, paid = payment(o, action, transition)
        kind = action["type"]
        if kind == "select_seeds":
            self.stage_start = o["tick"]
            self.stage_buckets.clear()
        if kind == "plant":
            event = next(e for e in transition["events"] if e["type"] == "planted")
            seed = event["imitates"] or event["seed"]
            self.assets[event["plant_id"]] = paid
            self.buckets[category(seed)] += paid
            self.stage_buckets[category(seed)] += paid
        if kind == "shovel":
            uid = action["target_id"]
            self.removed.append(dict(tick=o["tick"], seed=occupied(o)[uid]["type"],
                                     last_purchase=self.assets.get(uid)))
        self.adjustment += funds(n)-funds(o)-got+paid
        self.rows.append((o["tick"], n["tick"], o["phase"] == "playing", got, paid))
        self.obs = n
        p = producers(n)
        self.peak = max(self.peak, p["cells"])
        self.peak_equivalent = max(self.peak_equivalent, p["equivalent"])
        return got, paid

    def snapshot(self):
        o = self.obs
        now = o["tick"]
        first = self.rows[0][0] if self.rows else now
        return dict(tick=now, **o["sun"], available=funds(o),
                    uncollected=sum(s["value_sun"] for s in o["collectible_sun"]),
                    **producers(o), peak=self.peak, peak_equivalent=self.peak_equivalent,
                    total=flow(self.rows, first, now), stage=flow(self.rows, self.stage_start, now),
                    cash_adjustment=self.adjustment, categories=dict(self.buckets),
                    stage_categories=dict(self.stage_buckets),
                    windows={s: flow(self.rows, max(first, now-s*100), now, s) for s in (30, 60)})


@dataclass(frozen=True)
class Objective:
    name: str
    version: int
    source: str
    step: int
    stage: int
    origin: tuple
    reserve: int = None
    threshold: int = None
    status: str = "active"
    kind: str = "cob_cannon"


def quote(obs, goal):
    """Current board quote for an adjacent pair. No prediction of future legality."""
    row, col = goal.origin
    if goal.kind != "cob_cannon" or row not in range(6) or col not in range(8):
        raise ValueError("Expected a valid cannon origin")
    live = list(occupied(obs).values())
    cells = [(row, col), (row, col+1)]
    built = any(p["type"] == goal.kind and (p["row"], p["col"]) == goal.origin for p in live)
    cards = {p["seed"]: p for p in obs["seed_packets"]}
    offers = {p["seed"]: p for p in (obs.get("seed_selection") or {}).get("candidates", [])}
    prices = {"lily_pad": 25, "kernel_pult": 100,
              goal.kind: 500 + 50*sum(p["type"] == goal.kind for p in obs["plants"])}
    for seed in prices:
        prices[seed] = (cards.get(seed) or offers.get(seed) or {}).get("cost_sun", prices[seed])
    have, need, blocked = [], [], []
    for r, c in cells:
        layers = {p["occupied_layer"]: p["type"] for p in live if (r,c) in positions(p)}
        water = obs["board"]["terrain"][r][c] == "water"
        for seed in (["lily_pad"] if water else []) + ["kernel_pult"]:
            (have if built or seed in layers.values() else need).append((seed,r,c))
        if not built and ("armor" in layers or layers.get("main") not in (None, "kernel_pult")):
            blocked.append(c)
        for feature in obs["board"]["features"]:
            if feature["row"] == r and ((feature["type"] == "ice" and feature.get("first_col") is not None
                                         and c >= feature["first_col"]) or
                                        (feature["type"] == "crater" and c == feature["col"])):
                blocked.append(c)
    if not built:
        need.append((goal.kind,row,col))
    cfg = {seed: cards[seed]["cooldown_ticks"] if seed in cards else None for seed in prices}
    required = {s for s, _, _ in need}
    limits = []
    if blocked:
        limits.append("position")
    if len(need) > 1:
        limits.append("prerequisites")
    if obs["phase"] != "playing":
        limits.append("phase")
    elif required - cards.keys():
        limits.append("missing_card")
    if any(cfg[s] for s in required):
        limits.append("cooldown")
    return dict(remaining=sum(prices[s] for s, _, _ in need), prices=prices, have=have,
                need=need, blocked=sorted(set(blocked)), cards=cfg, constraints=limits)


def eta(gap, window):
    if gap is None or window["short"]:
        return [None, None]
    return [round(gap * window["active"] / 100 / x, 1) if x > 0 else None
            for x in (window["net"], window["income"])]


class GoalTracker:
    def __init__(self):
        self.goal = None

    def set_goal(self, goal, obs):
        old = self.goal
        self.goal = goal
        if not goal:
            return
        self.minimum = None
        if not old or (old.name, old.origin, old.status) != (goal.name, goal.origin, goal.status):
            self.created = obs["tick"]
            self.initial = quote(obs, goal)["remaining"]
            self.related = self.other = 0
            self.progress = None
            self.history = []
        elif old.reserve != goal.reserve:
            self.history = []

    def confirm(self, before, after, paid, events):
        if not self.goal or self.goal.status != "active":
            return
        old = quote(before, self.goal)
        for e in events:
            if e["type"] == "planted":
                key = (e["imitates"] or e["seed"], e["row"], e["col"])
                if key in old["need"]:
                    self.related += paid
                else:
                    self.other += paid
        current = quote(after, self.goal)
        if set(old["need"]) - set(current["need"]):
            self.progress = after["tick"]

    def snapshot(self, obs, resources, legal=()):
        g = self.goal
        if not g or g.status != "active":
            return dict(status=g.status, objective=vars(g)) if g else dict(status="undeclared")
        q = quote(obs, g)
        available = funds(obs)
        gap = None if g.reserve is None else max(0, q["remaining"]+g.reserve-available)
        if gap is not None:
            self.minimum = gap if self.minimum is None else min(gap, self.minimum)
            if gap:
                q["constraints"].append("funds_with_reserve")
        if g.threshold is not None and available < g.threshold:
            q["constraints"].append("entry_threshold")
        possible = []
        for a in legal:
            if a["type"] == "plant":
                card = obs["seed_packets"][a["slot"]]
                key = (card["imitates"] or card["seed"], a["row"], a["col"])
                if key in q["need"]:
                    possible.append(key)
        t = obs["tick"]
        if not q["remaining"]:
            q["constraints"].clear()
        if not self.history or self.history[-1][0] != t:
            self.history.append((t, gap))
        changes = {}
        for seconds in (30, 60):
            previous = next((v for tick, v in reversed(self.history) if tick <= t-100*seconds), None)
            changes[seconds] = gap-previous if gap is not None and previous is not None else None
        state = ("complete" if not q["remaining"] else "partially_built" if q["have"] else
                 "constrained" if q["constraints"] else "ready")
        return dict(**q, objective=vars(g), initial=self.initial, available=available, gap=gap,
                    minimum=self.minimum, changes=changes, age=(t-self.created)/100, status=state,
                    related=self.related, other=self.other, last_progress=self.progress, legal=possible,
                    estimates={s: eta(gap, w) for s, w in resources["windows"].items()})
