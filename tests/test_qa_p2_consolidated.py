"""Consolidated corrective pass for independent QA-P2-03 through QA-P2-08 (disposable synthetic saves only).

Each class reproduces one finding natively, then keeps the controls the correction must not disturb."""
import json
import unittest
from pathlib import Path

import test_m8_round2_b as r2
import test_stream_a_rituals as ritual_tests
import test_stream_a_zones as zt
from test_integration import CapturedDoseCheckpoint
from test_m61 import ready
from engine import atlas, catalogue_map as cm, characters as c, equipment as eq, kernel as k, professions, views, world

ROOT = Path(__file__).resolve().parents[1]


def only_new(cls):
    """Run only the tests this module defines, not the fixture base class's own tests again."""
    for base in cls.__mro__[1:]:
        for name in vars(base):
            if name.startswith("test_") and name not in vars(cls):
                setattr(cls, name, None)
    return cls


class Counted:
    """An RNG that serves fixed faces and counts every draw."""
    def __init__(self, *faces):
        self.faces, self.draws = iter(faces), 0

    def randint(self, low, high):
        self.draws += 1
        face = next(self.faces)
        assert low <= face <= high
        return face


def attempt(case, ident, actions, dice=None, *, dm=False):
    dice = dice or Counted()
    before = k.state(case.db)
    try:
        result = k.transact(case.db, dict(id=ident, expected_revision=before["revision"], actions=actions), dice, dm=dm)
    except ValueError as error:
        return dict(accepted=False, error=str(error), draws=dice.draws, unchanged=k.state(case.db) == before)
    return dict(accepted=True, draws=dice.draws, result=result, request=dict(id=ident, expected_revision=before["revision"],
                                                                              actions=actions))


@only_new
class TimedDecisionBarrier(r2.Round2):
    """QA-P2-03: a scheduled decision is a barrier between actions, and timed application is terminal."""

    def treated(self, due):
        self.make("npc")
        self.give("pc", "item.leather_boots", "boots")
        self.give("pc", "consumable.leather_wax", "wax")
        self.tx("schedule", actor=None, id="decision", due=k.state(self.db)["seconds"] + due, notice="Choose first",
                decision=True)
        wax = dict(op="use_item", actor="pc", lot="wax", target_lot="boots", safe=True, public=True)
        move = dict(op="transfer_item", actor="pc", lot="boots", count=1, new_lot="received", target="npc", public=True)
        return wax, move

    def test_no_later_action_commits_at_before_or_after_the_decision_second(self):
        for due, refusal in ((599, "application interrupted"), (600, "answer the pending decision first"),
                             (601, "advance is terminal")):
            with self.subTest(due=due):
                self.doCleanups(); self.setUp()
                wax, move = self.treated(due)
                before = (c.load(self.db, "pc"), c.load(self.db, "npc"))
                out = attempt(self, f"treat-move-{due}", [wax, move])
                self.assertFalse(out["accepted"])
                self.assertRegex(out["error"], refusal)
                self.assertTrue(out["unchanged"])
                self.assertEqual((c.load(self.db, "pc"), c.load(self.db, "npc")), before)

    def test_single_timed_application_stops_at_the_decision_and_holds_the_next_request(self):
        wax, move = self.treated(600)
        out = attempt(self, "treat", [wax])
        self.assertTrue(out["accepted"])
        self.assertEqual(k.state(self.db)["waiting"], "decision")                 # the decision stays visible
        self.assertIn("leather_wax_until", eq.lot(c.load(self.db, "pc"), "boots"))
        self.assertEqual(k.transact(self.db, out["request"], Counted()), out["result"])   # exact retry
        held = attempt(self, "move", [move])
        self.assertRegex(held["error"], "answer the pending decision first")
        self.assertTrue(held["unchanged"])

    def test_instantaneous_use_and_ordinary_elapsed_time_are_unchanged(self):
        self.make("npc")
        self.give("pc", "item.leather_boots", "boots")
        self.give("pc", "item.leather_boots", "spare")
        moved = attempt(self, "two-moves", [
            dict(op="transfer_item", actor="pc", lot="spare", count=1, new_lot="gift", target="npc", public=True),
            dict(op="advance", seconds=30)], dm=True)
        self.assertTrue(moved["accepted"], moved)
        self.assertEqual(eq.identity(eq.lot(c.load(self.db, "npc"), "gift")), "gift")


