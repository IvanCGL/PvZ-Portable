"""No backend, game process or private trajectories required."""
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from knowledge import Knowledge, MODE, validate
from pvz_ai.protocol import ENDLESS_TYPES, FULL_SEEDS, COPY_TARGETS


class MechanicsTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kb = Knowledge()
        cls.values = {k: v["values"] for k, v in cls.kb.entries.items()}

    def test_catalog(self):
        plants = self.kb.query(category="plant")
        self.assertEqual([p["id"] for p in plants], ["plant." + s for s in FULL_SEEDS])
        self.assertEqual([p["values"]["enum"] for p in plants], list(range(49)))
        self.assertEqual({z["id"] for z in self.kb.query(category="zombie")},
                         {"zombie." + s for s in ENDLESS_TYPES})
        self.assertEqual([p["id"] for p in plants if p["values"]["enum"] <
                          self.values["plant.gatling_pea"]["enum"]], ["plant." + s for s in COPY_TARGETS])
        self.assertEqual(self.values["plant.cob_cannon"]["prerequisite"], "plant.kernel_pult")
        self.assertTrue(self.values["plant.sun_shroom"]["nocturnal"])
        self.assertEqual(self.values["zombie.redeye_gargantuar"]["first_wave"], 15)

    def test_integrity(self):
        for key, replacement in [("sources", ["Z99999"]), ("objects", ["plant.invalid"]),
                                 ("status", "maybe"), ("id", "plant.sunflower")]:
            entries = deepcopy(list(self.kb.entries.values()))
            entries[-1][key] = replacement
            with self.assertRaises(ValueError):
                validate(entries, self.kb.sources)

    def test_query(self):
        filters = dict(subject="plant.umbrella_leaf", category="interaction", mode=MODE)
        self.assertEqual([e["id"] for e in self.kb.query(**filters, status="verified")],
                         ["interaction.umbrella"])
        self.assertEqual(self.kb.query(**filters, status="pending")[0]["kind"], "unknown")
        self.assertEqual(self.kb.query(id="attack.ball", status="partial")[0]["category"], "attack")
        self.assertFalse(self.kb.query(mode="adventure"))
        self.assertIn("attack.ball", {e["id"] for e in self.kb.query(subject="zombie.catapult")})
        self.assertEqual(self.kb.entries["plant.sunflower"]["coverage"]["upgrade_type"], "not_applicable")

    def test_sunflower(self):
        self.assertEqual(self.values["plant.sunflower"]["base_sun"], 50)
        self.assertEqual(self.values["economy.payment"]["normal_sun"], 25)
        self.assertEqual(self.values["plant.sunflower"]["launch_rate_ticks"], 2500)
        production = self.values["economy.production"]
        self.assertEqual(production["first_ticks"], [300, 1250])
        self.assertEqual(production["repeat_ticks"], [2350, 2500])
        f = self.kb.sunflower
        for t, bounds in [(299, [0, 0]), (300, [0, 1]), (1250, [1, 1]), (2649, [1, 1]),
                          (2650, [1, 2]), (3750, [2, 2]), (5000, [2, 3]), (6250, [3, 3])]:
            self.assertEqual(f(t)["produced_range"], bounds)
        for count, key in [(2, "second"), (3, "third")]:
            lo, hi = self.values["economy.break_even"][key + "_ticks"]
            self.assertEqual(f(lo)["produced_range"][1], count)
            self.assertEqual(f(hi)["produced_range"][0], count)
            self.assertEqual(f(hi, count)["net_for_supplied_collection"], (count - 2) * 25)
        self.assertEqual(f(3000, 1)["net_if_all_collected"], [-25, 0])
        self.assertEqual(f(3000, 1)["net_for_supplied_collection"], -25)
        self.assertEqual(f(6250)["net_for_supplied_collection"], -50)
        with self.assertRaises(ValueError):
            f(299, 1)

    def test_times_and_prices(self):
        self.assertEqual(self.values["plant.sunflower"]["refresh_ticks"] +
                         self.values["timing.packet"]["recharge_offset_ticks"], 751)
        self.assertEqual(self.values["timing.mine"]["arming_ticks"], 1500)
        self.assertEqual(self.values["timing.copy"]["wait_ticks"], 200)
        self.assertEqual(self.values["timing.cob"]["rearm_ticks"], 3000)
        self.assertEqual(self.kb.upgrade_price("plant.twin_sunflower", 2), 250)
        for seed, n in [("sunflower", 1), ("cob_cannon", -1)]:
            with self.assertRaises(ValueError):
                self.kb.upgrade_price("plant." + seed, n)

    def test_imp_envelope(self):
        xs, times = [], []
        for d in (140, 240):
            x, h, v, n = 600 - 133, 88, 0.5 * (d / 3) * 0.05, 0
            while h > 0:
                v -= 0.05
                h += v
                x -= 3
                n += 1
            xs.append(x)
            times.append(n)
        self.assertEqual(sorted(xs), self.values["movement.imp_window"]["sprite_x_px"])
        self.assertEqual(times, self.values["movement.imp_window"]["flight_ticks"])

    def test_task038(self):
        data = Path(__file__).with_name("diagnostics") / "pool_review_038.json"
        run, = json.loads(data.read_text(encoding="utf-8"))["runs"]
        self.assertEqual((run["task"], run["mode"]), ("038", MODE))
        self.assertEqual(self.kb.pool_cells(), {(r, c) for r in (2, 3) for c in range(5, 9)})
        self.assertTrue(self.kb.covers((4, 5), (3, 4)))
        self.assertFalse(self.kb.covers((4, 5), (3, 3)))
        checkpoints = {}
        lower_ids = set()
        for frame in run["frames"]:
            cobs, leaves = defaultdict(set), set()
            for r, c, layer, name, hp, uid in frame["plants"]:
                if name == "cob_cannon":
                    cobs[uid].add((r, c))
                elif name == "umbrella_leaf":
                    leaves.add((r, c))
            origins = set()
            for uid, cells in cobs.items():
                row, col = min(cells)
                self.assertEqual(cells, {(row, col), (row, col + 1)})
                origins.add((row, col))
                if row == 3:
                    lower_ids.add(uid)
                    self.assertEqual(cells & self.kb.pool_cells(), {(3, 5)})
                elif row == 2:
                    self.assertFalse(cells & self.kb.pool_cells())
            if frame["phase"] == "seed_selection":
                covered = {o for o in origins if any(self.kb.covers(u, o) for u in leaves)}
                checkpoints[frame["wave"]["flags_completed"]] = len(origins), covered
                self.assertEqual(self.kb.upgrade_price("plant.cob_cannon", len(cobs)),
                                 frame["prices"]["cob_cannon"])
        self.assertEqual(len(lower_ids), 2)
        self.assertEqual(checkpoints[8], (6, {(3, 4)}))
        self.assertEqual(checkpoints[10], (5, set()))
