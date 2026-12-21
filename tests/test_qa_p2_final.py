"""Final acceptance corrections QA-P2-09 to QA-P2-11 (disposable synthetic saves only)."""
import json

import test_m8_qa as qa
import test_m8_round2_b as r2
from test_m61 import ready
from test_qa_p2_consolidated import Counted, attempt, only_new
from engine import atlas, characters as c, equipment as eq, host, kernel as k, portable, world

ref = r2.ref


@only_new
class ArrivalDuringTimedActions(r2.Round2):
    """QA-P2-09: a time-advancing action that spans an arrival keeps the arrival and applies its own deltas."""

    def setup_walk(self, before_arrival):
        pack = ready()
        for event in (pack["milestone"][0], pack["quest"][0]["deadline"]):
            event["at"] = 172800
        world.install(self.db, pack)
        for ident, action in (("locate", dict(op="locate_fixture", actor="pc", place="a")),
                              ("depart", dict(op="travel", actor="pc", route="ab", mode="walk", background=True))):
            self.assertTrue(attempt(self, ident, [action], dm=True)["accepted"])
        remaining = atlas.presence(self.db, "pc")["remaining"]
        self.tx("advance", actor=None, public=None, seconds=remaining - before_arrival)
        self.copper_before = c.load(self.db, "pc")["copper"]

    def arrived(self):
        here = atlas.presence(self.db, "pc")
        self.assertEqual((here["kind"], here.get("place")), ("place", "b"))
        self.assertEqual(c.load(self.db, "pc")["place"]["id"], "b")
        self.assertIsNone(self.db.execute("SELECT 1 FROM journey WHERE actor='pc'").fetchone())
        self.assertTrue(self.db.execute("SELECT 1 FROM discovery WHERE viewer='pc' AND item='b'").fetchone())

    def round_trip(self):
        portable.validate(self.db)
        receipt = portable.export(self.db, self.root / "arrival.zip")
        portable.verified_restore(self.root / "arrival.zip", self.root / "arrival", receipt["sha256"])
        restored = k.connect(self.root / "arrival/state.sqlite")
        try:
            self.assertEqual(atlas.presence(restored, "pc").get("place"), "b")
        finally:
            restored.close()

    def test_wax_completing_at_the_arrival_second(self):
        self.give("pc", "item.leather_boots", "boots")
        self.give("pc", "consumable.leather_wax", "wax")
        self.setup_walk(600)
        out = attempt(self, "wax", [dict(op="use_item", actor="pc", lot="wax", target_lot="boots", safe=True, public=True)])
        self.assertTrue(out["accepted"])
        self.arrived()
        actor = c.load(self.db, "pc")
        self.assertGreater(eq.lot(actor, "boots")["leather_wax_until"], k.state(self.db)["seconds"])
        self.assertFalse(any(eq.identity(g) == "wax" for g in actor["gear"]))         # the wax is consumed once
        self.assertEqual(k.transact(self.db, out["request"], Counted()), out["result"])  # exact retry
        self.round_trip()

    def test_bound_charge_completing_at_the_arrival_second_conserves_mana(self):
        self.reservoir()
        self.setup_walk(60)
        mp = c.load(self.db, "pc")["resources"]["mp"]
        out = attempt(self, "charge", [dict(op="charge_bound_reservoir", actor="pc", lot="store", amount=1, public=True)])
        self.assertTrue(out["accepted"])
        self.arrived()
        actor = c.load(self.db, "pc")
        self.assertEqual((mp - actor["resources"]["mp"], eq.lot(actor, "store")["bound_mp"]["stored"]), (1, 1))
        self.round_trip()

    def test_stationary_timed_actions_are_refused_on_foot_and_advance_keeps_the_arrival(self):
        # These cannot span an arrival: the existing travel rule refuses them before any change.
        stationary = {
            "activity": dict(op="activity", actor="pc", seconds=600, safe=True, public=True),
            "rest": dict(op="rest", actor="pc", seconds=600, safe=True),
            "train": dict(op="train", actor="pc", skill="Athletics", source="Synthetic", reason="Drill",
                          method="practice", seconds=600),
        }
        self.setup_walk(300)
        for name, action in stationary.items():
            with self.subTest(op=name):
                out = attempt(self, name, [action])
                self.assertEqual((out["accepted"], out["unchanged"]), (False, True))
                self.assertRegex(out["error"], "requires stationary access")
        self.assertTrue(attempt(self, "advance", [dict(op="advance", seconds=600)], dm=True)["accepted"])
        self.arrived()

    def test_the_shared_hold_composes_an_action_with_scheduled_writes(self):
        from engine import encounter
        self.setup_walk(60)
        held = c.load(self.db, "pc")
        held["copper"] += 7                                                      # an in-flight delta before advancing
        self.db.execute("begin")
        try:
            encounter.hold(self.db, [("pc", held)], 60)
            self.assertEqual(held["place"]["id"], "b")                           # the callback's write is visible
            held["copper"] += 5                                                  # and a later delta applies to it
            encounter.save(self.db, "pc", held)
            stored = c.load(self.db, "pc")
            self.assertEqual((stored["place"]["id"], stored["copper"]), ("b", c.load(self.db, "pc")["copper"]))
            self.assertEqual(stored["copper"] - 12, self.copper_before)
        finally:
            self.db.rollback()

    def test_an_interruption_before_arrival_still_rolls_the_application_back(self):
        self.give("pc", "item.leather_boots", "boots")
        self.give("pc", "consumable.leather_wax", "wax")
        self.setup_walk(900)
        self.tx("schedule", actor=None, id="stop", due=k.state(self.db)["seconds"] + 100, notice="Stop", decision=True)
        out = attempt(self, "wax", [dict(op="use_item", actor="pc", lot="wax", target_lot="boots", safe=True, public=True)])
        self.assertEqual((out["accepted"], out["unchanged"]), (False, True))
        self.assertRegex(out["error"], "application interrupted")


