"""M8.3 shared primitives: bounded persistent features (R-M8-03), restraint destruction (R-M8-05), the container
seal, and the S3 check-modifier batch (Warmth, Animal Vigor, Comfort)."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import test_m8_creatures as tc
import test_m8_spells as sp
from test_m3 import DART, Faces
from engine import catalogue_map as cm, characters as c, encounter as e, features as f, kernel as k, portable

ROOT = Path(__file__).resolve().parents[1]
SNARE, SEAL = sp.ref("arcane.arcane_snare"), sp.ref("arcane.arcane_seal")
WARMTH, VIGOR, COMFORT, PAIN = (sp.ref("flame.warmth"), sp.ref("verdance.animal_vigor"), sp.ref("radiance.comfort"),
                                sp.ref("umbra.phantom_pain"))
LV2 = sp.AreaDamage.LV2


def req(spell):
    return cm.SPELLS[spell["id"]]["program"]["requirements"] if spell["id"] in cm.SPELLS else ["somatic", "mental", "authored target and limitations satisfied"]


class Base(sp.M3):
    """The creature fixture's helpers without inheriting its tests."""
    dm, spawn = tc.Creatures.dm, tc.Creatures.spawn

    def setUp(self):
        super().setUp()
        from engine import catalogue_integration as ci, equipment as eq
        eq.import_equipment(self.db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        ci.import_population(self.db, tc.ARCHIVE)
    learn = sp.Protection.learn

    def features(self, kind=None):
        q = "SELECT * FROM feature" + (" WHERE kind=?" if kind else "") + " ORDER BY id"
        return [dict(r) for r in self.db.execute(q, (kind,) if kind else ())]

    def bind(self, target, faces=(19,), caster="sn"):
        return self.op(dict(op="cast", actor=caster, target=target, spell=SNARE, distance_m=15, requirements=req(SNARE),
                            vitality=False, public=True), list(faces))

    def strike(self, who, feature, faces, hit=None, **kw):
        terms = dict(spell=DART, distance_m=5, requirements=req(DART), vitality=False) if "weapon" not in kw else {}
        return self.dm("strike_feature", list(faces), actor=who, feature=feature, hit=hit or {"automatic": "Unresisting restraint"},
                       reason="Synthetic strike", public=True, **(terms | kw))

    def unchanged(self, fn, pattern):
        rev, before = k.state(self.db)["revision"], self.features()
        with self.assertRaisesRegex(ValueError, pattern):
            fn()
        self.assertEqual((k.state(self.db)["revision"], self.features()), (rev, before))

    def rested(self, who):
        if c.load(self.db, who)["resources"]["mp"] < 4:
            self.op(dict(op="rest", actor=who, seconds=28800, safe=True))


class Restraints(Base):
    def test_spell_restraint_is_a_feature_destroyed_at_zero(self):
        SNARE, DART = sp.ref("arcane.arcane_snare"), sp.ref("arcane.force_dart")
        self.learn("sn", [SNARE, DART], **LV2)
        self.make("foe")
        out = self.bind("foe")
        hold = out["effect_id"]
        [row] = self.features("hold")
        self.assertEqual((row["id"], row["hold"], row["hp"], row["hp_max"], row["dr"], row["owner"], row["subject_actor"],
                          row["origin"], row["source"]), (hold, hold, 12, 12, 0, "sn", "foe", "spell", "arcane.arcane_snare"))
        # Refusals before any RNG or mutation: player request, out-of-bounds DC, unknown feature, no durability.
        rev = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            k.transact(self.db, dict(id="p", expected_revision=rev, actions=[dict(
                op="strike_feature", actor="sn", feature=hold, hit={"automatic": "x"}, reason="x", public=True,
                spell=DART, distance_m=5, requirements=req(DART), vitality=False)]), Faces([8]))
        self.unchanged(lambda: self.strike("sn", hold, [8], hit={"dc": 40, "basis": "x"}), "outside allowed range")
        self.unchanged(lambda: self.strike("sn", hold, [8], hit={"dc": 12}), "hit basis")
        self.unchanged(lambda: self.strike("sn", "nothing", [8]), "unknown feature")
        self.unchanged(lambda: self.strike("sn", hold, [8], distance_m=99), "out of range")
        spi = c.derived(self.db, c.load(self.db, "sn"))["effective"]["SPI"]
        mp = c.load(self.db, "sn")["resources"]["mp"]
        hit = self.strike("sn", hold, [7 - spi])                                   # 1d8+SPI = 7 against DR 0
        self.assertEqual((hit["damage"], hit["destroyed"]), (7, False))
        self.assertTrue(hit["payment"]["mp"] >= 1)                                 # the authored cost, paid once
        self.assertEqual(c.load(self.db, "sn")["resources"]["mp"], mp - hit["payment"]["mp"])
        self.assertEqual(self.features("hold")[0]["hp"], 5)
        missed = self.strike("sn", hold, [1, 8], hit={"dc": 15, "basis": "A struggling target"})
        self.assertEqual((missed["hit"], self.features("hold")[0]["hp"]), (False, 5))   # a miss still costs the spell
        self.rested("sn")
        done = self.strike("sn", hold, [8 - spi])
        self.assertTrue(done["destroyed"])
        self.assertEqual((self.features(), e.maintained(self.db, "sn")), ([], []))
        self.assertIsNone(self.db.execute("SELECT 1 FROM condition_instance WHERE target='foe'").fetchone())

    def test_escape_concentration_and_dismissal_end_the_feature(self):
        self.learn("sn", [SNARE, DART], **LV2)
        self.make("foe")
        self.bind("foe")
        self.op(dict(op="release_condition", actor="foe", target="foe", source="sn", condition="restrained",
                     route="escape", reason="Struggles free", public=True, ability=dict(attribute="AGI", skill="Acrobatics",
                                                                                         feasible=True)), [20, 1])
        self.assertEqual(self.features(), [])
        self.rested("sn")
        self.bind("foe")
        self.op(dict(op="rest", actor="sn", seconds=28800, safe=True, release_concentration=True))
        self.assertEqual(self.features(), [])
        self.bind("foe")
        self.op(dict(op="advance", seconds=61))                                     # one minute: expiry
        self.assertEqual(self.features(), [])

    def test_web_is_a_creature_hold_feature(self):
        self.make("pc")
        self.spawn("sp", "creature.giant_spider")
        out = self.op(dict(op="creature_ability", actor="sp", ability="web", targets=[dict(target="pc", distance_m=5)],
                           reason="Synthetic contest", public=True), [1])
        self.assertEqual(out["targets"]["pc"], {"restrained": True, "hold_hp": 4})
        [web] = self.features("hold")
        self.assertEqual((web["origin"], web["owner"], web["hp"], web["dr"], web["source"]), ("creature", "sp", 4, 0, "creature.giant_spider"))
        spi = c.derived(self.db, c.load(self.db, "pc"))["effective"]["SPI"]
        done = self.strike("pc", web["id"], [max(1, 4 - spi)])                         # the held creature cuts free
        self.assertTrue(done["destroyed"])
        self.assertEqual((self.features(), self.db.execute("SELECT count(*) FROM condition_instance").fetchone()[0]), ([], 0))

    def test_feature_strike_needs_presence(self):
        self.make("pc")
        other = self.db.execute("SELECT id FROM identity_ref WHERE kind='place' AND id!=? ORDER BY id LIMIT 1",
                                (c.load(self.db, "pc")["place"]["id"],)).fetchone()[0]
        far = self.dm("introduce_object", place=other, label="Distant door", object="door", material="oak", hp=6, public=False)["feature"]
        self.unchanged(lambda: self.strike("pc", far, [8]), "not here")


class Objects(Base):
    def box(self, **kw):
        place = c.load(self.db, "pc")["place"]["id"]
        terms = dict(place=place, label="Iron strongbox", object="container", material="iron", closed=True, public=False) | kw
        return self.dm("introduce_object", **terms)["feature"]

    def test_dm_objects_are_bounded_and_carry_only_authored_durability(self):
        self.make("pc")
        place = c.load(self.db, "pc")["place"]["id"]
        self.unchanged(lambda: self.box(object="castle"), "unknown object kind")
        self.unchanged(lambda: self.box(place="nowhere"), "missing authored place")
        self.unchanged(lambda: self.box(dr=3), "authored durability")
        self.unchanged(lambda: self.box(object="surface"), "only a container or door")
        self.unchanged(lambda: self.box(hp=900), "outside allowed range")
        plain = self.box()
        self.unchanged(lambda: self.strike("pc", plain, [8]), "no authored durability")
        rev = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            k.transact(self.db, dict(id="p", expected_revision=rev, actions=[dict(
                op="introduce_object", place=place, label="x", object="door", material="oak", public=False)]))
        sturdy = self.box(hp=10, dr=2)
        spi = c.derived(self.db, c.load(self.db, "pc"))["effective"]["SPI"]
        self.assertEqual(self.strike("pc", sturdy, [8 - spi])["damage"], 6)          # 8 against DR 2
        self.assertEqual(f.row(self.db, sturdy)["hp"], 4)
        view = f.player_view(self.db, place)
        self.assertEqual({v["feature"] for v in view}, {plain, sturdy})
        self.assertTrue(all(set(v) <= {"feature", "kind", "label", "object", "holding", "on"} for v in view))  # no HP/DR
        seen = k.context(self.db, {"scope": place, "viewer": "pc"})["features"]
        self.assertEqual(seen, view)
        self.assertNotIn("hp", json.dumps(seen))
        self.assertNotIn("features", k.context(self.db, {"scope": "nowhere", "viewer": "pc"}))
        self.dm("remove_object", feature=plain, reason="Carried off scene", public=False)
        for n in range(f.PER_PLACE - 1):
            self.box(label=f"Crate {n}")
        self.unchanged(lambda: self.box(), "too many objects")

    def test_damage_spells_with_object_targets_strike_features(self):
        lance, spear, jet = sp.ref("arcane.force_lance"), sp.ref("frost.glacial_spear"), sp.ref("frost.water_jet")
        self.make("pc")
        door = self.box(object="door", label="Ice-bound door", material="oak", hp=40, dr=1)
        for spell, dice in ((lance, [3, 3]), (spear, [2, 2, 2])):
            with self.subTest(spell=spell["id"]):
                self.learn("ev" + spell["id"][-4:], [spell], **LV2)
                who = "ev" + spell["id"][-4:]
                spi = c.derived(self.db, c.load(self.db, who))["effective"]["SPI"]
                out = self.strike(who, door, dice, spell=spell, requirements=req(spell), distance_m=10)
                self.assertEqual(out["damage"], sum(dice) + spi - 1)               # no conditional penetration
        self.learn("wj", [jet], **LV2)
        self.unchanged(lambda: self.strike("wj", door, [4, 4], spell=jet, requirements=req(jet), distance_m=10),
                       "no authored object strike")                                 # its push rider has no object terms

    def test_arcane_seal_raises_opening_dc_and_ends_with_its_lifetime(self):
        SEAL = sp.ref("arcane.arcane_seal")
        self.make("pc")
        self.learn("mage", [SEAL, DART], **LV2)
        box = self.box(hp=10)
        cast = lambda **kw: self.op(dict(op="cast", actor="mage", spell=SEAL, distance_m=0, requirements=req(SEAL),
                                         vitality=False, public=True) | kw)
        self.unchanged(lambda: cast(target="pc"), "closed container feature")
        chest = self.box(closed=False, label="Open chest")
        self.unchanged(lambda: cast(feature=chest), "one closed container")
        out = cast(feature=box)
        [seal] = self.features("seal")
        self.assertEqual((seal["id"], seal["effect"], seal["subject_feature"], json.loads(seal["terms"])["bonus"]),
                         (out["effect_id"], out["effect_id"], box, 3))

        def opening(by="lockpicking", dm=True):
            action = dict(op="character_check", actor="pc", attribute="AGI", skill="Lockpicking", modifier=0, dc=12,
                          stakes="Synthetic lock", public=True, opening=dict(feature=box, by=by))
            rev = k.state(self.db)["revision"]
            k.transact(self.db, dict(id=f"o-{rev}", expected_revision=rev, actions=[action]), Faces([10]), dm=dm)
            return json.loads(self.db.execute("SELECT terms FROM dice ORDER BY rowid DESC LIMIT 1").fetchone()[0])["dc"]

        self.assertEqual(opening(), 15)
        self.assertEqual(opening("force"), 15)
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            opening(dm=False)
        with self.assertRaisesRegex(ValueError, "force or lockpicking"):
            opening("charm")
        self.rested("mage")
        again = cast(feature=box)                                                     # a recast replaces the caster's seal
        self.assertEqual([s["id"] for s in self.features("seal")], [again["effect_id"]])
        self.op(dict(op="advance", seconds=28801))                                    # 8 h: the seal lapses
        self.assertEqual((self.features("seal"), opening()), ([], 12))
        self.rested("mage")
        cast(feature=box)
        spi = c.derived(self.db, c.load(self.db, "mage"))["effective"]["SPI"]
        self.rested("mage")
        self.strike("mage", box, [8 - spi]); self.rested("mage")
        self.assertTrue(self.strike("mage", box, [8 - spi])["destroyed"])           # the container and its seal end
        self.assertEqual([r["kind"] for r in self.features()], ["object"])           # only the open chest remains
        self.assertIsNone(self.db.execute("SELECT 1 FROM effect WHERE channel='seal:container'").fetchone())


class Modifiers(Base):
    def put(self, who, spell, target, distance=0):
        self.rested(who)
        return self.op(dict(op="cast", actor=who, target=target, spell=spell, distance_m=distance, requirements=req(spell),
                            vitality=False, public=True))["effect_id"]

    def check(self, who, skill, effects, attribute="VIT", context=None):
        a = dict(op="character_check", actor=who, attribute=attribute, skill=skill, modifier=0, dc=10,
                 stakes="Synthetic stakes", public=True, effects=effects)
        if context:
            a.update(context=context, circumstances="Synthetic exposure")
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"c-{rev}", expected_revision=rev, actions=[a]), Faces([10]), dm=True)["outcomes"][0]["total"]

    def test_warmth_scopes_cold_exposure(self):
        WARMTH = sp.ref("flame.warmth")
        self.learn("fl", [WARMTH])
        self.make("pc")
        base = self.check("pc", "Endurance", [])
        fx = self.put("fl", WARMTH, "pc", 5)
        self.assertEqual(self.check("pc", "Endurance", [fx], context="resistance"), base + 2)
        self.assertEqual(self.check("pc", "Survival", [fx]) - self.check("pc", "Survival", []), 2)
        self.unchanged(lambda: self.put("fl", WARMTH, "pc", 6), "out of range")

    def vigor(self, target, **kw):
        VIGOR = sp.ref("verdance.animal_vigor")
        return self.op(dict(dict(op="cast", actor="vd", target=target, spell=VIGOR, distance_m=0, willing=True,
                                 requirements=cm.SPELLS["verdance.animal_vigor"]["program"]["requirements"],
                                 vitality=False, public=True), **kw))

    def test_animal_vigor_needs_reviewed_pinned_animal_eligibility(self):
        """Round two A6: a reviewed, digest-pinned animal classification; wolf positive, Elder Treant negative,
        marginal rows and characters refused before payment; willingness stays a separate declaration."""
        from engine import creatures as cr
        VIGOR = sp.ref("verdance.animal_vigor")
        self.learn("vd", [VIGOR], **LV2)
        self.make("pc")
        for ident, entry in (("wolf", "creature.wolf"), ("treant", "creature.elder_treant"),
                             ("hound", "creature.ember_hound"), ("frog", "creature.giant_frog")):
            self.spawn(ident, entry, near="pc")
        self.assertEqual(cr.ANIMAL_ELIGIBILITY["creature.wolf"][0], "ordinary")
        self.assertEqual(cr.ANIMAL_ELIGIBILITY["creature.elder_treant"][0], "no")
        mp = c.load(self.db, "vd")["resources"]["mp"]
        self.unchanged(lambda: self.vigor("treant"), "needs an animal target")
        self.unchanged(lambda: self.vigor("hound"), "ambiguous animal eligibility")
        self.unchanged(lambda: self.vigor("pc"), "needs a living animal target")
        self.unchanged(lambda: self.vigor("wolf", willing=False), "must be willing")
        req = cm.SPELLS["verdance.animal_vigor"]["program"]["requirements"]
        self.unchanged(lambda: self.op(dict(op="cast", actor="vd", target="wolf", spell=VIGOR, distance_m=0,
                                            requirements=req, vitality=False, public=True)), "declare the animal's willingness")
        self.assertEqual(c.load(self.db, "vd")["resources"]["mp"], mp)
        out = self.vigor("wolf")
        self.assertEqual(self.db.execute("SELECT target, channel, power FROM effect WHERE id=?", (out["effect_id"],)).fetchone()[:],
                         ("wolf", "check:endurance", 2))
        self.vigor("frog")   # an animal, though not an ordinary one

    def test_animal_eligibility_is_pinned_to_each_reviewed_source_revision(self):
        import json as _json
        from engine import creatures as cr, kernel as kk
        pins = _json.loads((kk.ROOT / "catalogues/m6-pins.json").read_text())
        creatures = [key for key in pins if key.startswith("creature.")]
        self.assertEqual(sorted(cr.ANIMAL_ELIGIBILITY), sorted(creatures))
        for key, (kind, basis, revisions) in cr.ANIMAL_ELIGIBILITY.items():
            self.assertIn(kind, ("ordinary", "animal", "review", "no"))
            self.assertEqual(revisions[1], pins[key])
            if 2 in revisions: self.assertEqual(revisions[2], cr.AMENDMENT_PINS[key])
        counts = {kind: sum(v[0] == kind for v in cr.ANIMAL_ELIGIBILITY.values()) for kind in ("ordinary", "animal", "review", "no")}
        self.assertEqual(counts, {"ordinary": 20, "animal": 10, "review": 30, "no": 40})

    def test_comfort_reduces_pain_on_checks_only(self):
        COMFORT = sp.ref("radiance.comfort")
        self.learn("um", [PAIN])
        self.learn("rd", [COMFORT])
        self.make("foe")
        self.spawn("golem", "creature.clay_servant", near="foe")
        self.op(dict(op="cast", actor="um", target="foe", spell=PAIN, distance_m=15, requirements=req(PAIN),
                     vitality=False, public=True), [19])
        pained = self.check("foe", "Athletics", [], attribute="STR")
        self.unchanged(lambda: self.put("rd", COMFORT, "golem"), "nonliving")
        self.put("rd", COMFORT, "foe")
        self.assertEqual(self.check("foe", "Athletics", [], attribute="STR"), pained + 1)   # pain 2 reduced by 1
        self.put("rd", COMFORT, "foe")                                                       # a recast replaces
        self.assertEqual(self.db.execute("SELECT count(*) FROM effect WHERE channel='relief:pain'").fetchone()[0], 1)
        self.assertEqual(e.afflictions(self.db, "foe")[0], 2)                                # attacks keep the penalty


