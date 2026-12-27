"""Offline pool mechanics. No game, backend or experience dependencies."""
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
MODE = "pool_survival_endless"
STATUS = ("verified", "partial", "pending", "not_applicable")


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def validate(entries, sources):
    for ref, location in sources.items():
        if not (re.fullmatch(r"[A-Z][1-9][0-9]*", ref)
                and location["line"] == int(ref[1:])
                and location["file"].startswith("src/") and location["symbol"]):
            raise ValueError(ref)
    ids = {item["id"] for item in entries}
    objects = {item["id"] for item in entries if item["category"] in ("plant", "zombie")}
    if len(ids) != len(entries):
        raise ValueError("duplicate id")
    for item in entries:
        if not (re.fullmatch(r"[a-z]+\.[a-z_]+", item["id"])
                and item["category"] == item["id"].split(".")[0]
                and item["mode"] == MODE and item["status"] in STATUS
                and item["access"] in ("direct", "computed", "estimate", "hidden")
                and item["kind"] in ("native", "derived", "unknown")
                and item["objects"] and set(item["objects"]) <= objects
                and len(item["objects"]) == len(set(item["objects"]))
                and item["sources"] and set(item["sources"]) <= sources.keys()):
            raise ValueError(item["id"])
        if item["id"] not in objects:
            if not (item["when"] and item["effect"] and
                    (item["status"] == "verified" or item["limit"])):
                raise ValueError(item["id"])
        else:
            prerequisite = item["values"].get("prerequisite")
            if (item["objects"] != [item["id"]] or not set(item["coverage"].values()) <= set(STATUS)
                    or prerequisite and (prerequisite not in objects or not prerequisite.startswith("plant."))):
                raise ValueError(item["id"])


class Knowledge:
    def __init__(self):
        self.manifest = read("manifest.json")
        if set(self.manifest["sha256"]) != {"catalog.json", "rules.json", "sources.json", "facets.json"}:
            raise ValueError("incomplete manifest")
        for name, digest in self.manifest["sha256"].items():
            if sha256((ROOT / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"{name} differs from manifest")
        self.sources = read("sources.json")
        entries = read("catalog.json") + read("rules.json")
        self.facets = read("facets.json")
        for e in entries:
            if e["id"] in self.facets:
                facet = self.facets[e["id"]]
                e["objects"].extend(facet.get("objects", []))
                if not (facet["question"] and set(facet.get("sources", [])) <= self.sources.keys()
                        and ("confirmed" in facet) == (e["status"] == "partial")):
                    raise ValueError(e["id"])
                e["facet"] = dict(facet, status="verified" if "confirmed" in facet else "pending",
                                  sources=sorted(set(e["sources"] + facet.get("sources", []))))
        validate(entries, self.sources)
        self.entries = {e["id"]: e for e in entries}

    def query(self, *, subject=None, id=None, mode=None, category=None, status=None):
        filters = dict(id=id, mode=mode, category=category, status=status)
        return [e for e in self.entries.values()
                if (subject is None or subject in e["objects"])
                and all(v is None or e[k] == v for k, v in filters.items())]

    def sunflower(self, ticks, collected=0):
        """New ordinary plant, effective production updates only, no balance cap."""
        if any(type(x) is not int or x < 0 for x in (ticks, collected)):
            raise ValueError("expected nonnegative integer ticks and token count")
        p = self.entries["economy.production"]["values"]
        cost = self.entries["plant.sunflower"]["values"]["base_sun"]
        unit = self.entries["economy.payment"]["values"]["normal_sun"]
        bounds = []
        for i in (1, 0):
            first, repeat = p["first_ticks"][i], p["repeat_ticks"][i]
            bounds.append(0 if ticks < first else 1 + (ticks - first) // repeat)
        if collected > bounds[1]:
            raise ValueError("more tokens than possible")
        return dict(produced_range=bounds, net_if_all_collected=[n * unit - cost for n in bounds],
                    net_for_supplied_collection=collected * unit - cost)

    def upgrade_price(self, subject, count):
        """Sun for the upgrade card alone, given non-dead entities of the same type."""
        plant = self.entries[subject]["values"]
        if not plant.get("prerequisite") or type(count) is not int or count < 0:
            raise ValueError("expected an upgrade and a nonnegative entity count")
        return plant["base_sun"] + count * self.entries["economy.price"]["values"]["per_entity_sun"]

    def covers(self, umbrella, origin):
        """Caller supplies an eligible umbrella and actual target origin (row, col)."""
        r = self.entries["interaction.umbrella"]["values"]["radius_cells"]
        return max(abs(umbrella[0] - origin[0]), abs(umbrella[1] - origin[1])) <= r

    def pool_cells(self):
        area = self.entries["spawn.pool"]["values"]
        return {(r, c) for r in area["rows"] for c in area["cols"]}
