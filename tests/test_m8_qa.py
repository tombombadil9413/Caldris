"""Corrective tranche for independent QA findings QA-001 to QA-005 (Codex register at ecc1f8a).

Each test reproduces the reported scenario through real operations on a disposable synthetic save and asserts
the refusal leaves no change, then exercises the legitimate cases the correction must keep."""
import copy
import unittest
from pathlib import Path
import test_m8_spells as sp
from test_m3 import Faces, HARM
from test_m6 import pack
from test_m8_spells import ref, TRAIL
from engine import atlas, catalogue_map as cm, characters as c, equipment as eq, host, kernel as k, portable, world

ROOT = Path(__file__).resolve().parents[1]


class QA(sp.M3):
    learn = sp.Protection.learn
    adept = sp.AreaDamage.adept

    def dm(self, op, faces=(), **kw):
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"dm-{rev}", expected_revision=rev, actions=[dict(op=op, **kw)]),
                          Faces(faces), dm=True)["outcomes"][0]

    def tick(self, seconds):
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"tick-{rev}", expected_revision=rev, actions=[dict(op="advance", seconds=seconds)]),
                          Faces([]), dm=True)["outcomes"][0]

    def world(self, *people):
        world.install(self.db, pack())
        for who in people:
            self.dm("locate_fixture", actor=who, place="a")

    def walk(self, who, **kw):
        return self.dm("travel", actor=who, route="ab", mode="walk", background=True, **kw)

    def snapshot(self, *people):
        return [c.load(self.db, p)["resources"] for p in people], k.state(self.db)["revision"]

    def chorus_caster(self, who="dc"):
        chorus = ref("radiance.dawn_chorus")
        self.make(who, level=4, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA", "SPI"), 0) | {"INT": 3},
                  affinities=["Radiance"])
        self.op(dict(op="raise_attribute", actor=who, attribute="INT", points=2))
        self.op(dict(op="study_spell", actor=who, spell=chorus, method="master", source="Synthetic teacher",
                     seconds=10 ** 6, public=True), [20])
        return chorus

    def test_qa001_dawn_chorus_refuses_a_remote_recipient_before_payment(self):
        chorus = self.chorus_caster()
        for who in ("near", "away"):
            self.make(who)
        self.world("dc", "near", "away")
        self.walk("away")
        self.op(dict(op="rest", actor="near", seconds=60, safe=True))          # the walker is now in transit
        self.assertEqual(atlas.presence(self.db, "away")["kind"], "travel")
        req = cm.SPELLS["radiance.dawn_chorus"]["program"]["requirements"]
        base = dict(op="cast", actor="dc", spell=chorus, requirements=req, vitality=False, public=True)
        group = lambda *ids: [dict(target=i, distance_m=1, willing=True) for i in ids]
        before = self.snapshot("dc", "near", "away")
        for bad in (group("away"), group("near", "away")):                    # alone and in a mixed group
            with self.assertRaisesRegex(ValueError, "different locations|shared travel"):
                self.op({**base, "targets": bad}, [6] * 10)
            self.assertEqual(self.snapshot("dc", "near", "away"), before)     # no MP, HP or revision change
        out = self.op({**base, "targets": group("near")}, [3, 3])
        self.assertEqual(out["payment"]["mp"], 10)

    def test_qa001_fellow_travellers_in_one_party_may_share_a_group_cast(self):
        chorus = self.chorus_caster()
        self.make("mate")
        self.world("dc", "mate")
        for who in ("dc", "mate"):
            self.walk(who, party="caravan")
        self.tick(60)
        req = cm.SPELLS["radiance.dawn_chorus"]["program"]["requirements"]
        out = self.op(dict(op="cast", actor="dc", spell=chorus, requirements=req, vitality=False, public=True,
                           targets=[dict(target="mate", distance_m=1, willing=True)]), [3, 3])
        self.assertIn("mate", out["healed"])

    def test_qa003_fireball_refuses_a_departed_traveller_before_payment(self):
        fire = ref("flame.fireball")
        self.learn("ev", [fire], **sp.AreaDamage.LV2)
        for who in ("local", "gone"):
            self.make(who)
        self.world("ev", "local", "gone")
        self.walk("gone")
        self.op(dict(op="rest", actor="local", seconds=260, safe=True))         # 260 of the journey's seconds
        req = cm.SPELLS["flame.fireball"]["program"]["requirements"]
        blast = lambda exposed, faces: self.op(dict(
            op="cast", actor="ev", spell=fire, distance_m=20, requirements=req, vitality=False, public=True,
            shape="radius", exposed=[dict(target=x, basis="Declared in the radius", harm=HARM, cover="none") for x in exposed]), faces)
        before = self.snapshot("ev", "local", "gone")
        with self.assertRaisesRegex(ValueError, "different locations|shared travel"):
            blast(["local", "gone"], [19, 6, 6, 6, 19, 6, 6, 6] + TRAIL)
        self.assertEqual(self.snapshot("ev", "local", "gone"), before)
        out = blast(["local"], [19, 2, 2, 2] + TRAIL)
        self.assertTrue(out["targets"]["local"]["hit"])

    def test_qa003_a_remote_ally_cannot_cast_a_protective_reaction(self):
        ward = ref("radiance.radiant_ward")
        self.learn("rw", [ward])
        sp.Protection.master(self, "rw", ward, 6)                                  # mastered: may protect an ally
        for who in ("foe", "ally"):
            self.make(who)
        self.world("rw", "foe", "ally")
        self.walk("rw")
        self.op(dict(op="rest", actor="ally", seconds=60, safe=True))
        spec = dict(caster="rw", spell=ward, distance_m=1, vitality=False, willing=True,
                    requirements=cm.SPELLS["radiance.radiant_ward"]["program"]["requirements"])
        with self.assertRaisesRegex(ValueError, "different locations|shared travel"):
            sp.Protection.swing(self, "foe", "ally", [10], reaction="spell", reaction_spell=spec, supernatural=True)

    def held_weapon(self, who, weapon_id, hand="right"):
        weapon = {"id": weapon_id, "version": 1}
        actor = c.load(self.db, who)
        actor["gear"].append(dict(entry=weapon, location=hand, count=1))
        actor["carried_g"] = eq.mass(self.db, actor)
        self.db.execute("UPDATE actor SET document=? WHERE id=?", (k.encode(actor), who))
        return weapon

    def strike(self, who, weapon, skill, attribute, faces, **kw):
        return self.op(dict(op="attack", actor=who, target="dummy", reason="Synthetic contest", weapon=weapon,
                            skill=skill, attribute=attribute, modifier=0, advantage=False, disadvantage=False,
                            harm=HARM, public=True, **kw), list(faces) + TRAIL)

    def test_qa004_the_held_weapon_decides_proficiency_and_delivery(self):
        eq.import_equipment(self.db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        self.make("sw")
        self.make("dummy")
        sword = self.held_weapon("sw", "weapon.longsword")
        before = self.snapshot("sw", "dummy")
        with self.assertRaisesRegex(ValueError, "does not match the held weapon"):
            self.strike("sw", sword, "Archery", "AGI", [20], distance_m=100, effective_range_m=100)
        with self.assertRaisesRegex(ValueError, "not authored as thrown"):
            self.strike("sw", sword, "Bladed Weapons", "STR", [20], thrown=True, distance_m=5)
        self.assertEqual(self.snapshot("sw", "dummy"), before)
        self.assertTrue(self.strike("sw", sword, "Bladed Weapons", "STR", [18, 3])["hit"])
        self.make("th")
        dagger = self.held_weapon("th", "weapon.dagger")
        thrown = self.strike("th", dagger, "Bladed Weapons", "AGI", [18, 2], thrown=True, distance_m=8)
        self.assertTrue(thrown["hit"])                                          # legitimate thrown mode, own skill
        with self.assertRaisesRegex(ValueError, "beyond maximum range"):
            self.strike("th", dagger, "Bladed Weapons", "AGI", [20], thrown=True, distance_m=21)
        with self.assertRaisesRegex(ValueError, "throwing distance"):
            self.strike("th", dagger, "Bladed Weapons", "AGI", [20], thrown=True)
        self.assertTrue(self.strike("th", dagger, "Bladed Weapons", "AGI", [18, 2])["hit"])   # finesse melee
        with self.assertRaisesRegex(ValueError, "invalid unarmed"):
            self.strike("th", None, "Bladed Weapons", "STR", [20])
        self.assertTrue(self.strike("th", None, "Unarmed", "STR", [18, 2])["hit"])

    def snare(self, faces=(19,)):
        snare = ref("arcane.arcane_snare")
        return self.op(dict(op="cast", actor="sn", target="foe", spell=snare, distance_m=15, vitality=False, public=True,
                            requirements=cm.SPELLS["arcane.arcane_snare"]["program"]["requirements"]), list(faces))

    def test_qa005_a_restrained_creature_cannot_walk_away(self):
        self.learn("sn", [ref("arcane.arcane_snare")], **sp.AreaDamage.LV2)
        self.make("foe")
        self.world("sn", "foe")
        self.snare()
        before = self.snapshot("foe")
        for bg in (True, False):                                                 # background and foreground walks
            with self.assertRaisesRegex(ValueError, "movement restricted: restrained"):
                self.dm("travel", actor="foe", route="ab", mode="walk", background=bg)
        self.assertEqual(self.snapshot("foe"), before)
        self.assertIsNone(self.db.execute("SELECT 1 FROM journey WHERE actor='foe'").fetchone())
        with self.assertRaisesRegex(ValueError, "label|invalid"):                 # a wagon needs a declared carrier
            self.dm("travel", actor="foe", route="ab", mode="wagon", background=True)
        self.dm("travel", actor="foe", route="ab", mode="wagon", background=True, passenger="Bound and carted")
        self.assertEqual(atlas.presence(self.db, "foe")["kind"], "travel")         # carriage is distinct

    def grip(self, faces=(19,)):
        grip = ref("verdance.root_grip")
        return self.op(dict(op="cast", actor="sn", target="foe", spell=grip, distance_m=10, vitality=False, public=True,
                            requirements=cm.SPELLS["verdance.root_grip"]["program"]["requirements"]), list(faces))

    def test_qa005_a_hampered_walker_travels_at_half_pace(self):
        # Hampered halves movement; it is not total restraint. A hampered walker departs at half pace, a mount stays
        # refused, and the pace returns to full when the hold ends, keeping the progress made.
        self.learn("sn", [ref("verdance.root_grip")])
        self.make("foe")
        self.world("sn", "foe")
        self.assertEqual(self.grip()["restraint"], {"condition": "hampered"})
        with self.assertRaisesRegex(ValueError, "movement restricted: hampered"):
            self.dm("travel", actor="foe", route="ab", mode="horse", background=True)
        start = k.state(self.db)["seconds"]
        self.walk("foe")
        j = atlas.presence(self.db, "foe")
        full = j["duration"]
        self.assertEqual((j["terms"]["pace_divisor"], self.db.execute("SELECT due FROM journey WHERE actor='foe'").fetchone()[0]),
                         (2, start + 2 * full))
        self.tick(30)
        self.assertEqual(atlas.presence(self.db, "foe")["elapsed"], 15)
        portable.export(self.db, self.root / "half.zip"); portable.restore(self.root / "half.zip", self.root / "half")
        self.assertEqual(atlas.presence(k.connect(self.root / "half/state.sqlite"), "foe")["elapsed"], 15)
        self.tick(30)                                                            # the 1 min hold expires
        j = atlas.presence(self.db, "foe")
        self.assertEqual((j["elapsed"], "pace_divisor" in j["terms"]), (30, False))
        self.assertEqual(self.db.execute("SELECT due FROM journey WHERE actor='foe'").fetchone()[0], start + 60 + full - 30)
        self.tick(full - 30)
        self.assertEqual(atlas.presence(self.db, "foe"), dict(kind="place", place="b", version=1))

    def test_qa005_a_hold_on_a_walker_halves_pace_until_released(self):
        self.learn("sn", [ref("verdance.root_grip")])
        self.make("foe")
        self.world("sn", "foe")
        self.walk("foe", party="pair")
        self.walk("sn", party="pair")
        self.tick(30)
        self.grip()                                                              # cast on a fellow traveller
        j = atlas.presence(self.db, "foe")
        self.assertEqual((j["status"], j["terms"]["pace_divisor"], j["elapsed"]), ("moving", 2, 30))
        self.tick(20)
        self.assertEqual(atlas.presence(self.db, "foe")["elapsed"], 40)
        esc = dict(op="release_condition", actor="foe", target="foe", source="sn", condition="hampered",
                   route="escape", reason="Tears free", public=True, ability=dict(attribute="STR", skill="Athletics"))
        self.assertTrue(self.op(esc, [20, 1])["released"])
        j = atlas.presence(self.db, "foe")
        self.assertEqual((j["status"], "pace_divisor" in j["terms"], j["elapsed"]), ("moving", False, 40))
        self.tick(j["duration"] - 40)
        self.assertEqual(atlas.presence(self.db, "foe")["kind"], "place")

    def test_qa005_walking_resumes_after_expiry_and_a_hold_pauses_a_journey(self):
        self.learn("sn", [ref("arcane.arcane_snare")], **sp.AreaDamage.LV2)
        self.make("foe")
        self.world("sn", "foe")
        self.snare()
        self.op(dict(op="rest", actor="foe", seconds=61, safe=True))              # expiry ends the hold
        self.walk("foe", party="pair")
        self.walk("sn", party="pair")
        self.tick(30)
        self.assertEqual(atlas.presence(self.db, "foe")["status"], "moving")
        self.snare()                                                             # cast on a fellow traveller
        state = atlas.presence(self.db, "foe")
        self.assertEqual((state["status"], state["reason"]), ("paused", "movement restricted"))
        elapsed = state["elapsed"]
        with self.assertRaisesRegex(ValueError, "movement restricted"):
            self.dm("resume_travel", actor="foe", generation=state["generation"], basis="Tries to walk on")
        esc = dict(op="release_condition", actor="foe", target="foe", source="sn", condition="restrained",
                   route="escape", reason="Breaks free", public=True, ability=dict(attribute="STR", skill="Athletics"))
        self.assertTrue(self.op(esc, [20, 1])["released"])
        self.dm("resume_travel", actor="foe", generation=state["generation"], basis="Walks on")
        self.assertEqual(atlas.presence(self.db, "foe")["elapsed"], elapsed)      # no distance accrued while held

    def test_qa006_thrown_melee_weapons_keep_melee_damage(self):
        eq.import_equipment(self.db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        self.learn("th", [], perks=[], stats={"STR": 0, "AGI": 2, "VIT": 0, "INT": 0, "SPI": 0, "CHA": 0})
        self.make("dummy")
        dagger = self.held_weapon("th", "weapon.dagger")
        melee = self.strike("th", dagger, "Bladed Weapons", "AGI", [15, 3])
        thrown = self.strike("th", dagger, "Bladed Weapons", "AGI", [15, 3], thrown=True, distance_m=8)
        self.assertEqual((melee["damage"], thrown["damage"]), (5, 5))           # die 3 + AGI 2 (finesse), both deliveries
        self.assertEqual(self.strike("th", dagger, "Bladed Weapons", "STR", [15, 3], thrown=True, distance_m=8)["damage"], 3)   # STR 0
        self.learn("jv", [], perks=[], stats={"STR": 0, "AGI": 2, "VIT": 0, "INT": 0, "SPI": 0, "CHA": 0})
        javelin = self.held_weapon("jv", "weapon.javelin")                      # thrown, not finesse: STR only
        with self.assertRaisesRegex(ValueError, "invalid attack attribute"):
            self.strike("jv", javelin, "Polearms", "AGI", [15, 3], thrown=True, distance_m=10)
        self.assertEqual(self.strike("jv", javelin, "Polearms", "STR", [15, 3], thrown=True, distance_m=10)["damage"], 3)
        self.learn("weak", [], perks=[], stats={"STR": -1, "AGI": 2, "VIT": 0, "INT": 1, "SPI": 0, "CHA": 0})
        weak = self.held_weapon("weak", "weapon.javelin")                      # a negative STR also carries to damage
        self.assertEqual(self.strike("weak", weak, "Polearms", "STR", [15, 3], thrown=True, distance_m=10)["damage"], 2)
        self.learn("ar", [], perks=[], stats={"STR": 0, "AGI": 2, "VIT": 0, "INT": 0, "SPI": 0, "CHA": 0})
        bow = self.held_weapon("ar", "weapon.shortbow", hand="both")            # a bow: AGI accuracy, half of AGI to damage (B-1)
        actor = c.load(self.db, "ar")
        actor["gear"].append(dict(entry={"id": "item.arrow", "version": 1}, location="pouch", count=2))
        actor["carried_g"] = eq.mass(self.db, actor)
        self.db.execute("UPDATE actor SET document=? WHERE id=?", (k.encode(actor), "ar"))
        self.assertEqual(self.strike("ar", bow, "Archery", "AGI", [15, 3], distance_m=20)["damage"], 4)
        with self.assertRaisesRegex(ValueError, "invalid attack attribute"):
            self.strike("ar", bow, "Archery", "STR", [15, 3], distance_m=20)

    def test_qa007_a_weaker_dose_never_displaces_a_stronger_active_one(self):
        import test_m8_production as pr
        from engine import catalogue_integration as ci, encounter, portable, quantities as q
        eq.import_equipment(self.db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        ci.import_production(self.db, ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        self.make("u")
        give = lambda key, lot: pr.Consumables.give(self, "u", key, lot)
        use = lambda lot: self.op(dict(op="use_item", actor="u", lot=lot, public=True, safe=True))
        stride = lambda: encounter.protection(self.db, "u", "stride:ordinary")
        for key, lot in (("consumable.storm_dash", "dash"), ("consumable.windstride", "wind"), ("consumable.windstride", "wind2"),
                         ("consumable.storm_dash", "dash2"), ("consumable.stone_skin", "skin"), ("consumable.stone_guard", "guard")):
            give(key, lot)
        use("dash")                                         # +5 m for 60 s
        self.tick(30)
        use("wind")                                         # +2 m, its own 60 s: stronger still counts
        self.assertEqual(stride(), 5)
        portable.export(self.db, self.root / "q7.zip"); portable.restore(self.root / "q7.zip", self.root / "q7")
        self.assertEqual(encounter.protection(k.connect(self.root / "q7/state.sqlite"), "u", "stride:ordinary"), 5)
        self.tick(30)                                       # storm dash expires; windstride resumes, not extended
        self.assertEqual(stride(), 2)
        self.tick(30)
        self.assertEqual(stride(), 0)
        use("wind2"); use("dash2")                           # the other order
        self.assertEqual(stride(), 5)
        use("skin")                                          # 60 s application, then +1 DR
        use("guard")                                         # +2 DR
        self.assertEqual(encounter.protection(self.db, "u", "ward:physical"), 2)
        self.assertEqual(encounter.protection(self.db, "u", "stride:ordinary"), 0)   # 120 s of application elapsed

    def test_qa002_a_reused_xp_source_is_an_ordinary_refusal(self):
        self.make("hero")
        award = dict(op="award_xp", actor="hero", amount=2, source="reward", reason="Synthetic reward")
        rev = k.state(self.db)["revision"]
        first = k.transact(self.db, dict(id="xp-1", expected_revision=rev, actions=[award]), Faces([]))
        xp = c.load(self.db, "hero")["xp"]
        self.assertEqual(k.transact(self.db, dict(id="xp-1", expected_revision=rev, actions=[award]), Faces([])), first)
        guard = host.look(self.db, dict(viewer="hero"))["context"]["guard"]
        out = host.turn(self.db, dict(id="xp-2", guard=guard, actions=[award]))
        self.assertEqual((out["committed"], out["rejected"], out["error"]), (False, "invalid", "award source already used"))
        self.assertEqual(c.load(self.db, "hero")["xp"], xp)
        self.assertEqual(self.db.execute("SELECT count(*) FROM character_award WHERE source='reward'").fetchone()[0], 1)
        other = host.turn(self.db, dict(id="xp-3", guard=guard, actions=[dict(award, source="another")]))
        self.assertTrue(other["committed"])


if __name__ == "__main__":
    unittest.main()
