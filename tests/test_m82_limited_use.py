"""M8.2 limited-use lifecycle and its native perk consumers, on disposable synthetic saves.

Held perks for a consumer test are written through the native save validator (fixture placement, labelled as such);
legal acquisition through buy_perk, its refusals and the dependency cascade are tested in Acquisition."""
import json
import sqlite3
import unittest
from pathlib import Path

from test_m3 import Faces, HARM
from test_m81_perk_tranche import Tranche, W, perk
from engine import catalogue_map as cm, characters as c, encounter as e, kernel as k, limited, portable, views

ROOT = Path(__file__).resolve().parents[1]
TRAIL = [20] * 6
END = dict(resolution="victory", reason="Synthetic end")

COHORT = {   # exact executable facets of this tranche, and their authored use scope
    "perk.vit.second_wind": ({"second_wind_sp": 4}, "encounter"),
    "perk.str.relentless_assault": ({"relentless_sp": 3}, "round"),
    "perk.agi.opportunist": ({"opportunist_d6": 1}, "round"),
    "perk.vit.refuse_death": ({"refuse_death_seconds": 12}, "encounter"),
    "perk.vit.indomitable": ({"indomitable": 1}, "encounter"),
    "perk.agi.quick_draw": ({"quick_draw": 1}, "turn"),
    "perk.vit.unflagging": ({"unflagging_sp": 1}, "turn"),
    "perk.spi.mana_nexus": ({"mana_nexus_mp": 8}, "rest"),
    "perk.vit.hold_the_line": ({"hold_the_line_sp": 1}, None),
    "perk.vit.immovable": ({"resist_grapple_shove": 2, "hold_the_line_free": 1}, None),
}
NEXUS = ["perk.spi.mana_well", "perk.spi.mana_recovery", "perk.spi.font_of_power", "perk.spi.mana_nexus"]
UNFLAGGING = ["perk.vit.deep_reserves", "perk.vit.efficient_exertion", "perk.vit.unflagging"]
BLOCKED = {"perk.cha.second_offer": "C-NEGOTIATION", "perk.cha.legendary_presence": "C-NEGOTIATION",
           "perk.cha.rally": "C-FEAR", "perk.vit_spi.sanctified_endurance": "C-ONGOING",
           "perk.agi.acrobatic_recovery": "C-PRONE"}


class Base(Tranche):
    def uses(self):
        return [tuple(r) for r in self.db.execute("SELECT actor,perk,scope,scope_id FROM perk_use ORDER BY 1,2,3,4")]

    def serial(self):
        return tuple(limited.serial(self.db))

    def fight(self, perks=(), foe_perks=(), stats=None, gear=(), foe_gear=(), extra=()):
        self.fresh()
        self.person("pc", stats=stats or {"STR": 5, "VIT": 7, "AGI": 5, "SPI": 7}, perks=perks, gear=list(gear))
        self.person("foe", stats={"STR": 5, "VIT": 5, "AGI": 5}, perks=foe_perks, gear=list(foe_gear))
        for who in extra:
            self.person(who)
        for who in ("pc", "foe", *extra):                                          # fixture: start at full pools
            actor = self.worker(who)
            actor["resources"].update(c.derived(self.db, actor)["maxima"])
            e.save(self.db, who, actor)
        self.tx("start_battle", actor=None, actors=["pc", "foe", *extra], faces=[18, 2] + [1] * len(extra))

    def ready(self, who):
        """`who` is the active combatant with its action unspent (a full round passes if it already acted)."""
        if self.db.execute("SELECT acted FROM combatant WHERE actor=?", (who,)).fetchone()[0]:
            self.until(next(r[0] for r in self.db.execute("SELECT actor FROM combatant WHERE actor<>? ORDER BY position", (who,))))
        self.until(who)

    def until(self, who):
        """End turns until `who` is the active combatant."""
        while True:
            active = self.db.execute("SELECT actor FROM combatant JOIN battle ON position=turn").fetchone()[0]
            if active == who:
                return
            self.tx("end_turn", actor=active)

    def next_round(self, who=("pc", "foe")):
        for actor in who:
            self.tx("end_turn", actor=actor)

    def spend_sp(self, who, n):
        self.tx("spend_resource", actor=who, pool="sp", amount=n, reason="Synthetic exertion", public=None)

    def sp(self, who="pc"):
        return self.worker(who)["resources"]["sp"]

    def second_wind(self, faces=()):
        return self.tx("use_perk", perk=perk("perk.vit.second_wind"), faces=faces)

    def refused(self, pattern, fn, *a, **kw):
        before = (self.db.execute("SELECT document FROM actor ORDER BY id").fetchall(), self.uses(), k.state(self.db))
        with self.assertRaisesRegex(ValueError, pattern):
            fn(*a, **kw)
        self.assertEqual((self.db.execute("SELECT document FROM actor ORDER BY id").fetchall(), self.uses(), k.state(self.db)), before)


class Mapping(Base):
    def test_exact_cohort_mapping_scopes_and_blocked_source_questions(self):
        for key, (effects, scope) in COHORT.items():
            prog = cm.perk_program(perk(key), c.record(self.db, perk(key), {"perk"}))
            self.assertEqual((prog["effects"], prog["uses"], prog["pending"], prog["blocked"]), (effects, scope, {}, {}), key)
            self.assertEqual(cm.perk_status(prog), "complete", key)
        for key, code in BLOCKED.items():
            prog = cm.PERKS[key]
            self.assertEqual((set(prog["blocked"].values()), prog["pending"], prog["uses"]), ({code}, {}, None), key)
        self.assertEqual(cm.perk_status(cm.PERKS["perk.agi.acrobatic_recovery"]), "partial")   # +2 vs prone stays live
        self.assertNotIn("P-ONCE", {v for p in cm.PERKS.values() for v in p["pending"].values()})
        counts = {}
        for prog in cm.PERKS.values():
            counts[cm.perk_status(prog)] = counts.get(cm.perk_status(prog), 0) + 1
        self.assertEqual(counts, {"complete": 81, "partial": 15, "pending": 32, "blocked": 22})   # A10 Well Read; Stream A 81/14/33/22 (M8.3: 77/11/38/24)
        with self.assertRaises(AssertionError):
            cm._p(effects={"second_wind_sp": 4, "quick_draw": 1})                # one authored scope per perk