@only_new
class SoloSelfEscape(qa.QA):
    """QA-P2-10: a solo traveller may attempt its own authored escape; assistance still needs co-location."""

    def gripped_walker(self):
        self.learn("sn", [ref("verdance.root_grip")])
        self.make("foe")
        self.world("sn", "foe")
        self.grip()
        self.walk("foe")
        self.tick(10)
        here = atlas.presence(self.db, "foe")
        self.assertEqual((here["kind"], here["terms"]["pace_divisor"], "party" in here["terms"]), ("travel", 2, False))
        return here

    def test_a_solo_traveller_escapes_and_resumes_full_pace_without_losing_distance(self):
        before = self.gripped_walker()
        esc = dict(op="release_condition", actor="foe", target="foe", source="sn", condition="hampered",
                   route="escape", reason="Tears free", public=True, ability=dict(attribute="STR", skill="Athletics"))
        out = attempt(self, "solo-escape", [esc], Counted(20, 1))
        self.assertTrue(out["accepted"], out)
        self.assertEqual(out["draws"], 2)
        after = atlas.presence(self.db, "foe")
        self.assertEqual((after["kind"], "pace_divisor" in after["terms"], after["elapsed"]), ("travel", False, before["elapsed"]))

    def test_assistance_from_another_place_is_still_refused_before_dice(self):
        self.gripped_walker()
        self.make("helper")
        self.dm("locate_fixture", actor="helper", place="a")
        help_ = dict(op="release_condition", actor="helper", target="foe", source="sn", condition="hampered",
                     route="assist", reason="Pulls the roots", public=True, adjacent=True,
                     ability=dict(attribute="STR", skill="Athletics"))
        out = attempt(self, "remote-assist", [help_], Counted(20, 1))
        self.assertEqual((out["accepted"], out["draws"], out["unchanged"]), (False, 0, True))


@only_new
class DecisionPrompt(r2.Round2):
    """QA-P2-11: the host projects the waiting decision's own visible prompt, through retries and cold looks."""

    PROMPT = "Choose whether to allow the visitor"

    def host_turn(self, action, ident):
        look = host.look(self.db, {"viewer": "pc"})
        request = dict(id=ident, viewer="pc", guard=look["context"]["guard"], actions=[action], adjudicate=True)
        return request, host.turn(self.db, request, Counted())

    def check(self, action):
        self.give("pc", "item.leather_boots", "boots")
        self.give("pc", "consumable.leather_wax", "wax")
        self.tx("schedule", actor=None, id="visitor", due=600, notice=self.PROMPT, decision=True)
        self.tx("schedule", actor=None, id="unrelated", due=900, notice="A later private-looking notice", decision=False)
        request, result = self.host_turn(action, "host-" + action["op"])
        expected = dict(required="answer", decision="visitor", prompt=self.PROMPT)
        self.assertTrue(result["committed"])
        self.assertEqual(result["next"], expected)
        self.assertEqual(host.look(self.db, {"viewer": "pc"})["next"], expected)          # cold reconstruction
        again = host.turn(self.db, request, Counted())                                    # exact retry
        self.assertEqual((again["receipt"], again["next"]), (result["receipt"], expected))
        self.assertNotIn("A later private-looking notice", json.dumps(host.look(self.db, {"viewer": "pc"})))

    def test_prompt_survives_a_timed_application_completing_at_the_decision(self):
        self.check(dict(op="use_item", actor="pc", lot="wax", target_lot="boots", safe=True, public=True))

    def test_prompt_survives_an_ordinary_advance(self):
        self.check(dict(op="advance", seconds=600))
