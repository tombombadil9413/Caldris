"""Tests for isolated, unwired M8D programs and fixed-workshop interface."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import unittest

from authoring import m8d_fixed_facility as facility, m8d_item_programs as item
from engine import adjudication, characters, kernel
import test_m8_enchantments as fixture


class ItemIntents(unittest.TestCase):
    setUp = fixture.Enchantments.setUp
    make = fixture.Enchantments.make
    tx = fixture.Enchantments.tx

    def claim(self, name, *, armor=False, owner="pc"):
        actor = characters.load(self.db, owner)
        ref = fixture.version_one("enchant." + name)
        vessel = fixture.version_one("armor.clothing" if armor else "fixture.equipment")
        position = "torso" if armor else "fingers"
        lot = dict(lot="candidate-lot", entry=vessel, count=1, location=position, enchants=[ref])
        actor["gear"].append(lot)
        return actor, lot, dict(source=ref, lot=lot["lot"]), {(vessel["id"], vessel["version"], position)}

    def test_steady_heart_scope_and_identical_lots(self):
        actor, lot, claim, vessels = self.claim("steady_heart")
        event = item.Event("wight-fear", "pc", "resist_supernatural_fear")
        first = item.prepare(self.db, "pc", actor, claim, event, reviewed_vessels=vessels)
        self.assertEqual(first["wearer_load"], 2)
        self.assertEqual(first["scope"], dict(purpose="resist_supernatural_fear", skills=("any",),
                                              contexts=("resistance",), attributes=None, grant="bonus",
                                              amount=2, against="fear", excludes=(), group=None))
        actor["gear"].append(dict(lot, lot="candidate-second"))
        second = item.prepare(self.db, "pc", actor, dict(claim, lot="candidate-second"), event,
                              reviewed_vessels=vessels)
        self.assertEqual((first["source"], first["scope"]), (second["source"], second["scope"]))
        self.assertEqual(first["wearer_load"] + second["wearer_load"], 4)
        for bad in (replace(event, phase="fear"), replace(event, bearer="wrong"),
                    replace(event, phase="before_physical_attack_roll")):
            with self.subTest(event=bad), self.assertRaisesRegex(ValueError, "wrong native event"):
                item.prepare(self.db, "pc", actor, claim, bad, reviewed_vessels=vessels)
        before = deepcopy(actor)
        with self.assertRaisesRegex(ValueError, "unknown inventory lot"):
            item.prepare(self.db, "pc", actor, dict(claim, lot="foreign"), event, reviewed_vessels=vessels)
        self.assertEqual(actor, before)

    def test_scope_binding_refusals_and_original_record(self):
        actor, lot, claim, vessels = self.claim("steady_heart")
        event = item.Event("wight-fear", "pc", "resist_supernatural_fear")
        for changes in ({"condition": 0}, {"disabled": {"enchant.steady_heart": "overload"}}, {"count": 2},
                        {"enchants": []}, {"location": "pouch"}):
            with self.subTest(changes=changes):
                original = lot.copy()
                lot.update(changes)
                with self.assertRaisesRegex(ValueError, "incompatible vessel|binding is unavailable"):
                    item.prepare(self.db, "pc", actor, claim, event, reviewed_vessels=vessels)
                lot.clear()
                lot.update(original)
        with self.assertRaisesRegex(ValueError, "unreviewed enchantment revision"):
            item.prepare(self.db, "pc", actor, dict(claim, source=dict(claim["source"], version=True)),
                         event, reviewed_vessels=vessels)
        ref = claim["source"]
        row = kernel.lookup(self.db, ref["id"], ref["version"])
        self.db.execute("BEGIN")
        try:
            row["data"]["catalogue_source"] += " "
            self.db.execute("UPDATE content SET body=? WHERE id=? AND version=1", (kernel.encode(row), ref["id"]))
            with self.assertRaisesRegex(ValueError, "unreviewed enchantment source"):
                item.prepare(self.db, "pc", actor, claim, event, reviewed_vessels=vessels)
        finally:
            self.db.rollback()

    def test_deflection_plans_one_reaction_with_exact_lot_energy(self):
        actor, lot, claim, vessels = self.claim("deflection_band")
        event = item.Event("incoming", "pc", "before_physical_attack_roll", reaction_available=True)
        energy = item.Energy(lot["lot"], (claim["source"]["id"], 1), 1, False)
        before = deepcopy(actor)
        def prepare(e=event, state=energy, **kwargs):
            return item.prepare(self.db, "pc", actor, claim, e, reviewed_vessels=vessels,
                                energy_state=state, **kwargs)
        result = prepare()
        self.assertEqual(result["payload"], {"amount": 2})
        self.assertEqual((result["reaction"], result["charge_cost"], result["wearer_load"]), (True, 1, 4))
        for state in (replace(energy, charges=0), replace(energy, lot="different"), replace(energy, active=True),
                      replace(energy, source=("wrong-binding", 1))):
            with self.assertRaises(ValueError):
                prepare(state=state)
        with self.assertRaisesRegex(ValueError, "reaction unavailable"):
            prepare(replace(event, reaction_available=False))
        with self.assertRaisesRegex(ValueError, "already used"):
            prepare(used={result["use"]})
        self.assertEqual(actor, before)

    def test_thermal_shunt_selects_one_fire_component_and_uses_d08_trait(self):
        actor, lot, claim, vessels = self.claim("thermal_shunt", armor=True)
        event = item.Event("mixed", "pc", "before_damage", reaction_available=True,
                           components=(("a", "fire"), ("b", "fire"), ("c", "cold")))
        energy = item.Energy(lot["lot"], (claim["source"]["id"], 1), 2, False)
        outputs = item.prepare(self.db, "pc", actor, dict(claim, component="b"), event,
                               reviewed_vessels=vessels, energy_state=energy)
        self.assertEqual(outputs["payload"], dict(component="b", trait="resistant"))
        for bad in ("c", "missing", None):
            with self.assertRaisesRegex(ValueError, "choose a fire component"):
                item.prepare(self.db, "pc", actor, dict(claim, component=bad), event,
                             reviewed_vessels=vessels, energy_state=energy)
        # The caller projects the trait once into the normal post-DR mitigation.
        part = dict(type="fire", raw=8, armor=True, traits=[outputs["payload"]["trait"]])
        self.assertEqual(adjudication.mitigation([part], 3, 0), [Fraction(5, 2)])

    def test_ward_requires_a_new_stabilizable_living_transition(self):
        actor, lot, claim, vessels = self.claim("ward_of_the_last_breath")
        actor["life"], actor["resources"]["hp"] = "dying", 0
        event = item.Event("zero-hp", "pc", "enter_dying", living=True, stabilization_possible=True)
        energy = item.Energy(lot["lot"], (claim["source"]["id"], 1), 1, False)
        def prepare(e=event, **kwargs):
            return item.prepare(self.db, "pc", actor, claim, e, reviewed_vessels=vessels,
                                energy_state=energy, **kwargs)
        result = prepare()
        self.assertEqual((result["operation"], result["reaction"], result["charge_cost"]), ("stabilize", False, 1))
        self.assertEqual(result["payload"], {})
        for denied in (replace(event, living=False), replace(event, stabilization_possible=False)):
            with self.assertRaisesRegex(ValueError, "no eligible dying transition"):
                prepare(denied)
        with self.assertRaisesRegex(ValueError, "already used"):
            prepare(used={result["use"]})
        actor["life"] = "dead"
        with self.assertRaisesRegex(ValueError, "no eligible dying transition"):
            prepare()


class FixedFacility(unittest.TestCase):
    def setUp(self):
        self.site = facility.Facility("fixture.fixed", ("fixture.bench", 1), ("fixture.place", 1),
                                      "owner", "operator", "bench", "basic", 4, 1, True)
        self.grant = facility.Grant(self.site.id, "pc", "operator", 0, 1800, False)

    def access(self, **overrides):
        args = dict(principal="pc", place=self.site.place, accessible=True, grant=self.grant, now=0,
                    capability="bench", batch=1)
        return facility.authorize(self.site, **(args | overrides))

    def test_explicit_terms_and_access_before_placement_or_payment(self):
        self.assertEqual(facility.validate(self.site, fixture_capabilities={"bench"}), self.site)
        for site in (replace(self.site, active_slots=True), replace(self.site, type_ref=("fixture.bench", 0)),
                     replace(self.site, batch_limit=0), replace(self.site, grade="free")):
            with self.assertRaises(ValueError):
                facility.validate(site, fixture_capabilities={"bench"})
        self.assertEqual(self.access(), ("basic", 1800))
        for mismatch in ({"principal": "owner", "grant": None}, {"place": ("fixture.place", 2)}, {"place": None},
                         {"now": 1800}, {"accessible": False}, {"batch": 5}, {"capability": "alchemy_lab"},
                         {"grant": replace(self.grant, revoked=True)}, {"grant": replace(self.grant, grantor="pc")}):
            with self.subTest(mismatch=mismatch), self.assertRaises(ValueError):
                self.access(**mismatch)
        self.site = replace(self.site, operational=False)
        with self.assertRaisesRegex(ValueError, "unavailable"):
            self.access()

    def test_capacity_and_interrupted_eligible_seconds(self):
        first, second = (facility.Claim(self.site.id, key, "keen-edge") for key in ("pc", "other"))
        facility.check_slot(self.site, first, [])
        with self.assertRaisesRegex(ValueError, "no available slot"):
            facility.check_slot(self.site, second, [first])
        facility.check_slot(self.site, second, [])
        self.assertEqual(facility.eligible_seconds(0, 2400, 1800), 1800)
        self.assertEqual(facility.eligible_seconds(2400, 7800), 5400)
        with self.assertRaises(ValueError):
            facility.eligible_seconds(2400, 2300)