class Scopes(Base):
    def test_native_identities_continued_encounter_and_new_encounter(self):
        self.fight(["perk.vit.second_wind"])
        self.assertEqual(self.serial(), (1, 1, 1))
        self.assertEqual(limited.scope_id(self.db, "pc", "turn"), "B1:R1:T0")
        self.tx("end_battle", **END, encounter_continues=True)
        self.assertEqual(self.serial(), (1, 1, 1))
        self.tx("start_battle", actor=None, actors=["pc", "foe"], faces=[18, 2])   # combat restarts, same encounter
        self.assertEqual(self.serial(), (1, 2, 1))
        self.tx("end_battle", **END)
        self.tx("encounter", active=True, public=None)                            # a genuinely new encounter
        self.assertEqual(self.serial(), (2, 2, 1))
        self.tx("encounter", active=True, public=None)                            # re-declaring is no new identity
        self.assertEqual(self.serial(), (2, 2, 1))
        self.tx("encounter", active=False, public=None)
        self.assertIsNone(limited.scope_id(self.db, "pc", "encounter"))
        self.assertEqual(limited.scope_id(self.db, "pc", "rest"), "C0")

    def test_second_wind_once_per_encounter_and_no_reset_by_restarting_combat(self):
        self.fight(["perk.vit.second_wind"])
        self.spend_sp("pc", 10)
        low = self.sp()
        out = self.second_wind()
        self.assertEqual((out["recovered_sp"], self.sp()), (4, low + 4))
        self.assertEqual(self.uses(), [("pc", "perk.vit.second_wind", "encounter", "E1")])
        self.next_round()
        self.refused("already used this encounter", self.second_wind)              # adjacent round: still spent
        self.tx("end_battle", **END, encounter_continues=True)
        self.tx("start_battle", actor=None, actors=["pc", "foe"], faces=[18, 2])
        self.refused("already used this encounter", self.second_wind)              # continued encounter: no reset
        self.tx("end_battle", **END)
        self.assertEqual(self.uses(), [])                                          # the ended encounter's history
        self.refused("no current encounter scope", self.second_wind)               # no encounter, no use
        self.tx("start_battle", actor=None, actors=["pc", "foe"], faces=[18, 2])   # an actual new encounter
        self.assertEqual(self.second_wind()["recovered_sp"], 4)

    def test_second_wind_costs_the_action_caps_and_requires_consciousness(self):
        self.fight(["perk.vit.second_wind"])
        self.spend_sp("pc", 1)
        self.assertEqual(self.second_wind()["recovered_sp"], 1)                   # capped at maximum
        self.fight(["perk.vit.second_wind"])
        self.tx("maneuver", name="sprint")                                         # the action is spent
        self.refused("no action available", self.second_wind)
        self.fight(["perk.vit.second_wind"], foe_perks=["perk.vit.second_wind"])
        self.refused("no action available", self.tx, "use_perk", actor="foe",
                     perk=perk("perk.vit.second_wind"))
        self.refused("perk not held", self.tx, "use_perk", perk=perk("perk.vit.hold_the_line"))
        self.fight(["perk.vit.second_wind", "perk.vit.hold_the_line"])
        self.refused("no such use", self.tx, "use_perk", perk=perk("perk.vit.hold_the_line"))
        actor = self.worker()
        actor["resources"]["hp"] = 0
        actor["life"] = "stable"
        e.save(self.db, "pc", actor)
        self.refused("incapacitated", self.second_wind)

    def test_rejected_batch_rolls_back_and_exact_retry_replays(self):
        self.fight(["perk.vit.second_wind"])
        self.spend_sp("pc", 6)
        rev = k.state(self.db)["revision"]
        bad = dict(id="sw-bad", expected_revision=rev, actions=[dict(op="use_perk", actor="pc", perk=perk("perk.vit.second_wind"), public=True),
                                                                dict(op="maneuver", name="sprint", actor="pc", public=True)])
        before = self.sp()
        with self.assertRaisesRegex(ValueError, "no action available"):
            k.transact(self.db, bad, Faces([]))
        self.assertEqual((self.sp(), self.uses(), k.state(self.db)["revision"]), (before, [], rev))
        good = dict(id="sw", expected_revision=rev, actions=[dict(op="use_perk", actor="pc", perk=perk("perk.vit.second_wind"), public=True)])
        first = k.transact(self.db, good, Faces([]))
        self.assertEqual(k.transact(self.db, good, Faces([])), first)             # receipt replay, no second use
        self.assertEqual((self.sp(), len(self.uses())), (before + 4, 1))
        with self.assertRaisesRegex(ValueError, "conflicting retry"):
            k.transact(self.db, dict(good, actions=[dict(good["actions"][0], public=False)]), Faces([]))

    def test_save_mid_scope_restore_and_continue(self):
        self.fight(["perk.vit.second_wind"])
        self.spend_sp("pc", 6)
        self.second_wind()
        receipt = portable.export(self.db, self.root / "mid.zip")
        self.assertEqual(receipt["build"], "6.0-master-M8.4")   # the current runtime; schema 9 use rows carried forward
        portable.verified_restore(self.root / "mid.zip", self.root / "slot", receipt["sha256"])
        db = k.connect(self.root / "slot/state.sqlite")
        self.addCleanup(db.close)
        self.assertEqual([tuple(r) for r in db.execute("SELECT actor,perk,scope,scope_id FROM perk_use")],
                         [("pc", "perk.vit.second_wind", "encounter", "E1")])
        rev = k.state(db)["revision"]
        with self.assertRaisesRegex(ValueError, "already used this encounter"):
            k.transact(db, dict(id="again", expected_revision=rev, actions=[dict(op="use_perk", actor="pc", perk=perk("perk.vit.second_wind"), public=True)]))


