"""Offline checks for the published review. Source verification also runs with local logs."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from review_loadouts import SOURCES, collect, dump, render


ROOT = Path(__file__).resolve().parents[2]
REVIEW = Path(__file__).with_name("diagnostics") / "pool_review.json"


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(REVIEW.read_text(encoding="utf-8"))

    def test_offline_page(self):
        self.assertEqual(json.loads(dump(self.data)), self.data)
        page = render(self.data)
        payload = page.split('id="review-data">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(payload), self.data)
        self.assertNotIn("fetch(", page)
        self.assertNotIn("<script src=", page)
        self.assertNotIn("</script><script>bad", render(dict(self.data, extra="</script><script>bad")))

    def test_history_and_confirmed_decks(self):
        runs = {run["task"]: run for run in self.data["runs"]}
        self.assertEqual(list(runs), [task for task, _ in SOURCES])
        self.assertEqual(runs["015"]["controller"], "fixed")
        failed = runs["016"]
        self.assertEqual(failed["result"]["reason"], "cli_version")
        self.assertEqual(failed["decks"], [])
        self.assertIsNone(failed["cli_version"])
        for run in runs.values():
            self.assertIn("initial", run["frames"][0]["labels"])
            self.assertIn("last", run["frames"][-1]["labels"])
            for frame in run["frames"]:
                idx = frame["deck_index"]
                self.assertEqual(frame["slots"], [] if idx is None else run["decks"][idx]["order"])
                if "choice_index" in frame:
                    self.assertIsNone(idx)
                    self.assertEqual(frame["phase"], "seed_selection")
                    self.assertLess(frame["line"], run["decks"][frame["choice_index"]]["line"])
            old = {}
            for deck in run["decks"]:
                new = {seed: i for i, seed in enumerate(deck["order"])}
                self.assertEqual(len(new), 10)
                self.assertEqual(deck["previous"], list(old))
                self.assertEqual(set(deck["removed"]), old.keys() - new.keys())
                self.assertEqual(set(deck["added"]), new.keys() - old.keys())
                self.assertEqual(deck["moved"], {s: [old[s], new[s]] for s in old.keys() & new.keys()
                                                  if old[s] != new[s]})
                old = new

    @unittest.skipUnless(all((ROOT / "logs" / name).exists() for _, name in SOURCES),
                         "Full game logs are local only")
    def test_source_lines(self):
        self.assertEqual(collect(ROOT / "logs"), self.data)
        for run in self.data["runs"]:
            path = ROOT / run["source"]
            lines = {f["line"] for f in run["frames"]}
            lines.update(f["plant_action"]["line"] for f in run["frames"] if "plant_action" in f)
            for d in run["decks"]:
                lines.update((d["line"], d["confirmed_line"]))
            digest = sha256()
            source = {}
            with path.open("rb") as stream:
                for n, row in enumerate(stream, 1):
                    digest.update(row)
                    if n in lines:
                        source[n] = json.loads(row)
            self.assertEqual(digest.hexdigest(), run["sha256"])
            states = {n: row.get("initial", row.get("observation")) for n, row in source.items()}
            for deck in run["decks"]:
                if run["controller"] != "fixed":
                    action = source[deck["line"]]["action"]
                    self.assertEqual(action["type"], "select_seeds")
                    self.assertEqual(deck["order"], [p["seed"] for p in action["seeds"]])
                bank = states[deck["confirmed_line"]]["seed_packets"]
                self.assertEqual(deck["order"], [p["seed"] for p in bank])
            for frame in run["frames"]:
                obs = states[frame["line"]]
                if "plant_action" in frame:
                    plant = frame["plant_action"]
                    self.assertEqual(source[plant["line"]]["action"], dict(type="plant", row=plant["row"],
                                                                           col=plant["col"], slot=plant["slot"]))
                    self.assertEqual(run["decks"][frame["deck_index"]]["order"][plant["slot"]], plant["seed"])
                for field in ("phase", "tick", "revision", "wave", "sun"):
                    self.assertEqual(frame[field], obs[field])
                self.assertEqual(frame["stage"], obs["survival_stage"])
                self.assertEqual(obs["board"]["terrain"], [[t] * 9 for t in run["terrain"]])
                self.assertEqual(frame["slots"], [p["seed"] for p in obs["seed_packets"]])
                expected = {p["id"]: (p["row"], p["col"], p["type"], p["hp"]) for p in obs["plants"]}
                for r, c, layer, seed, hp, uid in frame["plants"]:
                    self.assertEqual(expected.pop(uid), (r, c, seed, hp))
                    self.assertEqual(obs["board"]["occupancy"][r][c][layer], uid)
                self.assertFalse(expected)
