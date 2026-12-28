"""Public inputs for the offline spatial viewer. No game or model dependencies."""
import gzip
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).parent
OFFERS = ROOT / "diagnostics/spatial_offers_041.json.gz"


def mechanics():
    def values(name):
        return {p["id"]: p["values"] for p in json.loads((ROOT / "knowledge" / name).read_text())}

    rules = values("rules.json")
    plants = {k.split(".")[1]: [v["base_sun"], (v["prerequisite"] or "").removeprefix("plant.")]
              for k, v in values("catalog.json").items() if k.startswith("plant.")}
    production = rules["economy.production"]
    return dict(plants=plants, radius=rules["interaction.umbrella"]["radius_cells"],
                increment=rules["economy.price"]["per_entity_sun"],
                offsets=rules["build.cob"]["offsets_rc"],
                yields={seed: rules["economy.payment"]["normal_sun"] * production[key]
                        for seed, key in (("sunflower", "sunflower_tokens"), ("twin_sunflower", "twin_tokens"))})


def extract(path):
    """Index only the action set belonging to this observation, never the action chosen."""
    digest = sha256()
    offers = []
    with path.open("rb") as stream:
        for raw in stream:
            digest.update(raw)
            row = json.loads(raw)
            if row["kind"] != "decision":
                continue
            obs = row["before"]
            plants, dig = {}, []
            for a in row["legal_actions"]:
                if a["type"] == "plant":
                    card = obs["seed_packets"][a["slot"]]
                    plants.setdefault(card["imitates"] or card["seed"], []).append(a["row"] * 9 + a["col"])
                elif a["type"] == "shovel":
                    dig.append(a["target_id"])
            offers.append(dict(tick=obs["tick"], revision=obs["revision"], plants=plants, dig=dig))
    return dict(sha256=digest.hexdigest(), offers=offers)


def viewer_inputs(runs):
    inputs = dict(mechanics=mechanics())
    if any(r["task"] == "041" for r in runs) and OFFERS.exists():
        inputs.update(json.loads(gzip.decompress(OFFERS.read_bytes())))
    return inputs


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = json.dumps(extract(args.trajectory), separators=(",", ":")).encode()
    args.output.write_bytes(gzip.compress(data, mtime=0))