class Grouped(Base):
    def test_shared_mend_two_named_recipients_one_payment(self):
        mend = sp.ref("radiance.shared_mend")
        self.learn("md", [mend], **LV2)
        self.make("pusher")
        for who in ("a", "b", "x"):
            self.make(who)
            self.op(dict(op="trauma", actor="pusher", target=who, reason="A fall", category="traumatic",
                         harm=dict(sp.HARM, lethal=False), count=3, sides=6, flat=0, public=True), [6, 6, 6] + sp.TRAIL)
        hp = {w: c.load(self.db, w)["resources"]["hp"] for w in ("a", "b")}
        spi = c.derived(self.db, c.load(self.db, "md"))["effective"]["SPI"]
        base = dict(op="cast", actor="md", spell=mend, requirements=req(mend), vitality=False, public=True)
        named = lambda *ids, d=5: [dict(target=i, distance_m=d, willing=True) for i in ids]
        mp = c.load(self.db, "md")["resources"]["mp"]
        self.unchanged(lambda: self.op({**base, "targets": named("a", "b", "x")}), "too many recipients")
        self.assertEqual(c.load(self.db, "md")["resources"]["mp"], mp)
        self.unchanged(lambda: self.op({**base, "targets": named("a", "b", d=6)}), "out of range")
        self.unchanged(lambda: self.op({**base, "targets": named("a", "a")}), "must be distinct")
        out = self.op({**base, "targets": named("a", "b")}, [2, 5])                 # one die and SPI per recipient
        got = {w: c.load(self.db, w)["resources"]["hp"] - hp[w] for w in ("a", "b")}
        self.assertEqual(got, {"a": max(0, 2 + spi), "b": max(0, 5 + spi)})
        self.assertEqual(c.load(self.db, "md")["resources"]["mp"], mp - out["payment"]["mp"])


