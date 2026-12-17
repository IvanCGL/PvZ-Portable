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

    def test_shovel_snapshots(self):
        runs = {r["task"]: r for r in self.data["runs"]}
        for key in ("015", "016", "016 · 01", "016 · 02", "016B"):
            self.assertNotIn("shovels", runs[key])
        self.assertEqual(len(runs["017 · 草地"]["shovels"]), 1)
        self.assertEqual(len(runs["017 · 分层"]["shovels"]), 9)
        self.assertIn("shovels", runs["017"])
        for run in runs.values():
            frames = run["frames"]
            for dig in run.get("shovels", []):
                event = dig["event"]
                before, after = (frames[dig[k]] for k in ("before_frame", "after_frame"))
                self.assertEqual(before["tick"], event["tick"])
                self.assertEqual(after["tick"], before["tick"] + dig["executed_ticks"])
                self.assertEqual(after["revision"], before["revision"] + 1)
                self.assertEqual(after["line"], dig["line"])
                self.assertIn([event["row"], event["col"], event["layer"], event["seed"], event["target_id"]],
                              [p[:4] + [p[-1]] for p in before["plants"]])
                self.assertNotIn(event["target_id"], [p[-1] for p in after["plants"]])
                if dig["replant_frame"] is not None:
                    new = frames[dig["replant_frame"]]
                    self.assertLess(after["line"], new["line"])
                    self.assertLessEqual(after["tick"], dig["replant_tick"])
                    for key in ("row", "col"):
                        self.assertEqual(new["plant_action"][key], event[key])

    def test_hard_archive_sources(self):
        runs = {r["task"]: r for r in self.data["runs"]}
        win = runs["018C"]
        self.assertEqual(win["source"], "logs/task018b/game.jsonl")
        self.assertEqual((win["agent"], win["controller"], win["engineering"]), ("llm", "model", None))
        final = win["frames"][-1]
        self.assertEqual((final["phase"], final["wave"]["flags_completed"], final["wave"]["target_flags"]),
                         ("won", 10, 10))
        self.assertEqual([d["observed_diggers"] for d in win["decks"]], [0, 0, 8, 0, 19])
        self.assertEqual(sum(win["action_counts"].values()), win["result"]["steps"])
        self.assertEqual(win["action_counts"]["shovel"], len(win["shovels"]))
        self.assertEqual(runs["018 · 边界"]["engineering"], "hard_boundaries")
        for task, reason in (("018", "permission"), ("018 · 补跑 01", "api_transport")):
            self.assertEqual(runs[task]["result"]["reason"], reason)
            self.assertEqual(runs[task]["frames"][-1]["phase"], "playing")
            self.assertNotIn("cli_notice_calls", runs[task])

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
            confirmations, placements = [], []
            offered = 0
            with path.open("rb") as stream:
                for n, row in enumerate(stream, 1):
                    digest.update(row)
                    if "shovels" in run:
                        record = json.loads(row)
                        if record["kind"] == "decision":
                            action = record["action"]
                            offered += int(any(a["type"] == "shovel" for a in record["legal_actions"]))
                        if record["kind"] == "transition":
                            confirmations.extend((n, e) for e in record["events"] if e["type"] == "shoveled")
                            if action["type"] == "plant":
                                placements.append((n, action["row"], action["col"]))
                    if n in lines:
                        source[n] = json.loads(row)
            self.assertEqual(confirmations, [(d["line"], d["event"]) for d in run.get("shovels", [])])
            self.assertEqual(offered, run.get("shovel_offers", 0))
            for dig in run.get("shovels", []):
                event = dig["event"]
                first = next((n for n, r, c in placements if n > dig["line"]
                              and (r, c) == (event["row"], event["col"])), None)
                frame = dig["replant_frame"]
                self.assertEqual(first, None if frame is None else run["frames"][frame]["line"])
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
                if "zombies" in frame:
                    self.assertEqual(frame["zombies"], obs["zombies"])
                    self.assertEqual(frame["features"], obs["board"]["features"])
                    self.assertEqual(frame["mowers"], [[m["row"], m["state"]] for m in obs["mowers"]])
                    self.assertEqual(frame["residues"], [p for p in obs["plants"] if p["state"] == "squished"])
                    if obs["phase"] == "seed_selection":
                        self.assertEqual(frame["enemy_preview"], obs["seed_selection"]["enemy_preview"])
                        if "choice_index" in frame:
                            self.assertEqual(run["decks"][frame["choice_index"]]["enemy_preview"], frame["enemy_preview"])
                    for p in frame["residues"]:
                        expected.pop(p["id"])
                for r, c, layer, seed, hp, uid in frame["plants"]:
                    self.assertEqual(expected.pop(uid), (r, c, seed, hp))
                    self.assertEqual(obs["board"]["occupancy"][r][c][layer], uid)
                self.assertFalse(expected)