@only_new
class ZoneTransit(zt.Zones):
    """QA-P2-04: a creature in transit is not at its stored origin for zone, area or hand-to-hand consumers."""

    def placed(self):
        self.caster(zt.VORTEX)
        pack = ready()
        later = k.state(self.db)["seconds"] + 86400
        pack["milestone"][0]["at"] = later
        pack["quest"][0]["deadline"]["at"] = later
        world.install(self.db, pack)
        for who in ("ev", "a", "b"):
            self.assertTrue(attempt(self, "locate-" + who, [dict(op="locate_fixture", actor=who, place="a")], dm=True)["accepted"])

    def depart(self, who="b"):
        self.placed()
        out = attempt(self, "depart-" + who, [dict(op="travel", actor=who, route="ab", mode="walk", background=True)], dm=True)
        self.assertTrue(out["accepted"])
        self.op(dict(op="advance", seconds=10))
        self.assertEqual(atlas.presence(self.db, who)["kind"], "travel")
        self.assertEqual(c.load(self.db, who)["place"]["id"], "a")              # the stored origin still reads A

    def test_a_traveler_is_not_exposed_to_a_zone_at_the_origin(self):
        self.depart()
        self.op(dict(op="start_battle", actors=["ev", "a"], public=True), [20, 5])
        zone = self.cast(zt.VORTEX, [self.at("a")], [19, 1, 1])["zone"]
        hp = self.hp("b")
        out = attempt(self, "remote", [dict(op="zone_exposure", zone=zone, exposed=[self.at("b")], public=True)],
                      Counted(19, 1, 1), dm=True)
        self.assertEqual((out["accepted"], out["draws"], out["unchanged"], self.hp("b")),
                         (False, 0, True, hp))
        self.assertRegex(out["error"], "not at the zone's place")
        # Mixed declaration: one present and one traveler is refused whole, before any draw.
        mixed = attempt(self, "mixed", [dict(op="zone_exposure", zone=zone, exposed=[self.at("a"), self.at("b")],
                                             public=True)], Counted(19, 1, 1, 19, 1, 1), dm=True)
        self.assertEqual((mixed["accepted"], mixed["draws"]), (False, 0))
        self.assertIsNone(self.db.execute("SELECT 1 FROM zone_hit WHERE target='b'").fetchone())

    def test_a_traveler_is_not_present_for_an_area_cast_or_a_hand_transfer(self):
        self.depart()
        self.op(dict(op="start_battle", actors=["ev", "a"], public=True), [20, 5])
        mp = c.load(self.db, "ev")["resources"]["mp"]
        with self.assertRaisesRegex(ValueError, "different locations|no shared travel encounter|exposed creature is not present"):
            self.cast(zt.VORTEX, [self.at("a"), self.at("b")], [19, 1, 1, 19, 1, 1])
        self.assertEqual(c.load(self.db, "ev")["resources"]["mp"], mp)          # refused before payment

    def test_present_creatures_are_exposed_once_per_round_as_before(self):
        self.placed()
        self.op(dict(op="start_battle", actors=["ev", "a", "b"], tie_order=["ev", "a", "b"], public=True), [20, 10, 1])
        zone = self.cast(zt.VORTEX, [self.at("a")], [19, 1, 1])["zone"]
        self.next_round()
        self.assertEqual(self.expose(zone, [self.at("b")], [19, 1, 1])["targets"]["b"]["damage"], 2)
        with self.assertRaisesRegex(ValueError, "already exposed"):
            self.expose(zone, [self.at("b")], [19, 1, 1])


@only_new
class TransitTransfer(r2.Round2):
    def test_items_are_handed_only_to_a_creature_sharing_effective_presence(self):
        world.install(self.db, ready())
        self.make("npc")
        self.give("pc", "item.leather_boots", "boots")
        for who in ("pc", "npc"):
            self.assertTrue(attempt(self, "locate-" + who, [dict(op="locate_fixture", actor=who, place="a")], dm=True)["accepted"])
        self.assertTrue(attempt(self, "depart", [dict(op="travel", actor="npc", route="ab", mode="walk", background=True)],
                                dm=True)["accepted"])
        self.tx("advance", actor=None, public=None, seconds=10)
        out = attempt(self, "hand", [dict(op="transfer_item", actor="pc", lot="boots", count=1, new_lot="gift",
                                          target="npc", public=True)])
        self.assertRegex(out["error"], "different locations|no shared travel encounter|recipient not at same place")
        self.assertTrue(out["unchanged"])


@only_new
class ReservedVoluntarySpend(ritual_tests.Rituals):
    """QA-P2-05: a voluntary spend is bounded by spendable MP while a ritual reserves part of it."""

    def test_spend_into_the_reservation_is_refused_and_free_mana_still_spends(self):
        self.druid()
        self.make("ally")
        reserved = self.begin("druid", ritual_tests.RECOVERY, "ally")["reserved_mp"]
        free = c.spendable_mp(c.load(self.db, "druid"))
        before = self.mp("druid")
        with self.assertRaisesRegex(ValueError, "insufficient unreserved mana"):
            self.op(dict(op="spend_resource", actor="druid", pool="mp", amount=free + 1, reason="Synthetic"))
        self.assertEqual((self.mp("druid"), c.load(self.db, "druid")["ritual"]["cost"]), (before, reserved))
        self.op(dict(op="spend_resource", actor="druid", pool="mp", amount=free, reason="Synthetic"))
        self.assertEqual(self.mp("druid"), reserved)
        out = self.go("druid", 1800)
        self.assertEqual(out["ritual"], "completed")                            # the reservation still pays once

    def test_without_a_ritual_all_current_mana_spends(self):
        self.druid()
        current = self.mp("druid")
        self.op(dict(op="spend_resource", actor="druid", pool="mp", amount=current, reason="Synthetic"))
        self.assertEqual(self.mp("druid"), 0)