class Lifecycle(Base):
    def test_turn_and_round_scopes_reset_only_at_their_native_boundary(self):
        self.fight(["perk.agi.quick_draw"], gear=[self.held("rapier"), dict(entry=W("dagger"), location="carried", count=1)])
        self.tx("move_item", lot="weapon.rapier", count=1, location="carried")      # the round's native free draw
        self.tx("move_item", lot="weapon.dagger", count=1, location="right")        # Quick Draw: the switch completes
        self.assertEqual(self.uses(), [("pc", "perk.agi.quick_draw", "turn", "B1:R1:T0")])
        self.tx("move_item", lot="weapon.dagger", count=1, location="carried")      # a third move costs the action
        self.refused("no action available", self.tx, "maneuver", name="sprint")
        self.next_round()
        self.tx("move_item", lot="weapon.rapier", count=1, location="right")
        self.tx("move_item", lot="weapon.rapier", count=1, location="carried")
        self.assertEqual(self.uses()[-1], ("pc", "perk.agi.quick_draw", "turn", "B1:R2:T0"))
        self.tx("maneuver", name="sprint")                                          # the action is still unspent
        self.tx("end_battle", **END)
        self.assertEqual(self.uses(), [])

    def test_quick_draw_moves_weapons_and_foci_only(self):
        self.fight(["perk.agi.quick_draw"], gear=[self.held("rapier"), dict(entry={"id": "fixture.equipment", "version": 1}, location="carried", count=1)])
        self.tx("move_item", lot="weapon.rapier", count=1, location="carried")
        self.tx("move_item", lot="fixture.equipment", count=1, location="left")      # not a weapon: the action
        self.assertEqual(self.uses(), [])
        self.refused("no action available", self.tx, "maneuver", name="sprint")

    def test_respec_and_rebuy_never_reset_a_use(self):
        self.fresh()
        self.person("pc", stats={"SPI": 7, "INT": 2}, perks=NEXUS, copper=10 ** 6)
        self.spend_sp("pc", 1)
        self.tx("spend_resource", actor="pc", pool="mp", amount=10, reason="Synthetic casting", public=None)
        self.assertTrue(self.tx("meditate", perk=perk("perk.spi.mana_nexus"))["completed"])
        actor = self.worker()
        plan = dict(mode="individual", remove=[perk("perk.spi.mana_nexus")])
        quote = c.respec_plan(self.db, actor, plan, "pc")
        self.tx("respec", plan=plan, accept_price_c=quote["price_c"], public=None)
        self.tx("buy_perk", entry=perk("perk.spi.mana_nexus"), public=None)
        self.refused("already used this rest", self.tx, "meditate", perk=perk("perk.spi.mana_nexus"))
        self.tx("rest", seconds=8 * 3600, safe=True, public=None)
        self.assertEqual(limited.scope_id(self.db, "pc", "rest"), "C1")
        self.tx("spend_resource", actor="pc", pool="mp", amount=5, reason="Synthetic casting", public=None)
        self.assertEqual(self.tx("meditate", perk=perk("perk.spi.mana_nexus"))["restored_mp"], 5)


