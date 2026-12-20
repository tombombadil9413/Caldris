"""Proving Grounds acceptance tests. They drive pg.py exactly as the DM session does."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PG = Path(__file__).resolve().parents[1]
ROOT = PG.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(PG))
import build_campaign  # noqa: E402

WAYFARER = "pg.pc.wayfarer"
SPELL_CHECK = ["somatic", "mental", "authored target and limitations satisfied"]


class Env(unittest.TestCase):
    start_zip = None
    build_dir = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.build_dir = Path(cls.tmp.name) / "build"
        build_campaign.build(cls.build_dir)
        cls.start_zip = next(cls.build_dir.glob("*-start.zip"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        (Path(self.home.name) / "saves").mkdir()
        (Path(self.home.name) / "saves" / self.start_zip.name).write_bytes(self.start_zip.read_bytes())
        self.pg("start")

    def run_pg(self, *args, home=None):
        env = {**os.environ, "PG_HOME": home or self.home.name}
        return subprocess.run([sys.executable, str(PG / "pg.py"), *map(str, args)], capture_output=True, text=True, env=env)

    def pg(self, *args, home=None):
        r = self.run_pg(*args, home=home)
        self.assertEqual(r.returncode, 0, r.stderr or r.stdout)
        return json.loads(r.stdout)

    def pg_fail(self, *args):
        r = self.run_pg(*args)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        return json.loads(r.stderr)["error"]

    def act(self, tx, actions):
        return self.pg("act", tx, json.dumps(actions))

    def sheet(self, who=WAYFARER):
        return self.pg("sheet", who)


class Content(Env):
    def test_requested_slice_dimensions(self):
        world = json.loads((PG / "pack/world.json").read_text())
        cast = json.loads((PG / "pack/cast.json").read_text())
        self.assertEqual(len(world["places"]), 6)
        self.assertEqual(len(cast["npcs"]), 8)
        self.assertEqual(len(world["factions"]), 3)
        self.assertEqual(len(world["narratives"]), 3)
        # Six places form one connected graph.
        seen, todo = set(), [world["places"][0]["id"]]
        while todo:
            node = todo.pop()
            if node in seen:
                continue
            seen.add(node)
            for r in world["routes"]:
                if node in (r["a"], r["b"]):
                    todo += [r["a"], r["b"]]
        self.assertEqual(seen, {p["id"] for p in world["places"]})

    def test_every_npc_belongs_to_a_place_and_every_faction_member_exists(self):
        world = json.loads((PG / "pack/world.json").read_text())
        cast = json.loads((PG / "pack/cast.json").read_text())
        places = {p["id"] for p in world["places"]}
        npcs = {n["id"] for n in cast["npcs"]}
        self.assertTrue(all(n["home"] in places for n in cast["npcs"] + cast["foes"]))
        for f in world["factions"]:
            self.assertTrue(set(f["members"]) <= npcs)
            self.assertIn(f["seat"], places)

    def test_no_confidential_campaign_content(self):
        for path in PG.rglob("*"):
            if path.is_file() and path.suffix in {".json", ".md", ".py", ".txt"} and "tests" not in path.parts:
                self.assertNotIn("hollow throne", path.read_text(errors="ignore").lower(), path)

    def test_scene_read_is_one_call_with_everything_needed(self):
        look = self.pg("look")
        self.assertEqual(look["scene"], "pg.place.marrow_ford")
        self.assertIn("Tamsin Reedwright", [p["name"] for p in look["present"]])
        self.assertEqual(look["pc"]["hp"], "32/32")
        self.assertLess(len(json.dumps(look)), 1500)
        self.assertNotIn("journal", look)
        dm = self.pg("look", "--dm")
        self.assertIn("due", dm)
        self.assertEqual(len(dm["due"]), 5)

    def test_engine_unchanged_since_m4_1(self):
        try:
            diff = subprocess.run(["git", "diff", "--stat", "5daa561", "--", "engine", "caldris.py"], cwd=ROOT, capture_output=True, text=True)
        except FileNotFoundError:
            self.skipTest("git unavailable")
        if diff.returncode != 0:
            self.skipTest("baseline commit not present")
        self.assertEqual(diff.stdout.strip(), "")


class Mechanics(Env):
    def test_combat_with_macros_audit_and_damage_reduction(self):
        self.pg("travel", "quay")
        self.assertIn("pg.foe.toll_thug_a", [p["id"] for p in self.pg("look")["present"]])
        self.assertEqual(self.sheet("pg.foe.toll_thug_a")["dr"], 1)
        self.act("f1", [{"x": "start_fight", "who": [WAYFARER, "pg.foe.toll_thug_a"]}])
        order = self.pg("q", "audit", "f1")["dice"][0]["terms"]
        self.assertIn(WAYFARER, order["actors"])
        for i in range(6):
            first = self.pg("q", "status")
            active = None
            for who, weapon in ((WAYFARER, "weapon.shortsword"), ("pg.foe.toll_thug_a", "weapon.cudgel")):
                target = "pg.foe.toll_thug_a" if who == WAYFARER else WAYFARER
                r = self.run_pg("act", f"f-r{i}-{who}", json.dumps([{"x": "atk", "by": who, "on": target, "w": weapon}, {"x": "end", "by": who}]))
                if r.returncode == 0:
                    active = who
                    break
            self.assertIsNotNone(active, first)
        audit = self.pg("q", "audit", next(r["id"] for r in reversed(
            [json.loads(line) for line in (Path(self.home.name) / "play/diagnostics.jsonl").read_text().splitlines()]) if r.get("id", "").startswith("f-r")))
        self.assertEqual(audit["transaction"]["request"]["actions"][0]["harm"]["dr"] in (0, 1), True)
        self.assertTrue(audit["dice"])

    def test_spell_cast_costs_affinity_discount_and_off_affinity_full_price(self):
        quote = lambda spell: self.pg("q", "cast-quote", json.dumps({"actor": WAYFARER, "spell": {"id": spell, "version": 1},
                                                                       "requirements": SPELL_CHECK, "distance_m": 4}))
        self.assertEqual(quote("radiance.sun_dart")["price_mp"], 1)
        self.assertEqual(quote("arcane.force_dart")["price_mp"], 2)
        before = self.sheet()["res"]["mp"]
        result = self.act("s1", [{"x": "cast", "by": WAYFARER, "sp": "radiance.mend", "on": WAYFARER}])
        self.assertEqual(before, "20/20")
        self.assertEqual(result["pc"]["mp"], "19/20")  # Mend is a Radiance spell: affinity price 1

    def test_concentration_effect_blocks_nothing_and_expires_on_the_clock(self):
        ward = {"x": "cast", "by": WAYFARER, "sp": "pg.spell.test_ward"}
        self.act("w1", [ward])
        self.assertEqual(len(self.pg("q", "concentration", WAYFARER)["maintained"]), 1)
        self.act("w2", [{"op": "advance", "seconds": 61}])
        self.assertEqual(self.pg("q", "concentration", WAYFARER)["maintained"], [])

    def test_commerce_at_a_remote_seller_requires_travel_and_settles_exactly(self):
        buy = [{"x": "buy", "by": WAYFARER, "from": "pg.npc.odrun_pell", "lines": [{"lot": "material.salt", "n": 5}]}]
        self.assertIn("present", self.pg_fail("act", "b0", json.dumps(buy)))
        self.pg("travel", "quay")
        cu = self.sheet()["cu"]
        r = self.act("b1", buy)
        self.assertEqual(r["outcomes"][0]["settled_copper"], 50)
        self.assertEqual(self.sheet()["cu"], cu - 50)
        self.assertEqual(self.sheet("pg.npc.odrun_pell")["cu"], 3630 + 50)  # seller received exactly the invoice
        self.assertIn("material.salt", [g["id"] for g in self.sheet()["gear"]] + [g["id"].split("/")[-1] for g in self.sheet()["gear"]])
        self.assertEqual(self.act("b1", buy)["replayed"], True)
        self.assertEqual(self.sheet()["cu"], cu - 50)
        other = [{"x": "buy", "by": WAYFARER, "from": "pg.npc.odrun_pell", "lines": [{"lot": "material.salt", "n": 1}]}]
        self.assertIn("different request", self.pg_fail("act", "b1", json.dumps(other)))

    def test_progression_xp_level_attribute_perk_and_skill(self):
        self.assertEqual(self.sheet()["pts"], {"attr": 0, "perk": 4})
        self.act("p1", [{"op": "award_xp", "actor": WAYFARER, "amount": 1500, "source": "pg.t.xp", "reason": "playtest award"}])
        s = self.sheet()
        self.assertEqual((s["level"], s["pts"]["attr"], s["pts"]["perk"]), (4, 1, 5))
        self.act("p2", [{"op": "raise_attribute", "actor": WAYFARER, "attribute": "STR", "points": 1}])
        self.assertEqual(self.sheet()["stats"]["STR"], 1)
        self.act("p3", [{"op": "buy_perk", "actor": WAYFARER, "entry": {"id": "pg.perk.attuned", "version": 1}}])
        self.assertTrue(self.sheet()["res"]["mp"].endswith("/24"))  # D03: raising a maximum keeps current MP
        self.act("p4", [{"op": "award_skill", "actor": WAYFARER, "skill": "Persuasion", "source": "pg.t.sk", "reason": "negotiation", "difficulty": "difficult"}])
        self.assertIn("p4", [json.loads(line).get("id") for line in (Path(self.home.name) / "play/diagnostics.jsonl").read_text().splitlines()])

    def test_scheduled_events_fire_in_order_and_decision_interrupts_travel(self):
        r = self.act("e1", [{"op": "advance", "seconds": 40 * 3600}])
        self.assertEqual([n["id"] for n in r["notices"]], ["pg.event.ferry_horn"])
        self.act("e2", [{"op": "advance", "seconds": 30 * 3600}])
        stop = self.pg("travel", "tarn")  # about 2.5 h on foot; hour 72 falls inside it
        self.assertTrue(stop["interrupted"])
        self.assertEqual(stop["decision"], "pg.event.brannoch_ultimatum")
        look = self.pg("look")
        self.assertEqual(look["scene"], "pg.place.marrow_ford")
        self.assertEqual(look["decision"]["id"], "pg.event.brannoch_ultimatum")
        self.assertIn("answer", self.pg_fail("travel"))
        self.act("e4", [{"op": "answer", "id": "pg.event.brannoch_ultimatum", "choice": "delay"}])
        done = self.pg("travel")
        self.assertEqual(done["arrived"], "pg.place.greywater_tarn")
        self.assertEqual(self.pg("look")["scene"], "pg.place.greywater_tarn")
        self.assertEqual(self.pg("verify")["ok"], True)

    def test_hidden_event_does_not_reach_player_notices(self):
        r = self.act("h1", [{"op": "advance", "seconds": 61 * 3600}])
        ids = [n["id"] for n in r["notices"]]
        self.assertNotIn("pg.event.ivo_moves_cargo", ids)
        self.assertIn("pg.event.lamp_dims", ids)
        self.assertEqual([e["id"] for e in r["dm_fired"]], ["pg.event.ivo_moves_cargo"])  # the DM, and only the DM, is told
        self.assertNotIn("ivo_moves_cargo", json.dumps(self.pg("look")))

    def test_rest_restores_resources(self):
        self.act("m1", [{"x": "cast", "by": WAYFARER, "sp": "arcane.force_dart", "on": "pg.npc.tamsin_reedwright", "dist": 4}])
        self.assertNotEqual(self.sheet()["res"]["mp"], "20/20")
        self.act("m2", [{"op": "rest", "actor": WAYFARER, "seconds": 28800, "safe": True}])
        self.assertEqual(self.sheet()["res"]["mp"], "20/20")


class Persistence(Env):
    def test_transaction_log_persists_and_audit_is_replayable(self):
        self.act("a1", [{"op": "dice", "count": 2, "sides": 6, "flat": 1, "reason": "audit probe", "public": True}])
        audit = self.pg("q", "audit", "a1")
        self.assertEqual(audit["transaction"]["request"]["id"], "a1")
        self.assertEqual(len(audit["dice"]), 1)

    def test_diagnostic_log_records_every_call_with_timing_and_errors(self):
        self.pg("look")
        self.pg_fail("travel", "nowhere-land")
        self.pg("verify")
        lines = [json.loads(line) for line in (Path(self.home.name) / "play/diagnostics.jsonl").read_text().splitlines()]
        calls = [r for r in lines if "cmd" in r]
        self.assertEqual([c["cmd"] for c in calls], ["look", "travel", "verify"])
        self.assertTrue(all("ms" in c and "t" in c for c in calls))
        self.assertFalse(calls[1]["ok"])
        stats = self.pg("stats")
        self.assertEqual(stats["calls"], 3)
        self.assertEqual(stats["errors"], 1)

    def test_save_restore_and_thread_rollover_preserve_everything(self):
        self.pg("travel", "quay")
        self.act("r1", [{"x": "buy", "by": WAYFARER, "from": "pg.npc.odrun_pell", "lines": [{"lot": "material.salt", "n": 3}]},
                        {"op": "award_xp", "actor": WAYFARER, "amount": 100, "source": "pg.t.r", "reason": "rollover"}])
        self.pg("note", "Bought salt from Odrun; he watched the tally door.")
        saved = self.pg("save", "rollover")
        self.assertTrue(saved["verified"])
        before = {"look": self.pg("look", "--dm"), "sheet": self.sheet(), "hand": self.pg("handoff")}
        home2 = tempfile.TemporaryDirectory()
        self.addCleanup(home2.cleanup)
        zips = sorted((Path(self.home.name) / "saves").glob("PG-r*-rollover.zip"))
        diag = zips[0].with_suffix(".diagnostics.jsonl")
        self.assertTrue(diag.exists())
        resumed = self.pg("resume", zips[0], diag, home=home2.name)
        self.assertEqual(resumed["rev"], saved["rev"])
        self.assertEqual(self.pg("look", "--dm", home=home2.name), before["look"])
        self.assertEqual(self.pg("sheet", WAYFARER, home=home2.name), before["sheet"])
        self.assertEqual(self.pg("handoff", home=home2.name)["journal"], before["hand"]["journal"])
        self.assertEqual(self.pg("verify", home=home2.name)["ok"], True)
        self.pg("act", "post-rollover", json.dumps([{"op": "advance", "seconds": 60}]), home=home2.name)
        self.assertEqual(self.pg("stats", home=home2.name)["calls"] > 5, True)  # diagnostics carried over

    def test_corrupt_save_is_rejected(self):
        self.pg("save", "x")
        z = next((Path(self.home.name) / "saves").glob("PG-r*-x.zip"))
        data = bytearray(z.read_bytes())
        data[len(data) // 2] ^= 0xFF
        bad = Path(self.home.name) / "bad.zip"
        bad.write_bytes(bytes(data))
        home2 = tempfile.TemporaryDirectory()
        self.addCleanup(home2.cleanup)
        r = self.run_pg("resume", bad, home=home2.name)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((Path(home2.name) / "play").exists())


if __name__ == "__main__":
    unittest.main()