import test_m81_perk_tranche as tp  # noqa: E402


class WeaponStrikes(tp.Tranche):
    """Weapon strikes on a feature: authored dice, attribute and intrinsic terms only; no perk or binding riders."""
    for _name in [n for n in dir(tp.Tranche) if n.startswith("test_")]:
        locals()[_name] = None

    def target(self, hp=30, dr=0):
        place = c.load(self.db, "pc")["place"]["id"]
        return self.dm("introduce_object", place=place, label="Oak door", object="door", material="oak", hp=hp, dr=dr,
                       closed=True, public=False)["feature"]

    def blow(self, weapon, feature, faces, hit=None, **kw):
        return self.dm("strike_feature", list(faces), actor="pc", feature=feature, hit=hit or {"dc": 12, "basis": "A barred door"},
                       reason="Synthetic blow", public=True, weapon=tp.W(weapon), skill=kw.pop("skill", "Bladed Weapons"),
                       attribute=kw.pop("attribute", "STR"), **kw)

    def test_melee_strike_terms_and_refusals(self):
        self.person("pc", stats={"STR": 5}, perks=["perk.str.heavy_hitter"], gear=[self.held("greatsword", "both")])
        door = self.target(dr=2)
        out = self.blow("greatsword", door, [15, 3, 3])                    # 2d6+STR, no Heavy Hitter, DR 2
        self.assertEqual((out["hit"], out["damage"]), (True, 3 + 3 + 5 - 2))
        self.assertEqual(f.row(self.db, door)["hp"], 30 - 9)
        self.assertFalse(self.blow("greatsword", door, [2])["hit"])          # a miss rolls no damage
        crit = self.blow("greatsword", door, [20, 1, 1, 1, 1])               # base dice doubled, attribute once
        self.assertEqual(crit["damage"], 4 + 5 - 2)
        rev = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, "skill does not match"):
            self.blow("greatsword", door, [15, 3, 3], skill="Blunt Weapons")
        with self.assertRaisesRegex(ValueError, "invalid attack attribute"):
            self.blow("greatsword", door, [15, 3, 3], attribute="AGI")
        self.assertEqual(k.state(self.db)["revision"], rev)

    def test_siegebreaker_doubles_after_dr_on_doors_and_surfaces_only(self):
        from unittest import mock
        key = "perk.str.siegebreaker"
        prog = cm.perk_program(tp.perk(key), c.record(self.db, tp.perk(key), {"perk"}))
        self.assertEqual((prog["effects"], cm.perk_status(prog)), ({"structure_damage_multiplier": 2}, "complete"))
        with self.assertRaisesRegex(ValueError, "perk not yet executable|missing or circular perk prerequisite"):
            self.person("pc", stats={"STR": 5}, perks=["perk.str.laborers_strength", key])   # locked: prerequisite pending
        self.person("pc", stats={"STR": 5}, gear=[self.held("greatsword", "both")])
        door = self.target(dr=2)
        place = c.load(self.db, "pc")["place"]["id"]
        chest = self.dm("introduce_object", place=place, label="Chest", object="container", material="oak", hp=30, dr=2,
                        closed=True, public=False)["feature"]
        effects = {k: [v] for k, v in prog["effects"].items()}
        with mock.patch.object(c, "perk_effects", lambda db, actor: effects):
            self.assertEqual(self.blow("greatsword", door, [15, 3, 3])["damage"], (3 + 3 + 5 - 2) * 2)
            self.assertEqual(self.blow("greatsword", chest, [15, 3, 3])["damage"], 3 + 3 + 5 - 2)   # not a structure
        self.assertEqual(self.blow("greatsword", door, [15, 3, 3])["damage"], 3 + 3 + 5 - 2)        # without the perk

    def test_ranged_weapon_strikes_stay_blocked(self):
        ammo = c.record(self.db, tp.W("shortbow"), {"weapon"})["profile"]["ammunition_id"]
        self.person("pc", stats={"AGI": 5}, gear=[self.held("shortbow", "both"), dict(entry={"id": ammo, "version": 1},
                                                                                      location="pouch", count=20)])
        door = self.target()
        with self.assertRaisesRegex(ValueError, "ranged strike"):
            self.blow("shortbow", door, [15, 3], skill="Archery", attribute="AGI")