class Consumers(Base):
    def test_mana_nexus_meditation_conditions(self):
        self.fresh()
        self.person("pc", stats={"SPI": 7, "INT": 2}, perks=NEXUS)
        self.tx("spend_resource", actor="pc", pool="mp", amount=10, reason="Synthetic casting", public=None)
        mp = self.worker()["resources"]["mp"]
        self.tx("schedule", actor=None, public=True, id="knock", due=k.state(self.db)["seconds"] + 300, notice="A knock", decision=True)
        out = self.tx("meditate", perk=perk("perk.spi.mana_nexus"))
        self.assertEqual((out["completed"], out["meditated_seconds"], self.uses()), (False, 300, []))   # interrupted
        self.tx("answer", actor=None, public=None, id="knock", choice="ignore")
        out = self.tx("meditate", perk=perk("perk.spi.mana_nexus"))
        self.assertEqual((out["completed"], out["restored_mp"]), (True, 8))
        self.assertEqual(self.worker()["resources"]["mp"], mp + 8)                 # 10 minutes: no hourly regen
        self.refused("already used this rest", self.tx, "meditate", perk=perk("perk.spi.mana_nexus"))
        self.tx("encounter", active=True, public=None)
        self.refused("downtime unavailable", self.tx, "meditate", perk=perk("perk.spi.mana_nexus"))
        un = self.person("un", stats={"SPI": 7}, aptitude="Unkindled", affinities=[], spells=[])
        with self.assertRaisesRegex(ValueError, "missing or circular perk prerequisite"):   # a Kindled-only chain
            self.tx("buy_perk", actor="un", entry=perk("perk.spi.mana_nexus"), public=None)

    def test_refuse_death_extends_only_the_initial_window_once_per_encounter(self):
        def drop(who, faces):
            self.ready("foe")                                                        # a round passes if foe acted
            return self.tx("attack", actor="foe", target=who, reason="Synthetic blow", weapon=None, skill="Unarmed",
                           attribute="STR", modifier=0, advantage=False, disadvantage=False, harm=HARM, faces=faces)
        def window(who):
            row = self.db.execute("SELECT due FROM survival JOIN scheduled ON id=deadline WHERE actor=?", (who,)).fetchone()
            return row[0] - k.state(self.db)["seconds"]
        self.fight(["perk.vit.hardy", "perk.vit.refuse_death"], extra=("ally",))
        for who in ("pc", "ally"):
            actor = self.worker(who); actor["resources"]["hp"] = 1; e.save(self.db, who, actor)
        self.next_round(("pc",))
        drop("pc", [20, 4, 4, 20])
        self.assertEqual((self.worker()["life"], window("pc")), ("dying", 30))      # 18 s + 2 rounds
        self.assertEqual(self.uses(), [("pc", "perk.vit.refuse_death", "encounter", "E1")])
        drop("pc", [20, 4, 4, 20])
        self.assertEqual(window("pc"), 30 - 6 - 6)                                  # a round, then native -6, no extra
        drop("ally", [20, 4, 4, 20])
        self.assertEqual(window("ally"), 18)                                        # no perk, native window
        # A second drop in the same encounter after healing gets the native window only.
        self.fight(["perk.vit.hardy", "perk.vit.refuse_death"])
        actor = self.worker(); actor["resources"]["hp"] = 1; e.save(self.db, "pc", actor)
        self.next_round(("pc",))
        drop("pc", [20, 4, 4, 20])
        actor = self.worker(); e.set_life(self.db, "pc", actor, "stable"); actor["resources"]["hp"] = 1; actor["life"] = "alive"
        e.save(self.db, "pc", actor)                                                # fixture-only recovery control
        drop("pc", [20, 4, 4, 20])
        self.assertEqual(window("pc"), 18)

    def test_refuse_death_never_rescues_decisive_or_instant_death(self):
        self.fight(["perk.vit.hardy", "perk.vit.refuse_death"])
        actor = self.worker(); actor["resources"]["hp"] = 1; e.save(self.db, "pc", actor)
        self.next_round(("pc",))
        self.tx("decisive", actor="foe", target="pc", reason="Synthetic coup", defenseless=True, feasible=True,
                unprotected=True, uncertainty=False, outcome="dead")
        self.assertEqual((self.worker()["life"], self.uses()), ("dead", []))

    def test_indomitable_rerolls_a_failed_injury_check_once_per_encounter(self):
        heavy = dict(HARM, indomitable=True)
        def hit(faces, harm=heavy, target="pc"):
            return self.tx("attack", actor="foe", target=target, reason="Synthetic blow", weapon=W("greatsword"),
                           skill="Bladed Weapons", attribute="STR", modifier=0, advantage=False, disadvantage=False,
                           harm=harm, faces=faces)
        chain = ["perk.vit.hardy", "perk.vit.refuse_death", "perk.vit.indomitable"]
        self.fight(chain, foe_gear=[self.held("greatsword", "both")])
        self.ready("foe")
        out = hit([20, 6, 6, 6, 6, 1, 20])                                                 # 17 damage >= half: check fails, reroll 20
        self.assertEqual([r["reason"] for r in out["rolls"]][-2:], ["Resist injury", "Resist injury (Indomitable reroll)"])
        self.assertEqual((self.worker().get("wounds", []), self.uses()), ([], [("pc", "perk.vit.indomitable", "encounter", "E1")]))
        self.ready("foe")
        self.refused("already used this encounter", hit, [20, 6, 6, 6, 6])
        self.fight(chain, foe_gear=[self.held("greatsword", "both")])
        self.ready("foe")
        hit([20, 6, 6, 6, 6, 20])                                                          # passes first: nothing spent
        self.assertEqual(self.uses(), [])
        self.ready("foe")
        hit([20, 6, 6, 6, 6, 1, 1])                                                        # reroll fails too: the wound stands
        self.assertEqual(len(self.worker()["wounds"]), 1)
        self.fight([], foe_gear=[self.held("greatsword", "both")])
        self.ready("foe")
        self.refused("Indomitable not held", hit, [20, 6, 6, 6, 6])
        self.refused("declared as true", hit, [20], dict(HARM, indomitable=False))

    def test_opportunist_once_per_round_with_net_advantage_on_finesse_or_ranged(self):
        chain = ["perk.agi.quick_draw", "perk.agi.precision_strike", "perk.agi.opportunist"]
        def stab(weapon="rapier", adv=True, dis=False, faces=(15, 3, 4, 5), attribute="AGI", **kw):
            return self.tx("attack", target="foe", reason="Synthetic thrust", weapon=W(weapon), skill="Bladed Weapons",
                           attribute=attribute, modifier=0, advantage=adv, disadvantage=dis, harm=HARM, faces=list(faces) + TRAIL, **kw)
        self.fight(chain, gear=[self.held("rapier")])
        out = stab()
        self.assertTrue(out["opportunist"])
        self.assertEqual((out["rolls"][2]["reason"], out["damage"]), ("Opportunist precision damage", 4 + 5 + 5))
        self.assertEqual(self.uses(), [("pc", "perk.agi.opportunist", "round", "B1:R1")])
        self.next_round()
        self.assertTrue(stab()["opportunist"])                                       # the next round resets it
        for case in (dict(adv=False, faces=(15, 4)), dict(adv=True, dis=True, faces=(15, 4)),
                     dict(weapon="longsword", attribute="STR", faces=(15, 3, 4))):
            with self.subTest(case=case):
                self.fight(chain, gear=[self.held(case.get("weapon", "rapier"))])
                self.assertNotIn("opportunist", stab(**case))
                self.assertEqual(self.uses(), [])
        self.fight(chain, gear=[self.held("rapier")])
        self.assertFalse(stab(faces=(1, 2))["hit"])                                  # a miss spends nothing
        self.assertEqual(self.uses(), [])

    def test_unflagging_once_per_turn_after_discounts_minimum_one(self):
        self.fight(UNFLAGGING, gear=[self.held("greatsword", "both")])
        before = self.sp()
        self.tx("attack", target="foe", reason="Synthetic heavy", weapon=W("greatsword"), skill="Bladed Weapons",
                attribute="STR", modifier=0, advantage=False, disadvantage=False, harm=HARM, maneuver="heavy",
                strenuous=False, faces=[1, 1])
        self.assertEqual(before - self.sp(), 1)                                      # heavy 2 SP less 1
        self.next_round()
        before = self.sp()
        self.tx("maneuver", name="sprint")                                           # 2 - Efficient Exertion 1 = 1: unchanged
        self.assertEqual((before - self.sp(), self.uses()), (1, [("pc", "perk.vit.unflagging", "turn", "B1:R1:T0")]))
        self.next_round()
        before = self.sp()
        self.tx("maneuver", name="disarm", target="foe", outcome="disarmed",
                opposition=dict(attacker=dict(attribute="STR", skill="Athletics", modifier=0),
                                defender=dict(attribute="STR", skill="Athletics", modifier=0), binary="threshold"), faces=[1, 20])
        self.assertEqual(before - self.sp(), 2)                                      # 3 - 1
        self.assertEqual(self.uses()[-1], ("pc", "perk.vit.unflagging", "turn", "B1:R3:T0"))

    def test_hold_the_line_reaction_advantage_and_immovable(self):
        def shove(faces, outcome="prone", **kw):
            return self.tx("maneuver", name="shove", target="foe", outcome=outcome, hold_the_line=True,
                           opposition=dict(attacker=dict(attribute="STR", skill="Athletics", modifier=0),
                                           defender=dict(attribute="STR", skill="Athletics", modifier=0), binary="threshold"),
                           faces=faces, **kw)
        self.fight(foe_perks=["perk.vit.second_wind", "perk.vit.hold_the_line"])
        before = self.sp("foe")
        out = shove([15, 2, 18])                                                     # defender 2, advantage 18: holds
        self.assertEqual((out["applied"], out["hold_the_line"]["sp"], before - self.sp("foe")), (False, 1, 1))
        self.assertEqual(self.db.execute("SELECT reacted FROM combatant WHERE actor='foe'").fetchone()[0], 1)
        self.next_round(("pc", "foe"))
        self.fight(foe_perks=["perk.vit.second_wind", "perk.vit.hold_the_line"])
        self.db.execute("UPDATE combatant SET reacted=1 WHERE actor='foe'")
        self.refused("reaction spent", shove, [15, 2, 18])
        self.fight(foe_perks=["perk.vit.second_wind", "perk.vit.hold_the_line", "perk.vit.immovable"])
        before = self.sp("foe")
        self.assertEqual(shove([15, 2, 18], outcome="displaced")["hold_the_line"]["sp"], 0)
        self.assertEqual(before, self.sp("foe"))
        self.fight(foe_perks=["perk.vit.second_wind"])
        self.refused("Hold the Line not held", shove, [15, 2, 18])
        self.fight(foe_perks=["perk.vit.second_wind", "perk.vit.hold_the_line"])
        self.refused("displacement or being knocked prone", self.tx, "maneuver", name="grapple", target="foe",
                     outcome="restrained", hold_the_line=True,
                     opposition=dict(attacker=dict(attribute="STR", skill="Athletics", modifier=0),
                                     defender=dict(attribute="STR", skill="Athletics", modifier=0), binary="threshold"), faces=[15, 2, 18])
        self.refused("unexpected fields|missing or unexpected", self.tx, "maneuver", name="disarm", target="foe",
                     outcome="disarmed", hold_the_line=True,
                     opposition=dict(attacker=dict(attribute="STR", skill="Athletics", modifier=0),
                                     defender=dict(attribute="STR", skill="Athletics", modifier=0), binary="threshold"), faces=[15, 2])

    def test_relentless_assault_genuine_defeat_once_per_round_never_repeated(self):
        chain = ["perk.str.heavy_hitter", "perk.str.relentless_assault"]
        claim = dict(reason="A hostile raider presses the attack")
        def strike(target="foe", faces=(19, 6, 6, 20), dm=True, **kw):
            values = dict(target=target, reason="Synthetic cut", weapon=W("greatsword"), skill="Bladed Weapons",
                          attribute="STR", modifier=0, advantage=False, disadvantage=False, harm=HARM, relentless=claim, **kw)
            return self.dm("attack", list(faces) + TRAIL, actor="pc", public=True, **values) if dm else \
                self.tx("attack", faces=list(faces) + TRAIL, **values)
        self.fight(chain, gear=[self.held("greatsword", "both")], extra=("foe2",))
        self.spend_sp("pc", 10)
        self.refused("DM adjudication required", strike, dm=False)
        for who in ("foe", "foe2"):
            actor = self.worker(who); actor["resources"]["hp"] = 5; e.save(self.db, who, actor)
        low = self.sp()
        out = strike()
        self.assertEqual((out["relentless"]["recovered_sp"], self.sp()), (3, low + 3))
        self.assertEqual(self.uses(), [("pc", "perk.str.relentless_assault", "round", "B1:R1")])
        self.assertTrue(limited.defeated(self.db, "foe"))
        # Fixture-only recovery of the defeated foe: a repeat defeat in this encounter earns nothing.
        actor = self.worker("foe"); actor["life"] = "alive"; actor["resources"]["hp"] = 5
        self.db.execute("DELETE FROM survival"); e.save(self.db, "foe", actor)
        for who in ("pc", "foe", "foe2"):
            self.tx("end_turn", actor=who)
        self.refused("repeat defeat", strike)
        out = strike("foe2")                                                         # a new round, a new threat
        self.assertEqual(out["relentless"]["recovered_sp"], 3)
        self.fight(chain, gear=[self.held("greatsword", "both")])
        self.refused("helpless victim", strike, category="defenseless")
        self.assertNotIn("relentless", strike(faces=(19, 1, 1)))                    # not defeated: nothing spent
        self.assertEqual(self.uses(), [])
        self.fight(["perk.str.heavy_hitter"], gear=[self.held("greatsword", "both")])
        self.refused("Relentless Assault not held", strike)
        self.fresh()
        self.person("pc", stats={"STR": 5}, perks=chain, gear=[self.held("greatsword", "both")]); self.person("foe")
        self.tx("encounter", active=True, public=None)
        self.refused("combatant target", strike)                                     # no managed battle, no round


