"""Offline checks for the published review. Source verification also runs with local logs."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from review_loadouts import SOURCES, collect, dump, read_snapshots, render
from read_trajectory import label
from summarize_survival import prices


ROOT = Path(__file__).resolve().parents[2]
REVIEW = Path(__file__).with_name("diagnostics") / "pool_review.json"


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read_snapshots([REVIEW.with_name("pool_review_038.json"),
                                   REVIEW.with_name("pool_review_036.json"),
                                   REVIEW.with_name("pool_review_035-2.json"), REVIEW])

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
            parent = run.get("continuation", {}).get("parent")
            old = {seed: i for i, seed in enumerate(parent["previous"])} if parent else {}
            for deck in run["decks"]:
                new = {seed: i for i, seed in enumerate(deck["order"])}
                self.assertEqual(len(new), 10)
                self.assertEqual(deck["previous"], list(old))
                self.assertEqual(set(deck["removed"]), old.keys() - new.keys())
                self.assertEqual(set(deck["added"]), new.keys() - old.keys())
                self.assertEqual(deck["moved"], {s: [old[s], new[s]] for s in old.keys() & new.keys()
                                                  if old[s] != new[s]})
                old = new

    def test_checkpoint_provenance(self):
        sources = {}
        for run in reversed(self.data["runs"]):
            if not run["task"].startswith(("022", "023", "024", "025", "028", "029", "030", "031", "033", "034", "035", "036", "038")):
                self.assertNotIn("continuation", run)
                continue
            trace = run["continuation"]
            first, last = run["frames"][0], run["frames"][-1]
            self.assertEqual(first["wave"]["flags_completed"], trace["start_flags"])
            self.assertEqual(last["wave"]["flags_completed"], trace["start_flags"] + trace["added_flags"])
            for receipt in trace["saves"]:
                frame = run["frames"][receipt["frame"]]
                self.assertEqual(receipt["boundary"]["revision"], frame["revision"])
                self.assertIn("保存成功（记忆警告）" if receipt.get("warnings") else "保存检查点", frame["labels"])
                sources[receipt["id"]] = run, frame
            parent = trace["parent"]
            if parent:
                if run["task"] == "022 · 恢复段":
                    self.assertEqual(trace.get("save_error"), "Invalid committed plan stage")
                    self.assertEqual(trace["saves"], [])
                    self.assertEqual(run["result"]["outcome"], "error")
                    self.assertIsNone(run["stage_memory"]["previews"][-1]["first_call"])
                original, boundary = sources[parent["id"]]
                self.assertEqual(parent["run_id"], original["run_id"])
                self.assertNotEqual(run["episode_id"], original["episode_id"])
                for key in ("stage", "revision", "wave", "tick", "sun", "mowers", "enemy_preview"):
                    self.assertEqual(first[key], boundary[key])
                self.assertIn("恢复起点", first["labels"])
                self.assertEqual(parent["previous"], original["decks"][-1]["order"])
                self.assertEqual(run["stage_memory"]["imported"]["intent"] if run["stage_memory"]["imported"]
                                 else None, original["stage_memory"]["changes"][-1]["intent"])

    def test_resume_actions_and_saves(self):
        runs = {r["task"].split(" · ")[0]: r for r in self.data["runs"]}
        self.check_resume(runs["023"], 2, 10)
        self.check_resume(runs["024"], 10, 20)
        self.check_resume(runs["025"], 20, 30)
        for task, version in (("028", "task026-v1"), ("029", "task028-v2")):
            self.check_resume(runs[task], 20, 26)
            self.assertEqual(runs[task]["continuation"]["parent"]["id"], runs["025"]["continuation"]["parent"]["id"])
            experience = runs[task]["action_experience"]
            self.assertEqual(experience["version"], version)
            self.assertEqual(sha256(experience["text"].encode()).hexdigest(), experience["text_sha256"])
        self.assertNotIn("action_experience", runs["025"])
        for branch, previous in (("v1", "028"), ("v2", "029")):
            run = runs["030-" + branch]
            self.check_resume(run, 20, 22)
            self.assertEqual(run["source"], f"logs/task030/{branch}/game.jsonl")
            self.assertEqual(run["action_experience"], runs[previous]["action_experience"])
            self.assertEqual(run["continuation"]["parent"], runs[previous]["continuation"]["parent"])
        self.assertNotEqual(runs["030-v1"]["episode_id"], runs["030-v2"]["episode_id"])
        self.check_resume(runs["031"], 10, 22)
        self.assertEqual(runs["031"]["action_experience"], runs["028"]["action_experience"])
        self.check_resume(runs["033"], 10, 16)
        self.assertEqual(runs["033"]["continuation"]["parent"], runs["031"]["continuation"]["parent"])
        self.assertEqual(runs["033"]["action_experience"], runs["031"]["action_experience"])
        self.check_resume(runs["034"], 0, 10)
        self.assertNotIn("action_experience", runs["034"])
        self.assertNotIn("imported", runs["034"]["stage_memory"])
        self.assertEqual(runs["034"]["frames"][0]["plants"], [])
        resumed = runs["035"]
        self.check_resume(resumed, 10, 16)
        self.assertEqual(resumed["continuation"]["parent"]["id"], runs["034"]["continuation"]["saves"][-1]["id"])
        self.assertNotIn("action_experience", resumed)
        self.assertEqual(resumed["stage_memory"]["previews"], [dict(frame=0, first_call=1, previous_stage=None)])
        self.assertEqual(resumed["stage_memory"]["changes"], [])
        self.assertEqual(resumed["decks"], [])
        self.assertEqual(resumed["continuation"]["saves"], [])
        self.assertFalse(resumed["frames"][-1]["terminal"]["done"])
        result = resumed["result"]
        self.assertEqual((result["outcome"], result["reason"], result["model_calls"], result["steps"]),
                         ("error", "api_timeout", 1, 0))
        second = runs["035-2"]
        self.check_resume(second, 10, 16)
        self.assertEqual(second["continuation"]["parent"], resumed["continuation"]["parent"])
        self.assertEqual(second["formation_review"], resumed["formation_review"])
        self.assertEqual(second["stage_memory"]["imported"], resumed["stage_memory"]["imported"])
        self.assertNotEqual(second["run_id"], resumed["run_id"])
        self.assertNotIn("action_experience", second)
        self.assertEqual(second["decks"][0]["stage"], 5)
        continued = runs["036"]
        self.check_resume(continued, 16, 20)
        self.assertEqual(continued["continuation"]["parent"]["id"], second["continuation"]["saves"][-1]["id"])
        self.assertEqual(continued["formation_review"], second["formation_review"])
        self.assertNotIn("action_experience", continued)
        fresh = runs["038"]
        self.check_resume(fresh, 0, 10)
        self.assertEqual(fresh["formation_review"], runs["034"]["formation_review"])
        self.assertNotIn("imported", fresh["stage_memory"])
        self.assertEqual(fresh["frames"][0]["plants"], [])
        self.assertEqual(fresh["frames"][0]["sun"], {"balance": 50, "pending": 0})
        experience = fresh["action_experience"]
        self.assertEqual(experience["version"], "task037-v1")
        self.assertEqual(sha256(experience["text"].encode()).hexdigest(), experience["text_sha256"])
        for task in ("024", "025", "028", "029", "030-v1", "030-v2", "031", "033"):
            first = runs[task]["frames"][0]
            cannon = runs[task]["continuation"]["tracked_cannon"]
            self.assertIn([3, 3, "main", "cob_cannon", 144, cannon], first["plants"])

    def check_resume(self, run, start, cap):
        trace, result = run["continuation"], run["result"]
        self.assertEqual((trace["start_flags"], run["evaluation_flag_cap"]), (start, cap))
        self.assertEqual(bool(trace["parent"]), start > 0)
        first = previous = run["frames"][0]
        for frame in run["frames"]:
            steps = frame["confirmed"]
            self.assertEqual([s["step"] for s in steps], list(range(
                previous["revision"] - first["revision"] + 1, frame["revision"] - first["revision"] + 1)))
            self.assertEqual(sum(s["ticks"] for s in steps), frame["tick"] - previous["tick"])
            previous = frame
        self.assertEqual(previous["revision"] - first["revision"], result["steps"])
        if result["reason"] == "flag_limit":
            self.assertEqual([s["boundary"]["flags"] for s in trace["saves"]], list(range(start + 2, cap + 1, 2)))
            self.assertFalse(previous["terminal"]["done"])
            self.assertIsNone(run["stage_memory"]["previews"][-1]["first_call"])

    def test_formation_feedback(self):
        for task in ("033", "034", "035", "035-2", "036", "038"):
            with self.subTest(task=task):
                self.check_feedback(next(r for r in self.data["runs"] if r["task"] == task))

    def check_feedback(self, run):
        self.assertEqual(run["formation_review"]["version"], "pool-formation-v1")
        previous = None
        for entry in run["stage_memory"]["previews"]:
            now = run["frames"][entry["frame"]]
            if entry["first_call"] is None:
                self.assertNotIn("previous_stage", entry)
            elif previous is None:
                self.assertIsNone(entry["previous_stage"])
            else:
                delta = entry["previous_stage"]
                self.assertEqual(delta["stage"], previous["stage"])
                self.assertEqual(delta["ticks"], now["tick"] - previous["tick"])
                self.assertEqual([delta["sun_start"], delta["sun_end"]], [previous["sun"], now["sun"]])
                for col, frame in enumerate((previous, now)):
                    counts = {k: v[col] for k, v in delta["working"].items()}
                    self.assertEqual(sum(counts.values()), frame["working_count"])
                    self.assertEqual(delta["available_mowers"][col],
                                     sorted(r for r, state in frame["mowers"] if state == "available"))
            previous = now

    def test_manual_stop_after_save(self):
        run = next(r for r in self.data["runs"] if r["task"] == "031")
        result = run["result"]
        self.assertEqual((result["outcome"], result["reason"]), ("interrupted", "keyboard_interrupt"))
        self.assertEqual(result["model_calls"], result["steps"] + 1)
        saves = run["continuation"]["saves"]
        self.assertEqual([s["boundary"]["flags"] for s in saves], [12, 14, 16, 18])
        last = run["frames"][-1]
        self.assertGreater(last["tick"], saves[-1]["boundary"]["tick"])
        self.assertEqual(last["phase"], "playing")
        self.assertFalse(last["terminal"]["done"])

    def test_timeout_keeps_last_confirmation(self):
        run = next(r for r in self.data["runs"] if r["task"].startswith("025"))
        result = run["result"]
        self.assertEqual((result["outcome"], result["reason"]), ("error", "api_timeout"))
        self.assertEqual(result["model_calls"], result["steps"] + 1)
        self.assertEqual(run["cli_notice_calls"], [result["model_calls"]])
        self.assertEqual([s["boundary"]["flags"] for s in run["continuation"]["saves"]], [22, 24])
        last = run["frames"][-1]
        self.assertEqual((last["phase"], last["wave"]["flags_completed"]), ("playing", 25))
        self.assertFalse(last["terminal"]["done"])

    def test_confirmed_stage_memory(self):
        run, *older = [r for r in self.data["runs"] if "continuation" not in r]
        self.assertEqual((run["task"], run["controller"], run["engineering"]), ("021", "model", None))
        self.assertTrue(all("stage_memory" not in r for r in older))
        memory, frames = run["stage_memory"], run["frames"]
        self.assertEqual(memory["config"]["schema_version"], "stage-plan-v1")
        self.assertEqual([p["frame"] for p in memory["previews"]],
                         [i for i, f in enumerate(frames) if f["phase"] == "seed_selection"])
        if run["result"]["reason"] == "flag_limit":
            self.assertIsNone(memory["previews"][-1]["first_call"])
        previous = 0
        for change in memory["changes"]:
            self.assertTrue(change["committed"] and not change["cancelled"])
            self.assertGreater(change["frame"], previous)
            previous = change["frame"]
            f = frames[previous]
            self.assertEqual((change["revision"], change["tick"]), (f["revision"], f["tick"]))
            self.assertEqual(change["operation"] == "clear", change["intent"] is None)
            if change["intent"]:
                self.assertEqual(set(change["intent"]), {"target_lineup", "stage_goal", "build_order", "rethink_if"})
                self.assertTrue(all(1 <= len(t) <= 300 for t in change["intent"].values()))
        self.assertEqual(sum(c["action"] == "select_seeds" for c in memory["changes"]), len(run["decks"]))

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
                targets = [p[:4] + [p[-1]] for p in before["plants"]]
                targets.extend([p["row"], p["col"], p["type_layer"], p["type"], p["id"]]
                               for p in before.get("held", []) if p["occupied_layer"] is None)
                self.assertIn([event["row"], event["col"], event["layer"], event["seed"], event["target_id"]],
                              targets)
                self.assertNotIn(event["target_id"], [p["id"] for p in after.get("held", [])])
                self.assertNotIn(event["target_id"], [p[-1] for p in after["plants"]])
                if dig["replant_frame"] is not None:
                    new = frames[dig["replant_frame"]]
                    self.assertLess(after["line"], new["line"])
                    self.assertLessEqual(after["tick"], dig["replant_tick"])
                    for key in ("row", "col"):
                        self.assertEqual(new["plant_action"][key], event[key])
                    if "upgrade_frame" in dig:
                        upgrade = frames[dig["upgrade_frame"]]
                        self.assertGreater(upgrade["line"], new["line"])
                        before_upgrade = frames[dig["upgrade_frame"] - 1]
                        self.assertEqual(before_upgrade["revision"] + 1, upgrade["revision"])
                        self.assertIn(new["plant_action"]["plant_id"], [p[-1] for p in before_upgrade["plants"]])
                        self.assertNotIn(new["plant_action"]["plant_id"], [p[-1] for p in upgrade["plants"]])

    def test_full_plants(self):
        model, lab = [r for r in self.data["runs"] if r["task"].startswith("020")]
        self.assertEqual((model["agent"], model["plant_catalog"]), ("llm", "full49-v1"))
        self.assertEqual(lab["engineering"], "full_plants")
        self.assertTrue(any(z["side"] == "friendly" for f in lab["frames"] for z in f["zombies"]))
        self.assertTrue(any(p["imitated"] for f in lab["frames"] for p in f["plant_state"].values()))
        shot, = [f["cannon_event"] for f in lab["frames"] if "cannon_event" in f]
        self.assertEqual(shot["type"], "cob_fired")
        self.assertTrue(any(sum(p[-1] == shot["target_id"] for p in f["plants"]) == 2 for f in lab["frames"]))

    def test_endless_sources(self):
        model, fixture = [run for run in self.data["runs"] if run["task"].startswith("019")]
        self.assertEqual((model["task"], model["agent"], model["engineering"]), ("019", "llm", None))
        self.assertEqual((fixture["agent"], fixture["engineering"]), ("endless_test", "endless_boundaries"))
        self.assertEqual((fixture["result"]["reason"], fixture["result"]["model_calls"]), ("flag_limit", 0))
        marks = {key for f in fixture["frames"] for key in f["labels"]}
        self.assertTrue({"grabbed", "rising", "reoccupied", "redeye_gargantuar", "red_throw"} <= marks)
        for run in (model, fixture):
            self.assertEqual(run["evaluation_flag_cap"], 20)
            self.assertEqual(sum(run["action_counts"].values()), run["result"]["steps"])
            self.assertTrue(all(f["wave"]["target_flags"] is None for f in run["frames"]))
            self.assertNotEqual(run["result"]["outcome"], "won")
            for deck in run["decks"]:
                self.assertEqual({k: len(v) for k, v in deck.get("paid", {}).items()}, deck["planted"])
            if run["result"]["reason"] == "flag_limit":
                last = run["frames"][-1]
                self.assertEqual((last["phase"], last["stage"], last["terminal"]["done"]),
                                 ("seed_selection", 10, False))
                self.assertNotIn("choice_index", last)
                self.assertEqual(len(last["prices"]), 16)
                self.assertEqual(len(run["decks"]), 10)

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
            confirmed = [item for f in run["frames"] for item in f.get("confirmed", [])]
            confirmations, placements, updates = [], [], []
            offered = 0
            with path.open("rb") as stream:
                for n, row in enumerate(stream, 1):
                    digest.update(row)
                    if "shovels" in run:
                        record = json.loads(row)
                        if record["kind"] == "model_call":
                            proposal = record["plan_proposed"]
                        if record["kind"] == "decision":
                            action = record["action"]
                            before = record["before"]
                            offered += int(any(a["type"] == "shovel" for a in record["legal_actions"]))
                        if record["kind"] == "transition":
                            if confirmed:
                                item = confirmed[record["index"] - 1]
                                self.assertEqual((item["type"], item["ticks"]), (action["type"], record["executed_ticks"]))
                                if item["type"] == "plant":
                                    event, = record["events"]
                                    self.assertEqual((item["seed"], item["cost"], item["row"], item["col"]),
                                                     (label(event), event["cost_sun"], action["row"], action["col"]))
                                elif item["type"] == "collect_sun":
                                    sun, = (s for s in before["collectible_sun"] if s["id"] == action["id"])
                                    self.assertEqual(item["value"], sun["value_sun"])
                            update = record.get("plan_resolution")
                            if update and update["committed"]:
                                updates.append((n, update["call"], proposal if update["operation"] == "replace" else None))
                            confirmations.extend((n, e) for e in record["events"] if e["type"] == "shoveled")
                            if action["type"] == "plant":
                                placements.append((n, action["row"], action["col"]))
                    if n in lines:
                        source[n] = json.loads(row)
            self.assertEqual(updates, [(run["frames"][c["frame"]]["line"], c["call"], c["intent"])
                                       for c in run.get("stage_memory", {}).get("changes", [])])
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
                    self.assertEqual(deck["order"], [label(p) for p in action["seeds"]])
                bank = states[deck["confirmed_line"]]["seed_packets"]
                self.assertEqual(deck["order"], [label(p) for p in bank])
            for frame in run["frames"]:
                obs = states[frame["line"]]
                if "uncollected" in frame:
                    self.assertEqual(frame["uncollected"], sum(s["value_sun"] for s in obs["collectible_sun"]))
                if "plant_action" in frame:
                    plant = frame["plant_action"]
                    self.assertEqual(source[plant["line"]]["action"], dict(type="plant", row=plant["row"],
                                                                           col=plant["col"], slot=plant["slot"]))
                    self.assertEqual(run["decks"][frame["deck_index"]]["order"][plant["slot"]], plant["seed"])
                for field in ("phase", "tick", "revision", "wave", "sun"):
                    self.assertEqual(frame[field], obs[field])
                self.assertEqual(frame["stage"], obs["survival_stage"])
                self.assertEqual(obs["board"]["terrain"], [[t] * 9 for t in run["terrain"]])
                self.assertEqual(frame["slots"], [label(p) for p in obs["seed_packets"]])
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
                    if "held" in frame:
                        self.assertEqual(frame["held"], [p for p in obs["plants"] if p["bungee_state"] != "none"])
                        self.assertEqual(frame["working_count"], sum(p["working"] for p in obs["plants"]))
                        for p in frame["held"]:
                            self.assertFalse(p["working"])
                            if p["occupied_layer"] is None:
                                expected.pop(p["id"], None)
                        self.assertEqual(frame["prices"], prices(obs))
                        self.assertEqual(frame["terminal"], obs["terminal"])
                        if "plant_action" in frame:
                            event, = (e for e in source[frame["line"]]["events"] if e["type"] == "planted")
                            self.assertEqual(frame["plant_action"]["cost_sun"], -event["sun_delta"])
                            self.assertEqual(frame["plant_action"]["plant_id"], event["plant_id"])
                if "plant_state" in frame:
                    for p in obs["plants"]:
                        details = frame["plant_state"][p["id"]]
                        self.assertEqual(details, {k: p[k] for k in details})
                        if p["occupied_layer"] is None:
                            expected.pop(p["id"], None)
                    links = {(r,c,k,v) for r,row in enumerate(obs["board"]["occupancy"])
                             for c,cell in enumerate(row) for k,v in cell.items() if v}
                    self.assertEqual(links, {(r,c,k,v) for r,c,k,_,_,v in frame["plants"]})
                for r, c, layer, seed, hp, uid in frame["plants"]:
                    if frame.get("plant_state", {}).get(uid, {}).get("width") == 2 and uid not in expected:
                        self.assertEqual(obs["board"]["occupancy"][r][c-1][layer], uid)
                        continue
                    self.assertEqual(expected.pop(uid), (r, c, seed, hp))
                    self.assertEqual(obs["board"]["occupancy"][r][c][layer], uid)
                self.assertFalse(expected)