@only_new
class KeeperBoundCharge(r2.Round2):
    """QA-P2-06: bound charging follows the authored Reservoir Keeper percentage, like the ordinary path."""

    def keeper(self):
        from engine.perk_review import import_review
        import_review(self.db, ROOT / "review/Caldris-Perks-v0.1.zip")
        key = {"id": "perk.spi.reservoir_keeper", "version": 1}
        row = c.record(self.db, key, {"perk"})
        stats = {n: max(v, row["natural_minima"].get(n, v)) for n, v in c.load(self.db, "pc")["stats"].items()}
        self.document("pc", lambda a: a.update(xp=6000, stats=stats))
        self.tx("buy_perk", public=None, entry=key)

    def charge(self, amount):
        start, mp = k.state(self.db)["seconds"], c.load(self.db, "pc")["resources"]["mp"]
        out = self.tx("charge_bound_reservoir", lot="store", amount=amount)
        after = c.load(self.db, "pc")
        return (k.state(self.db)["seconds"] - start, out["transferred"], mp - after["resources"]["mp"],
                eq.lot(after, "store")["bound_mp"]["stored"])

    def test_keeper_charges_one_mp_in_forty_seconds_and_conserves_mana(self):
        self.reservoir()
        self.assertEqual(self.charge(1), (60, 1, 1, 1))                         # non-Keeper control
        self.keeper()
        self.assertEqual(self.charge(1), (40, 1, 1, 2))

    def test_an_interrupted_keeper_charge_accrues_only_whole_earned_mp(self):
        self.reservoir()
        self.keeper()
        self.tx("schedule", actor=None, id="stop", due=k.state(self.db)["seconds"] + 50, notice="Stop", decision=True)
        self.assertEqual(self.charge(2), (50, 1, 1, 1))                         # 50 s at 150% earns one whole MP


@only_new
class CaptureDisclosure(CapturedDoseCheckpoint):
    """QA-P2-07: inventory projects the dose's mana; maker and project stay in the save for reconciliation."""

    def test_a_received_dose_shows_its_mana_but_not_its_maker_or_project(self):
        lot = self.finished()
        self.make("npc")
        self.make("collector")
        self.tx("transfer_item", lot=lot, count=1, new_lot="resale", target="npc")
        self.tx("transfer_item", actor="npc", lot="resale", count=1, new_lot="gift", target="collector")
        data = views.view(self.db, dict(view="inventory", viewer="collector", args={}))
        row = next(r for r in data["data"]["lots"] if r["lot"] == "gift")
        self.assertEqual(row["capture"], {"mp": 12})
        self.assertNotIn("pc", json.dumps(data))
        self.assertEqual(eq.lot(c.load(self.db, "collector"), "gift")["capture"],
                         dict(mp=12, maker="pc", project="capture"))
        from engine import portable
        portable.validate(self.db)                                              # reconciliation still sees it


class LedgerDispatch(unittest.TestCase):
    """QA-P2-08: the generator credits installed dispatch paths and keeps acquisition separate."""

    ROWS = {
        "alchemy.mana_crystal": None, "alchemy.mana_elixir": None,
        "consumable.mana_crystal": "P2.captured-dose", "consumable.mana_elixir": "P2.captured-dose",
        "consumable.fire_burst": "B1.area-dose", "consumable.freeze_burst": "B1.area-dose",
        "consumable.starfire_ampoule": "B1.area-dose", "consumable.endurance_elixir": "B5.endurance",
        "consumable.repair_resin": "P1.repair-catalyst",
    }

    def test_installed_paths_are_not_listed_as_staged(self):
        rows = {r["id"]: r for r in json.loads((ROOT / "review/m8/ledger.json").read_text())}
        for ident, handler in self.ROWS.items():
            with self.subTest(ident=ident):
                row = rows[ident]
                self.assertIn(row["status"], ("mapped", "tested"))
                if handler:
                    self.assertEqual((row["family_handler"], row["executable"]), (handler, True))
                    self.assertTrue(row["restrictions"]["use"])
                    self.assertTrue(row["acquisition"].startswith("manufacture (alchemy."))
        self.assertIn("DM adjudication", rows["consumable.fire_burst"]["restrictions"]["use"])
        self.assertIn("P3-OTHER", rows["consumable.endurance_elixir"]["blocked"].values())

    def test_classification_follows_the_engine_dispatch_tables(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("ledger_gen", ROOT / "review/m8/ledger.py")
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        for ident in cm.AREA_DOSES:
            self.assertEqual(gen.dispatch_consumable(ident)[0], "B1.area-dose")
        for ident in cm.CAPTURE_FORMULAS:
            self.assertEqual(gen.dispatch_consumable(ident.replace("alchemy.", "consumable.", 1))[0], "P2.captured-dose")
        self.assertEqual(gen.dispatch_consumable(professions.ENDURANCE_KEY)[0], "B5.endurance")
        self.assertIsNone(gen.dispatch_consumable("consumable.smoke_veil"))


if __name__ == "__main__":
    unittest.main()