class Acquisition(Base):
    def test_quick_draw_unlocks_its_chain_and_respec_cascades(self):
        self.person("pc", stats={"AGI": 5, "VIT": 7}, perks=[], copper=10 ** 6)
        tree = {p["entry"]["id"]: p for p in c.perk_tree(self.db, self.worker())["perks"]}
        self.assertEqual(tree["perk.agi.precision_strike"]["state"], "locked")      # Quick Draw not yet learned
        self.assertNotIn("prerequisite not yet executable", tree["perk.agi.precision_strike"]["reasons"])
        with self.assertRaisesRegex(ValueError, "missing or circular perk prerequisite"):
            self.tx("buy_perk", entry=perk("perk.agi.opportunist"), public=None)
        for key in ("perk.agi.quick_draw", "perk.agi.precision_strike", "perk.agi.dual_weapon_expert", "perk.agi.opportunist",
                    "perk.vit.second_wind", "perk.vit.hold_the_line", "perk.vit.immovable", "perk.vit.hardy",
                    "perk.vit.refuse_death", "perk.vit.indomitable"):
            self.tx("buy_perk", entry=perk(key), public=None)                       # legal acquisition, costs unchanged
        plan = dict(mode="individual", remove=[perk("perk.agi.quick_draw")])
        quote = c.respec_plan(self.db, self.worker(), plan, "pc")
        self.assertEqual(sorted(r["id"] for r in quote["removed"]),
                         ["perk.agi.dual_weapon_expert", "perk.agi.opportunist", "perk.agi.precision_strike", "perk.agi.quick_draw"])
        self.assertEqual(quote["refunded_points"], 4)
        weak = self.person("weak", stats={"AGI": 4})
        with self.assertRaisesRegex(ValueError, "natural prerequisite unmet"):
            for key in ("perk.agi.quick_draw", "perk.agi.precision_strike", "perk.agi.opportunist"):
                self.tx("buy_perk", actor="weak", entry=perk(key), public=None)

    def test_frozen_m81_perk_kit_seed_restores_upgrades_and_continues(self):
        import zipfile
        outer = ROOT / "review/m8/perk-tranche/evidence/Caldris-M81-Perk-Tranche.zip"
        with zipfile.ZipFile(outer) as z:
            (self.root / "seed.zip").write_bytes(z.read("M81-perk-seed.zip"))
            receipt = json.loads(z.read("M81-perk-seed.receipt.json"))
        self.assertEqual(receipt["build"], "6.0-master-M8.1")
        portable.verified_restore(self.root / "seed.zip", self.root / "old", receipt)
        db = k.connect(self.root / "old/state.sqlite")
        self.addCleanup(db.close)
        self.assertEqual(tuple(limited.serial(db)), (0, 0, 1))
        def go(*actions, dm=False):
            rev = k.state(db)["revision"]
            return k.transact(db, dict(id=f"seed-{rev}", expected_revision=rev, actions=list(actions)), Faces([18, 2]), dm=dm)
        go(dict(op="buy_perk", actor="hero", entry=perk("perk.vit.second_wind")))
        go(dict(op="encounter", actor="hero", active=True))
        go(dict(op="spend_resource", actor="hero", pool="sp", amount=4, reason="Synthetic exertion"))
        self.assertEqual(go(dict(op="use_perk", actor="hero", perk=perk("perk.vit.second_wind"), public=True))["outcomes"][0]["recovered_sp"], 4)
        out = portable.export(db, self.root / "continued.zip")
        self.assertEqual(out["build"], portable.BUILD)
        self.assertEqual(outer.read_bytes()[:4], b"PK\x03\x04")


