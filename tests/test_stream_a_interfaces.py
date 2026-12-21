"""Stream A call sites for Stream B (CLAUDE-INTERFACES.md A-I1..A-I3): authority, pre-RNG order, fail-closed."""
import unittest
from unittest import mock

import test_m81_perk_tranche as t81
from test_m3 import Faces
from engine import ancestry, kernel as k


class Interfaces(t81.Tranche):
    TERMS = dict(attribute="STR", skill="Athletics", modifier=0)
    battle = t81.Maneuvers.battle

    def shove(self, faces, dm=False, scope=True, outcome="displaced", footing="solid_ground"):
        defender = dict(self.TERMS, **({"ancestry_scope": {"claim": "grounded_stance"}} if scope else {}))
        action = dict(op="maneuver", actor="pc", public=True, name="shove", target="foe", outcome=outcome,
                      opposition=dict(attacker=self.TERMS, defender=defender, binary="threshold"))
        if footing:
            action["footing"] = footing
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"shove-{rev}", expected_revision=rev, actions=[action]), Faces(faces), dm=dm)["outcomes"][0]

    def sp(self, who="pc"):
        return self.worker(who)["resources"]["sp"]

    def test_footing_is_dm_only_and_scope_needs_its_native_cause(self):
        self.battle()
        rev = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.shove([12, 11])
        with self.assertRaisesRegex(ValueError, "no native cause"):
            self.shove([12, 11], dm=True, footing=None)
        with self.assertRaisesRegex(ValueError, "no native cause"):
            self.shove([12, 11], dm=True, outcome="prone")
        with self.assertRaisesRegex(ValueError, "unknown typed footing"):
            self.shove([12, 11], dm=True, footing="ice")
        # Integration: the isolated guard ("awaits integration") is gone because Stream B's adapter is native here.
        # The real adapter refuses an actor holding no Dwarf (or chosen Mixed Heritage Dwarf) package, before any roll.
        with self.assertRaisesRegex(ValueError, "ancestry scope not held"):
            self.shove([12, 11], dm=True)
        self.assertEqual(k.state(self.db)["revision"], rev)

    def test_scope_is_resolved_before_either_roll_and_adds_to_the_defender(self):
        calls = []

        def opposition(db, actor, claim, skill, attribute, *, cause):
            calls.append((actor["profile"] if "profile" in actor else None, claim, skill, attribute, cause))
            return 2, False, "dwarf.grounded_stance"

        self.battle()
        before = self.sp()
        with mock.patch.object(ancestry, "opposition", opposition, create=True):
            out = self.shove([12, 11], dm=True)          # 12+bonus vs 11+bonus+2: the defender now wins
        self.assertEqual(out["applied"], False)
        self.assertEqual(out["ancestry_scope"], {"applied": "dwarf.grounded_stance", "advantage": False})
        self.assertEqual([c[1:] for c in calls], [("grounded_stance", "Athletics", "STR", "solid_ground_displacement")])
        self.assertEqual(before - self.sp(), 1)

        def refuses(*a, **kw):
            raise ValueError("ineligible ancestry scope")

        self.battle()
        rev, before = k.state(self.db)["revision"], self.sp()
        with mock.patch.object(ancestry, "opposition", refuses, create=True):
            with self.assertRaisesRegex(ValueError, "ineligible ancestry scope"):
                self.shove([], dm=True)                   # no faces: a roll before the refusal would fail differently
        self.assertEqual((k.state(self.db)["revision"], self.sp()), (rev, before))

    def test_scope_advantage_is_one_extra_defender_roll(self):
        self.battle()
        with mock.patch.object(ancestry, "opposition", lambda *a, **kw: (0, True, "x"), create=True):
            out = self.shove([12, 2, 13], dm=True)        # attacker 12; defender max(2, 13)
        self.assertFalse(out["applied"])

    def test_sight_dependence_reaches_the_item_reaction_triggers(self):
        from engine import bindings, encounter
        seen = []
        with mock.patch.object(bindings, "item_reaction", lambda db, t, d, spec, triggers: seen.append(set(triggers))):
            for declared in (True, False, None):
                attack = dict(target="foe", reaction_item={"lot": "x", "binding": {"id": "b", "version": 1}})
                if declared is not None:
                    attack["sight_dependent"] = declared
                encounter.prepare_physical_item(self.db, attack, {})
        self.assertEqual(seen, [{"physical_attack", "sight_attack"}, {"physical_attack"}, {"physical_attack"}])

    def test_area_item_use_is_dm_only_and_reaches_the_native_dispatcher(self):
        self.battle()
        rev = k.state(self.db)["revision"]
        action = dict(op="use_item", actor="pc", public=True, area={"point": "p", "distance_m": 3, "exposed": []})
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            k.transact(self.db, dict(id="throw", expected_revision=rev, actions=[action]), Faces([]))
        # Integration: the DM path now reaches Stream B's dispatcher (the isolated "awaits integration" guard is
        # gone); this deliberately incomplete action is refused there on its fields. Full native dose routing,
        # DM-only replay and zero-draw refusals are covered in test_integration.py.
        with self.assertRaisesRegex(ValueError, "missing or unexpected fields"):
            k.transact(self.db, dict(id="throw", expected_revision=rev, actions=[action]), Faces([]), dm=True)
        self.assertEqual(k.state(self.db)["revision"], rev)


if __name__ == "__main__":
    unittest.main()
