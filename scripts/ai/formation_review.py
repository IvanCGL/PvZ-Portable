"""Chooser-only inputs. Shared by the controller and offline reader, no engine or policy imports."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
import re


GUIDE = Path(__file__).resolve().parents[2] / "docs/ai/FORMATION_REVIEW_GUIDE.md"
VERSION = "pool-formation-v1"
MECHANICS_VERSION = "pool-space-v1"
FEEDBACK_VERSION = "chooser-delta-v1"

# Source map in docs/ai/ENVIRONMENT_SPEC.md. These facts supplement full49 plant_rules.
MECHANICS = """Space and construction in this day pool:
Use the current cost_sun and legal list. Each Endless upgrade costs its base plus 50 per
non-dead entity of that upgrade, not per occupied cell or working plant. Costs can change
during construction. Bases, prerequisites, upgrades and wake-ups are separate purchases.
Each plant takes one cell on its layer except cob_cannon. Ordinary mains need a free
main layer on land or a lily_pad in water. flower_pot needs land free of main, base and
armor. lily_pad, sea_shroom and tangle_kelp need water without main or base. potato_mine
cannot use a pad (1500-tick arming counter). spikeweed/spikerock require land without
a base. One pumpkin can occupy armor with or without a main, even over Cattail, but
cannot cover either half of a cob. Ice tracks and craters can block planting.
No first-aid purchase. Shoveling a listed layer and replanting take separate actions.
Upgrades consume the named prerequisite in plant_rules. Cattail consumes a pad with no
main. A cob needs two horizontal Kernel-pults, neither armored, both on flower pots or
neither on pots; in water each needs a pad. Its left origin and right cell form one main.
The initial arming counter is 500 ticks; rearming after firing uses 3000 plus animations.
A ready cob can aim at any listed cell. Aiming, flight and reload are distinct.
Nocturnal mains sleep by day. Coffee Bean needs a sleeping main not already waking or
being grabbed and a free overlay. Wake takes time. Gloom inherits Fume's wake state.
Imitater takes its target's placement restrictions and needs time to transform.

Coverage uses logical pixels (80 per column). Directions in plant_rules are same-row
unless specified. Geometry describes tests against eligible bodies, not guaranteed hits.
Peas, cactus and lobbers target to the right; Split Pea also left, Threepeater also
adjacent rows. Melon splash can reach adjacent rows near impact. Fire pea splash stays
in-row. Starfruit fires left, up, down and both right diagonals. Cattail can target across
the board. Spikes, kelp and mines act locally in-row; Chomper bites just ahead; Squash jumps
at nearby same-row targets. Puff/Sea-shroom acquisition and Fume attack boxes start 60px
right of the plant origin and span 230/340px respectively. Gloom spans 240px from 80px
left of origin across its row and adjacent rows. Magnet checks eligible zombie metal
within two rows and 270px (320 when eating). Umbrella checks target cells within one
row and one column including diagonals; basketball checks use the plant origin.
Cherry and cob blasts test radius 115px and at most one row away; Doom 250px and three
rows, also removing plants at its cell and leaving a crater. Jalapeno burns its row.

previous_stage is null without a confirmed prior segment in this branch. Counts are
working entities [start,end] by type. changed_sites lists [row,col,layer,old,new] at
working origins only, including same-type replacements. Absence need not mean death or
a free cell. Sun collected is clicked face value, spent is confirmed planting cost.
Balance excludes pending. available_mowers lists row numbers at start and end."""


def make_profile():
    guide = GUIDE.read_text(encoding="utf8")
    versions = re.findall(r"^方法版本 `(formation-review-v[1-9][0-9]*)`$", guide, re.M)
    if len(versions) != 1:
        raise ValueError("Missing or ambiguous formation guide version")
    return dict(version=VERSION, guide_version=versions[0], guide=guide,
                guide_sha256=sha256(guide.encode()).hexdigest(), mechanics_version=MECHANICS_VERSION,
                mechanics=MECHANICS, mechanics_sha256=sha256(MECHANICS.encode()).hexdigest(),
                feedback_version=FEEDBACK_VERSION)


def snapshot(obs):
    working = {(p["row"], p["col"], p["occupied_layer"]): (p["type"], p["id"])
               for p in obs["plants"] if p["working"]}
    return working, sorted(m["row"] for m in obs["mowers"] if m["state"] == "available")


def key(obs):
    return obs["episode_id"], obs["revision"], obs["tick"]


class FormationReview:
    def __init__(self, profile):
        # Always use the recorded text during playback, even after the guide is edited.
        if (profile["version"] != VERSION or profile["feedback_version"] != FEEDBACK_VERSION
                or profile["mechanics_version"] != MECHANICS_VERSION
                or f'方法版本 `{profile["guide_version"]}`' not in profile["guide"].splitlines()
                or any(sha256(profile[k].encode()).hexdigest() != profile[k + "_sha256"]
                       for k in ("guide", "mechanics"))):
            raise ValueError("Invalid formation input profile")
        self.profile = profile
        self.reset()

    def reset(self):
        self.restored = None
        self.start = self.last = None
        self.collected = self.spent = 0

    def confirm(self, before, action, step):
        """Start at a confirmed selection and include the transition to the next chooser."""
        after = step["observation"]
        if key(after) != (before["episode_id"], before["revision"] + 1,
                          before["tick"] + step["executed_ticks"]):
            raise ValueError("Unconfirmed formation step")
        if before["phase"] == "seed_selection":
            if action["type"] != "select_seeds":
                raise ValueError("Expected a confirmed selection")
            self.reset()
            self.start = (before["survival_stage"], before["tick"], dict(before["sun"]), *snapshot(before))
        elif not self.start or self.last != key(before):
            self.reset()  # Never infer a partial segment from a saved position.
            return
        if action["type"] == "collect_sun":
            token, = (s for s in before["collectible_sun"] if s["id"] == action["id"])
            self.collected += token["value_sun"]
        if action["type"] == "plant":
            receipt, = (e for e in step["events"] if e["type"] == "planted")
            self.spent += receipt["cost_sun"]
        self.last = key(after)

    def restore(self, obs, feedback):
        self.reset()
        self.restored = key(obs), feedback

    def feedback(self, obs):
        if self.restored and self.restored[0] == key(obs):
            return self.restored[1]
        if obs["phase"] != "seed_selection" or self.last != key(obs) or not self.start:
            return None
        stage, tick, sun, old, mowers = self.start
        if stage + 1 != obs["survival_stage"]:
            return None
        new, available = snapshot(obs)
        a, b = (Counter(t for t, _ in sites.values()) for sites in (old, new))
        sites = [[*k, old.get(k, (None,))[0], new.get(k, (None,))[0]]
                 for k in sorted(old.keys() | new.keys()) if old.get(k) != new.get(k)]
        return dict(stage=stage, ticks=obs["tick"] - tick,
                    working={t: [a[t], b[t]] for t in sorted(a.keys() | b.keys())},
                    collected=self.collected, spent=self.spent, sun_start=sun, sun_end=obs["sun"],
                    available_mowers=[mowers, available], changed_sites=sites)

    def instructions(self):
        return "\n" + self.profile["mechanics"] + "\n" + self.profile["guide"]