class Persistence(Base):
    def tamper(self, sql, pattern, params=()):
        self.db.execute("SAVEPOINT t")
        try:
            if pattern == "FK":                                                     # refused by the schema itself
                with self.assertRaises(sqlite3.IntegrityError):
                    self.db.execute(sql, params)
                return
            self.db.execute(sql, params)
            with self.assertRaisesRegex(ValueError, pattern):
                portable.validate(self.db)
        finally:
            self.db.execute("ROLLBACK TO t"); self.db.execute("RELEASE t")

    def test_audit_rejects_tampered_use_records(self):
        self.fight(["perk.vit.second_wind", "perk.agi.quick_draw"], gear=[self.held("rapier")])
        self.spend_sp("pc", 6)
        self.second_wind()
        portable.validate(self.db)
        rev = k.state(self.db)["revision"]
        ins = "INSERT INTO perk_use VALUES(?,?,1,'perk',?,?,?)"
        self.tamper("UPDATE perk_use SET scope_id='E2'", "outside the current encounter")
        self.tamper("UPDATE perk_use SET scope='round',scope_id='B1:R1'", "outside its authored scope")
        self.tamper("UPDATE perk_use SET revision=?", "from the future", (rev + 5,))
        self.tamper(ins, "outside the current battle", ("pc", "perk.agi.quick_draw", "turn", "B2:R1:T0", 1))
        self.tamper(ins, "future round", ("pc", "perk.agi.quick_draw", "turn", "B1:R9:T0", 1))
        self.tamper(ins, "future turn", ("pc", "perk.agi.quick_draw", "turn", "B1:R1:T1", 1))
        self.tamper(ins, "outside the current battle", ("pc", "perk.agi.quick_draw", "turn", "B1:R01:T0", 1))
        self.tamper(ins, "outside its authored scope", ("pc", "perk.vit.hold_the_line", "encounter", "E1", 1))
        self.tamper(ins, "FK", ("pc", "perk.vit.no_such_perk", "encounter", "E1", 1))
        self.tamper("INSERT INTO perk_use VALUES('ghost','perk.vit.second_wind',1,'perk','encounter','E1',1)", "FK")
        self.tamper("INSERT INTO perk_use VALUES('pc','weapon.rapier',1,'perk','encounter','E1',1)", "FK")   # not a perk
        self.tamper("UPDATE scope_serial SET encounter=0", "without identity")
        self.tamper("UPDATE scope_serial SET battle=0", "without identity")
        self.tamper("UPDATE encounter_guard SET active=0", "missing encounter lock|without identity|outside the current encounter")
        self.tamper("INSERT INTO defeat VALUES(7,'foe',1)", "defeat outside")
        self.tamper(ins, "outside the current rest cycle", ("pc", "perk.spi.mana_nexus", "rest", "C3", 1)) \

    def test_rest_scope_tamper_and_view_secrecy(self):
        self.fresh()
        self.person("pc", stats={"SPI": 7, "INT": 2}, perks=NEXUS)
        self.person("other")
        self.tx("spend_resource", actor="pc", pool="mp", amount=10, reason="Synthetic casting", public=None)
        self.tx("meditate", perk=perk("perk.spi.mana_nexus"))
        self.tamper("UPDATE perk_use SET scope_id='C1'", "outside the current rest cycle")
        sheet = views.view(self.db, dict(view="sheet", viewer="pc"))
        self.assertEqual(sheet["data"]["limited_uses"], [dict(perk=perk("perk.spi.mana_nexus"), scope="rest", state="spent")])
        self.assertIn("Perk use · perk.spi.mana_nexus · once per rest · spent", sheet["text"])
        other = views.view(self.db, dict(view="sheet", viewer="other"))
        self.assertNotIn("limited_uses", other["data"])
        self.assertNotIn("mana_nexus", json.dumps(other))

    def test_schema_8_upgrade_establishes_identities_and_refuses_unknown_defeat_history(self):
        self.fight(["perk.str.heavy_hitter", "perk.str.relentless_assault"], gear=[self.held("greatsword", "both")])
        portable.export(self.db, self.root / "m82.zip")
        path = self.root / "old.sqlite"
        self.db.execute("VACUUM INTO ?", (str(path),))
        plain = sqlite3.connect(path)
        for table in ("perk_use", "defeat", "rest_cycle", "scope_serial"):         # an M8.1-shaped file mid-battle
            plain.execute(f"DROP TABLE {table}")
        plain.execute("PRAGMA user_version=8"); plain.commit(); plain.close()
        old = k.connect(path, 8)
        self.addCleanup(old.close)
        limited.upgrade(old)
        self.assertEqual(tuple(limited.serial(old)), (1, 1, 0))
        portable.validate(old)
        rev = k.state(old)["revision"]
        attack = dict(op="attack", actor="pc", target="foe", reason="Synthetic cut", weapon=W("greatsword"), skill="Bladed Weapons",
                      attribute="STR", modifier=0, advantage=False, disadvantage=False, harm=HARM, public=True,
                      relentless=dict(reason="Hostile"))
        with self.assertRaisesRegex(ValueError, "predates M8.2"):
            k.transact(old, dict(id="r", expected_revision=rev, actions=[attack]), Faces([19, 6, 6] + TRAIL), dm=True)
        with self.assertRaisesRegex(ValueError, "needs a schema 8"):
            limited.upgrade(old)
        with self.assertRaisesRegex(ValueError, "incompatible foundation database"):
            k.connect(path, 8)                                                       # an M8.1 reader refuses schema 9