class Persistence(Base):
    def live(self):
        self.learn("sn", [SNARE, DART], **LV2)
        self.make("foe")
        self.make("pc")
        hold = self.bind("foe")["effect_id"]
        spi = c.derived(self.db, c.load(self.db, "sn"))["effective"]["SPI"]
        self.strike("sn", hold, [3 - spi if spi < 3 else 1])
        self.spawn("sp", "creature.giant_spider", near="pc")
        self.op(dict(op="creature_ability", actor="sp", ability="web", targets=[dict(target="pc", distance_m=5)],
                     reason="Synthetic contest", public=True), [1])
        return hold

    def test_export_restore_and_exact_retry(self):
        hold = self.live()
        before = self.features()
        out = self.root / "save.zip"
        receipt = portable.export(self.db, out)
        restored = portable.verified_restore(out, self.root / "r", receipt)
        self.assertEqual((restored["build"], restored["schema"]), ("6.0-master-M8.4", 11))   # round two layout
        db = k.connect(self.root / "r/state.sqlite")
        self.addCleanup(db.close)
        self.assertEqual([dict(r) for r in db.execute("SELECT * FROM feature ORDER BY id")], before)
        rev = k.state(self.db)["revision"]
        q = dict(id="retry", expected_revision=rev, actions=[dict(op="strike_feature", actor="sn", feature=hold,
                 hit={"automatic": "x"}, reason="x", public=True, spell=DART, distance_m=5, requirements=req(DART), vitality=False)])
        first = k.transact(self.db, q, Faces([1]), dm=True)
        self.assertEqual(k.transact(self.db, q, Faces([8]), dm=True), first)             # replayed, no reroll or debit
        self.assertEqual(k.state(self.db)["revision"], rev + 1)

    def tampered(self, sql, pattern):
        hold = self.live()
        self.db.execute("PRAGMA foreign_keys=off")
        self.db.execute(sql.replace("HOLD", hold))
        self.db.execute("PRAGMA foreign_keys=on")
        with self.assertRaisesRegex(ValueError, pattern):
            portable.validate(self.db)

    def test_audit_rejects_tampered_features(self):
        cases = [("UPDATE feature SET hp_max=40,hp=40 WHERE id='HOLD'", "does not match its spell"),
                 ("UPDATE feature SET dr=3 WHERE id='HOLD'", "does not match its spell"),
                 ("UPDATE feature SET owner='pc' WHERE id='HOLD'", "does not match its spell"),
                 ("DELETE FROM feature WHERE id='HOLD'", "without its feature"),
                 ("UPDATE feature SET terms='{\"condition\": \"restrained\"}' WHERE id='HOLD'", "non-canonical"),
                 ("UPDATE feature SET revision=999 WHERE id='HOLD'", "from the future"),
                 ("UPDATE feature SET hp_max=9,hp=4 WHERE kind='hold' AND origin='creature'", "match its creature")]
        for sql, pattern in cases:
            with self.subTest(sql=sql):
                self.setUp()
                self.tampered(sql, pattern)

    def test_m82_save_with_live_holds_upgrades_exactly(self):
        """The frozen M8.2 (schema 9) save built by review/m8/m83/build_m82_fixture.py at 90a73ec."""
        src = ROOT / "tests/fixtures/m82-holds.zip"
        receipt = json.loads((ROOT / "tests/fixtures/m82-holds.receipt.json").read_text())
        self.assertEqual(receipt["sha256"], "3663777f449b9058805b394778f91b6037e1e6a402dcaa2c82becc675efad373")
        out = portable.verified_restore(src, self.root / "up", receipt)
        self.assertEqual((out["build"], out["schema"]), ("6.0-master-M8.2", 9))     # the archive as authored
        db = k.connect(self.root / "up/state.sqlite")
        self.addCleanup(db.close)
        self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 11)   # upgraded through schema 10 to 11
        rows = {r["origin"]: dict(r) for r in db.execute("SELECT * FROM feature")}
        snare = db.execute("SELECT * FROM effect WHERE spell='arcane.arcane_snare'").fetchone()
        self.assertEqual((rows["spell"]["id"], rows["spell"]["hp"], rows["spell"]["hp_max"], rows["spell"]["owner"]),
                         (snare["id"], snare["power"], 12, "sn"))
        self.assertEqual((rows["creature"]["hp"], rows["creature"]["owner"], rows["creature"]["subject_actor"]), (4, "sp", "pc"))
        portable.validate(db)
        self.assertEqual(portable.restore(src, self.root / "again")["build"], "6.0-master-M8.2")   # repeatable
        hit = k.transact(db, dict(id="after-upgrade", expected_revision=k.state(db)["revision"], actions=[dict(
            op="strike_feature", actor="pc", feature=rows["creature"]["id"], hit={"automatic": "Cutting the web"},
            reason="x", public=True, spell=DART, distance_m=0, requirements=req(DART), vitality=False)]), Faces([8]), dm=True)
        self.assertTrue(hit["outcomes"][0]["destroyed"])
        receipt2 = portable.export(db, self.root / "next.zip")
        self.assertEqual(receipt2["build"], "6.0-master-M8.4")

    def test_schema_9_reader_refuses_and_constraints_bound_durability(self):
        self.live()
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE feature SET hp=0 WHERE kind='hold'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE feature SET hp=hp_max+1 WHERE kind='hold'")
        with self.assertRaisesRegex(ValueError, "incompatible foundation database"):
            k.connect(self.path, 9)


if __name__ == "__main__":
    unittest.main()
