"""Regenerate from the pinned git tree, or check byte-for-byte without writing."""
import argparse
from hashlib import sha256
import json
import re
import subprocess

from . import MODE, ROOT, read, validate

REV = "863ceab850594b79c4664e1fb00643f4190748cc"
FILES = dict(P="Plant", Z="Zombie", B="Board", S="SeedPacket", C="Coin", J="Projectile",
             A="AIAdventure", D="CutScene", H="Challenge", L="LawnCommon", W="Widget/SeedChooserScreen")
PATHS = {k: f"src/Lawn/{name}.cpp" for k, name in FILES.items()}
PATHS.update(E="src/ConstEnums.h", R="src/PvzpLib/PvzpCommon.cpp", G="src/LawnApp.cpp", K="src/GameConstants.h")


def dump(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def check_values(src, entries):
    """Catch transcription drift in the rules used by the offline calculators."""
    values = {e["id"]: e["values"] for e in entries}

    def numbers(key, pattern):
        match = re.search(pattern, src[key])
        if not match:
            raise ValueError(pattern)
        return tuple(map(int, match.groups()))

    low, divisor = numbers("P", r"mLaunchCounter = RandRangeInt\((\d+), mLaunchRate / (\d+)\)")
    delta, = numbers("P", r"mLaunchCounter = RandRangeInt\(mLaunchRate - (\d+), mLaunchRate\)")
    for name in ("sunflower", "sun_shroom", "twin_sunflower"):
        rate = values["plant." + name]["launch_rate_ticks"]
        if (values["economy.production"]["first_ticks"] != [low, rate // divisor]
                or values["economy.production"]["repeat_ticks"] != [rate - delta, rate]):
            raise ValueError("production " + name)
    normal, small, large = numbers("C", r"COIN_SUN \? (\d+) : .*COIN_SMALLSUN \? (\d+) : .*COIN_LARGESUN \? (\d+)")
    for key, value in zip(("normal_sun", "small_sun", "large_sun"), (normal, small, large)):
        if values["economy.payment"][key] != value:
            raise ValueError(key)
    surcharge, = numbers("B", r"aCost \+= CountPlantByType\(theSeedType\) \* (\d+)")
    if values["economy.price"]["per_entity_sun"] != surcharge:
        raise ValueError("upgrade price")
    dx, dy = numbers("B", r"SEED_UMBRELLA .*GridInRange\(.*?, (\d+), (\d+)\)")
    if not dx == dy == values["interaction.umbrella"]["radius_cells"]:
        raise ValueError("umbrella coverage")
    width, = numbers("K", r"MAX_GRID_SIZE_X = (\d+)")
    first, start, end = numbers("B", r"(?s)void Board::SpawnZombiesFromPool.*?int aGridX = (\d+);"
                               r" aGridX < MAX_GRID_SIZE_X.*?int aGridY = (\d+); aGridY <= (\d+)")
    pool = values["spawn.pool"]
    if pool["cols"] != list(range(first, width)) or pool["rows"] != list(range(start, end + 1)):
        raise ValueError("pool cells")


def extract(src, rules):
    ai = src["A"]
    names = dict(re.findall(r'case ((?:SEED|ZOMBIE)_\w+): return "(\w+)";',
                            ai[ai.index("const char* SeedName"):ai.index("const auto& Catalog")] +
                            ai[ai.index("const char* ZombieName"):ai.index("CoinType LevelAward")]))
    plant = src["P"]
    upgrades = dict(re.findall(r"theUpgradedType == SeedType::(\w+) && mSeedType == SeedType::(\w+)",
                               plant[plant.index("bool Plant::IsUpgradableTo"):].split("\n}", 1)[0]))
    night = plant[plant.index("bool Plant::IsNocturnal"):].split("\n}", 1)[0]
    seeds = re.findall(r"^\s*(SEED_\w+) = (\d+),", src["E"].split("enum SeedType :")[1].split("SEED_EXPLODE_O_NUT")[0], re.M)
    zombies = re.findall(r"^\s*(ZOMBIE_\w+),", src["E"].split("enum ZombieType :")[1].split("NUM_ZOMBIE_TYPES")[0], re.M)
    if (len(seeds), len(zombies), len(upgrades), len(names)) != (49, 33, 8, 74):
        raise ValueError("review catalog extraction")
    entries = []
    for key, category, enum in (("P", "plant", dict(seeds)), ("Z", "zombie", dict(zip(zombies, range(len(zombies)))))):
        for line, row in enumerate(src[key].splitlines(), 1):
            if not row.strip().startswith("{ .m" + ("SeedType" if key == "P" else "ZombieType") + " ="):
                continue
            fields = dict(re.findall(r'\.m(\w+) = (?:\w+::)?(\w+)', row))
            native = fields["SeedType" if key == "P" else "ZombieType"]
            if native not in names:
                continue
            ident = category + "." + names[native]
            refs = [key + str(line), "A113" if key == "P" else "A289", "E1036" if key == "P" else "E1341"]
            values = dict(native=native, enum=int(enum[native]))
            coverage = dict(definition="verified")
            if key == "P":
                refs += ["A175", "P2603", "P5081"]
                values.update(base_sun=int(fields["SeedCost"]), refresh_ticks=int(fields["RefreshTime"]),
                              launch_rate_ticks=int(fields["LaunchRate"]), subclass=fields["SubClass"],
                              nocturnal=native in re.findall(r"SeedType::(\w+)", night),
                              prerequisite="plant." + names[upgrades[native]] if native in upgrades else None)
                coverage.update(base_price_refresh="verified", upgrade_type="verified" if native in upgrades else "not_applicable")
            else:
                values.update(points=int(fields["ZombieValue"]), starting_level=int(fields["StartingLevel"]),
                              first_wave=int(fields["FirstAllowedWave"]), weight=int(fields["PickWeight"]))
            for cat in ("economy", "build", "attack", "movement", "spawn", "interaction", "timing"):
                relevant = [r for r in rules if r["category"] == cat and ident in r["objects"]]
                if ((key == "P" and cat in ("movement", "spawn"))
                        or (key == "Z" and cat in ("economy", "build"))):
                    continue
                coverage[cat] = "partial" if any(r["status"] != "pending" for r in relevant) else "pending"
            entries.append(dict(id=ident, category=category, objects=[ident], mode=MODE, kind="native",
                                status="verified", access="computed", values=values, sources=refs, coverage=coverage))
    if {e["id"].split(".")[1] for e in entries} != set(names.values()):
        raise ValueError("incomplete catalog")
    return entries


def locate(src, ref):
    key, line = ref[0], int(ref[1:])
    lines = src[key].splitlines()
    if not 1 <= line <= len(lines) or lines[line - 1].strip() in ("", "{", "}"):
        raise ValueError(ref)
    for row in reversed(lines[:line]):
        match = re.match(r'^(?:([A-Za-z]+::[A-Za-z]+)\(|constinit const \w+ (g\w+)\[|enum (\w+) :|constexpr const \w+ (\w+) =|[\w *&:<>]+?\s+([\w:]+)\()', row)
        if match and not row[0].isspace():
            return dict(file=PATHS[key], symbol=next(x for x in match.groups() if x), line=line)
    raise ValueError(ref)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    src = {k: subprocess.check_output(["git", "show", REV + ":" + path], cwd=ROOT).decode()
           for k, path in PATHS.items()}
    rules = read("rules.json")
    catalog = extract(src, rules)
    refs = sorted({ref for e in catalog + rules for ref in e["sources"]})
    facets = read("facets.json")
    if set(facets) != {r["id"] for r in rules if r["status"] != "verified"}:
        raise ValueError("missing verification boundaries")
    refs = sorted(set(refs).union(*(f.get("sources", []) for f in facets.values())))
    sources = {ref: locate(src, ref) for ref in refs}
    validate(catalog + rules, sources)
    check_values(src, catalog + rules)
    outputs = {"catalog.json": dump(catalog), "sources.json": dump(sources)}
    files = {**outputs, **{k: (ROOT / k).read_bytes() for k in ("rules.json", "facets.json")}}
    outputs["manifest.json"] = dump(dict(version="pool-mechanics-v1.1", mode=MODE, revision=REV,
                                         build="0.3.1-29-g863ceab85059",
                                         sha256={k: sha256(v).hexdigest() for k, v in files.items()}))
    for name, content in outputs.items():
        if check:
            if (ROOT / name).read_bytes() != content:
                raise SystemExit("out of date: " + name)
        else:
            (ROOT / name).write_bytes(content)
    print(f"{len(catalog)} objects, {len(rules)} rules, {len(sources)} source anchors")


if __name__ == "__main__":
    main()