class Inherited(unittest.TestCase):
    """Issue #18: encounters inherited from M8.1 saves, built by the original M8.1 reader from the trusted seed through
    real guarded turns (tests/m82_inherited.py), then verified-restored by this reader. No database is edited by hand;
    the one fixture placement (a Relentless Assault holder and a weakened target, written through the native save
    validator) is labelled where it happens."""
    CLOSE = dict(op="end_battle", actor="hero", resolution="truce", reason="Synthetic truce", public=True)
    ATTACK = dict(op="attack", actor="hero", target="courier", reason="Synthetic cut", weapon=W("greatsword"),
                  skill="Bladed Weapons", attribute="STR", modifier=0, advantage=False, disadvantage=False, harm=HARM,
                  public=True, relentless=dict(reason="A hostile raider presses the attack"))
    STRIKE = [19, 6, 6] + TRAIL

    @classmethod
    def setUpClass(cls):
        import tempfile
        import m82_inherited
        cls.tmp = tempfile.TemporaryDirectory()
        cls.built = {p: m82_inherited.inherited(p, Path(cls.tmp.name) / p) for p in m82_inherited.PATHS}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        import tempfile
        self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
        self.n = 0

    def restore(self, path, receipt=None):
        archive, built = self.built[path] if receipt is None else (path, receipt)
        slot = self.root / f"slot{self.n}"
        self.n += 1
        portable.verified_restore(archive, slot, built)
        db = k.connect(slot / "state.sqlite")
        self.addCleanup(db.close)
        return db

    def turn(self, db, action, faces=(), key=None, adjudicate=False):
        from engine import host
        q = dict(id=key or f"t{k.state(db)['revision']}", guard=host.look(db, {"viewer": "hero"})["context"]["guard"],
                 viewer="hero", actions=[action], adjudicate=adjudicate)
        out = host.turn(db, q, Faces(list(faces)))
        return q, out

    def ok(self, db, action, faces=(), **kw):
        q, out = self.turn(db, action, faces, **kw)
        self.assertTrue(out["committed"], out)
        return q, out

    def relentless_holder(self, db):
        """Fixture placement through the native save validator: hero holds the Relentless chain and a greatsword, and
        the courier is weakened so one hit is a genuine defeat. Nothing here touches the limited-use records."""
        courier = c.load(db, "courier"); courier["resources"]["hp"] = 5; e.save(db, "courier", courier)
        hero = c.load(db, "hero")
        if perk("perk.str.relentless_assault") in hero["perks"]:
            return
        hero["stats"]["STR"] = 5
        hero["xp"] = 250 * 30 * 29
        hero["perks"].extend([perk("perk.str.heavy_hitter"), perk("perk.str.relentless_assault")])
        hero["gear"] = [g for g in hero["gear"] if g.get("location") != "both"] + \
            [dict(entry=W("greatsword"), location="both", count=1)]
        from engine import equipment as eq
        hero["carried_g"] = eq.mass(db, hero)
        e.save(db, "hero", hero)

    def refused_relentless(self, db):
        q, out = self.turn(db, self.ATTACK, self.STRIKE, adjudicate=True)
        self.assertEqual((out["committed"], out["error"]), (False, "this encounter's defeat history predates M8.2"))

    def closed(self, db, last, receipt_out):
        """Immediately after the genuine close: complete neutral history, audit, export, re-restore, exact retry."""
        self.assertEqual(limited.serial(db)["defeats"], 1)
        self.assertEqual(db.execute("SELECT count(*) FROM perk_use WHERE scope IN ('encounter','turn','round')").fetchone()[0], 0)
        self.assertEqual(db.execute("SELECT count(*) FROM defeat").fetchone()[0], 0)
        self.assertIsNone(limited.scope_id(db, "hero", "encounter"))
        portable.validate(db)
        receipt = portable.export(db, self.root / f"closed{self.n}.zip")
        again = self.restore(self.root / f"closed{self.n}.zip", receipt)
        self.assertEqual(tuple(limited.serial(again)), tuple(limited.serial(db)))
        from engine import host
        before = k.state(again)["revision"]
        retry = host.turn(again, json.loads(json.dumps(last)), Faces([]))           # the identical closing request
        self.assertEqual((retry["committed"], retry["retry"], retry["receipt"], k.state(again)["revision"]),
                         (True, True, receipt_out["receipt"], before))
        return again

    def next_encounter(self, db):
        """A legal continuation: the next new encounter has native defeat history and Relentless eligibility."""
        self.ok(db, dict(op="encounter", actor="hero", active=True))
        encounter = limited.serial(db)["encounter"]
        self.assertEqual(limited.serial(db)["defeats"], 1)
        self.relentless_holder(db)
        self.ok(db, dict(op="start_battle", actors=["hero", "courier"], public=True), [20, 1])
        battle = limited.serial(db)["battle"]
        sp = c.load(db, "hero")["resources"]["sp"]
        self.ok(db, dict(op="spend_resource", actor="hero", pool="sp", amount=6, reason="Synthetic exertion"))
        _, out = self.ok(db, self.ATTACK, self.STRIKE, adjudicate=True)
        self.assertEqual(out["receipt"]["outcomes"][0]["relentless"]["recovered_sp"], 3)
        self.assertEqual(c.load(db, "hero")["resources"]["sp"], sp - 6 + 3)
        self.assertTrue(limited.defeated(db, "courier"))
        self.assertEqual([tuple(r) for r in db.execute("SELECT encounter,actor FROM defeat")], [(encounter, "courier")])
        self.assertEqual([tuple(r) for r in db.execute("SELECT actor,perk,scope,scope_id FROM perk_use")],
                         [("hero", "perk.str.relentless_assault", "round", f"B{battle}:R1")])
        portable.validate(db)
        portable.export(db, self.root / f"next{self.n}.zip")

    def test_inherited_active_guard_closes_neutral_and_continues(self):
        db = self.restore("active")
        self.assertEqual(tuple(limited.serial(db)), (1, 0, 0))
        portable.validate(db)                                                        # an ongoing inherited encounter
        self.ok(db, dict(op="encounter", actor="hero", active=True))                 # re-declaration: no reset
        self.assertEqual(tuple(limited.serial(db)), (1, 0, 0))
        self.relentless_holder(db)
        self.ok(db, dict(op="start_battle", actors=["hero", "courier"], public=True), [20, 1])
        self.assertEqual(tuple(limited.serial(db)), (1, 1, 0))                       # combat inside the same encounter
        self.refused_relentless(db)
        self.ok(db, dict(self.CLOSE, encounter_continues=True))
        self.assertEqual(limited.serial(db)["defeats"], 0)                           # still the inherited encounter
        last, out = self.ok(db, dict(op="encounter", actor="hero", active=False))
        self.next_encounter(self.closed(db, last, out))

    def test_inherited_managed_battle_closes_neutral_and_continues(self):
        db = self.restore("battle")
        self.assertEqual(tuple(limited.serial(db)), (1, 1, 0))
        portable.validate(db)
        self.relentless_holder(db)
        self.refused_relentless(db)
        last, out = self.ok(db, self.CLOSE)
        self.assertEqual(db.execute("SELECT active FROM encounter_guard").fetchone()[0], 0)
        self.next_encounter(self.closed(db, last, out))

    def test_inherited_battle_continued_restarted_then_explicitly_closed(self):
        db = self.restore("battle")
        self.relentless_holder(db)
        self.ok(db, dict(self.CLOSE, encounter_continues=True))
        self.assertEqual(tuple(limited.serial(db)), (1, 1, 0))
        self.ok(db, dict(op="start_battle", actors=["hero", "courier"], public=True), [20, 1])
        self.assertEqual(tuple(limited.serial(db)), (1, 2, 0))                       # restart: same encounter, no reset
        self.refused_relentless(db)
        portable.validate(db)
        receipt = portable.export(db, self.root / "mid.zip")                         # save and resume mid-encounter
        mid = self.restore(self.root / "mid.zip", receipt)
        self.assertEqual(tuple(limited.serial(mid)), (1, 2, 0))
        self.refused_relentless(mid)
        self.ok(mid, dict(self.CLOSE, encounter_continues=True))
        self.assertEqual(limited.serial(mid)["defeats"], 0)
        last, out = self.ok(mid, dict(op="encounter", actor="hero", active=False))
        self.next_encounter(self.closed(mid, last, out))


if __name__ == "__main__":
    unittest.main()
