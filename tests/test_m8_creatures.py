"""M8E batch C1: pinned creature sheets, natural attacks, natural protection, rewards and harvest."""
import random
import unittest
from pathlib import Path
import test_m8_spells as sp
from test_m3 import Faces, HARM
from test_m8_spells import TRAIL
from engine import catalogue_integration as ci, characters as c, creatures as cr, encounter as e, equipment as eq, kernel as k, portable

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip"


def prog_rank(key, skill, authored):
    """A rank the prose states explicitly (e.g. "Stealth rank 2") may raise an authored rank, never lower it."""
    return max(authored, cr.PROGRAMS[key[9:]][1].get("ranks", {}).get(skill, 0))


class Creatures(sp.M3):
    learn = sp.Protection.learn
    guard = sp.Protection.guard

    def setUp(self):
        super().setUp()
        eq.import_equipment(self.db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        ci.import_population(self.db, ARCHIVE)

    def dm(self, op, faces=(), **kw):
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"dm-{rev}", expected_revision=rev, actions=[dict(op=op, **kw)]),
                          Faces(faces), dm=True)["outcomes"][0]

    def spawn(self, ident, key, near="pc"):
        return self.dm("spawn_creature", actor=ident, creature={"id": key, "version": 1},
                       place=c.load(self.db, near)["place"], name="Synthetic " + key[9:])

    def hit(self, who, target, faces, harm=HARM, attribute="STR", **kw):
        return self.op(dict(op="attack", actor=who, target=target, reason="Synthetic contest", weapon=None, skill="Unarmed",
                            attribute=attribute, modifier=0, advantage=False, disadvantage=False, harm=harm, public=True, **kw),
                       list(faces) + TRAIL)

    def src(self, key):
        return cr.source(self.db, {"id": key, "version": 1})

    def test_every_archetype_spawns_with_its_exact_authored_numbers(self):
        PINNED = (
            "creature.rat", "creature.fox", "creature.wolf", "creature.bear", "creature.boar", "creature.stag",
            "creature.lynx", "creature.eagle", "creature.crocodile", "creature.snake", "creature.shark", "creature.horse",
            "creature.hound", "creature.raven", "creature.otter", "creature.badger", "creature.elk", "creature.panther",
            "creature.mule", "creature.bison", "creature.giant_rat", "creature.giant_spider", "creature.giant_boar",
            "creature.giant_eagle", "creature.giant_crab", "creature.giant_centipede", "creature.giant_frog",
            "creature.giant_lizard", "creature.giant_bat", "creature.giant_elk", "creature.shade_fox",
            "creature.lantern_moth", "creature.ember_hound", "creature.rime_wolf", "creature.ironback_boar",
            "creature.thunderhawk", "creature.vinecat", "creature.prism_gecko", "creature.mist_stag", "creature.sunwing",
            "creature.glass_serpent", "creature.night_owl", "creature.cinder_tortoise", "creature.frost_hare",
            "creature.stone_ram", "creature.whisper_ray", "creature.orchid_mantis", "creature.folding_hound",
            "creature.sable_moth_swarm", "creature.mercy_serpent", "creature.skeleton", "creature.armored_skeleton",
            "creature.zombie", "creature.ghoul", "creature.wight", "creature.wraith", "creature.revenant",
            "creature.bone_colossus", "creature.drowned_dead", "creature.crypt_oracle", "creature.clay_servant",
            "creature.bronze_guard", "creature.stone_golem", "creature.iron_golem", "creature.wood_sentinel",
            "creature.clockwork_hound", "creature.crystal_sentinel", "creature.paper_familiar",
            "creature.obsidian_sentinel", "creature.weaver_automaton", "creature.shade_elemental",
            "creature.radiant_elemental", "creature.flame_elemental", "creature.frost_elemental",
            "creature.stone_elemental", "creature.storm_elemental", "creature.verdant_elemental",
            "creature.arcane_elemental", "creature.cave_troll", "creature.marsh_hydra", "creature.basilisk",
            "creature.manticore", "creature.mire_lurker", "creature.carrion_crawler", "creature.mimic",
            "creature.burrow_wyrm", "creature.thorn_maw", "creature.mirror_beast", "creature.salt_horror",
            "creature.reef_kraken", "creature.ash_dragon", "creature.white_dragon", "creature.storm_dragon",
            "creature.elder_treant", "creature.phoenix", "creature.world_turtle", "creature.mirror_sphinx",
            "creature.astral_colossus", "creature.abyssal_leviathan", "creature.night_court_stag")
        self.assertEqual(len(set(PINNED)), 100)
        self.assertEqual({"creature." + x for x in cr.PROGRAMS}, set(PINNED))
        self.make()
        for n, key in enumerate(PINNED):
            src = self.src(key)
            out = self.spawn(f"m{n}", key)
            beast = c.load(self.db, f"m{n}")
            view = c.derived(self.db, beast)
            res = src["resources"]
            self.assertEqual(out["resources"], {"hp": res["hp_max"], "sp": res["sp_max"], "mp": res["mp_max"] or None}, key)
            self.assertEqual((view["physical_defense"], view["magical_resistance"]),
                             (src["physical_defense"], src["magical_resistance"]), key)
            for skill, r in src["skill_ranks"].items():
                self.assertEqual(e.rank(beast, skill), prog_rank(key, skill, r), key)
            self.assertEqual(cr.movement(self.db, beast), src["movement_m"], key)
            prog = cr.terms(self.db, beast)
            self.assertEqual(prog["natural_dr"], src["natural_dr"], key)
            self.assertEqual(prog["living"], src["living"], key)
            for code in prog["blocked"].values():
                self.assertIn(code, cr.BLOCKED, key)
        self.assertEqual(c.skill_rank(c.load(self.db, "m0")["skills"]["Stealth"]), 2)          # "Stealth rank 2"
        self.assertEqual(c.load(self.db, f"m{PINNED.index('creature.verdant_elemental')}")["affinities"], [])
        self.assertEqual(c.load(self.db, f"m{PINNED.index('creature.ember_hound')}")["affinities"], ["Flame"])
        with self.assertRaisesRegex(ValueError, "identifier in use"):
            self.spawn("m0", "creature.rat")
        portable.export(self.db, self.root / "zoo.zip"); portable.restore(self.root / "zoo.zip", self.root / "zoo")
        self.assertEqual(c.load(k.connect(self.root / "zoo/state.sqlite"), "m99"), c.load(self.db, "m99"))

    def test_a_changed_or_unmapped_row_fails_closed(self):
        src = self.src("creature.wolf")
        bad = dict(src, special_abilities_text=src["special_abilities_text"] + "; Howls at the moon.")
        with self.assertRaisesRegex(ValueError, "clause coverage"):
            cr.program({"id": "creature.wolf", "version": 1}, bad)
        with self.assertRaisesRegex(ValueError, "not mapped"):
            cr.program({"id": "creature.unknown", "version": 1}, src)
        self.make()
        self.spawn("w", "creature.wolf")
        beast = c.load(self.db, "w")
        for tamper in ({"stats": dict(beast["stats"], STR=3)}, {"skills": {}}, {"xp": 10}, {"aptitude": "Kindled", "affinities": ["Umbra"]}):
            with self.assertRaises(ValueError):
                c.validate_actor(self.db, "w", {**beast, **tamper})
        with self.assertRaisesRegex(ValueError, "do not progress"):
            self.op(dict(op="award_xp", actor="w", amount=5, source="cheat", reason="Synthetic"))

    def test_natural_attacks_use_the_authored_profile(self):
        self.make("pc")
        self.spawn("wolf", "creature.wolf")                  # bite 1d6 piercing, STR 1 (source), Unarmed 2
        src = self.src("creature.wolf")
        out = self.hit("wolf", "pc", [15, 4])
        self.assertEqual((out["hit"], out["damage"]), (True, max(0, 4 + src["attributes"]["STR"])))
        with self.assertRaisesRegex(ValueError, "authored natural attack"):
            self.hit("wolf", "pc", [15, 4], attribute="AGI")
        with self.assertRaisesRegex(ValueError, "beyond natural reach"):
            self.hit("wolf", "pc", [15, 4], distance_m=src["attack"]["reach_or_range_m"] + 1)
        self.spawn("elem", "creature.flame_elemental")       # a magical natural attack resolves as an ability (C2)
        with self.assertRaisesRegex(ValueError, "use creature_ability"):
            self.hit("elem", "pc", [15, 4])

    def test_natural_protection_and_traits_apply_to_every_hit(self):
        self.make("pc", stats=dict.fromkeys(("AGI", "VIT", "INT", "SPI", "CHA"), 0) | {"STR": 2}, perks=[])
        hp = lambda who: c.load(self.db, who)["resources"]["hp"]
        self.spawn("sk", "creature.skeleton")                # DR 1, vulnerable to blunt: unarmed 1d4+2 bludgeoning
        before = hp("sk")
        self.hit("pc", "sk", [15, 4])                        # (4+2-1 DR) x 1.5 = 7.5, floored once
        self.assertEqual(before - hp("sk"), 7)
        self.spawn("ig", "creature.iron_golem")              # DR 6: an unarmed 1d4+2 hit never gets through
        self.hit("pc", "ig", [19, 4])
        self.assertEqual(hp("ig"), self.src("creature.iron_golem")["resources"]["hp_max"])
        # Exact arithmetic through the shared damage path: typed components against the golem.
        actor = c.load(self.db, "ig")
        rolls = e.Rolls(random.Random(0))
        harm = dict(HARM, wound="structural")
        raw = [dict(type="lightning", raw=10, armor=False, traits=[])]
        self.assertEqual(e.damage(self.db, "ig", actor, raw, "lightning", harm, rolls), 15)          # vulnerable, no DR
        raw = [dict(type="slashing", raw=16, armor=True, traits=[])]
        self.assertEqual(e.damage(self.db, "ig", actor, raw, "slashing", harm, rolls), 5)            # (16-6)/2
        self.spawn("wr", "creature.wraith")                  # resistant to ordinary physical damage only
        wraith = c.load(self.db, "wr")
        raw = [dict(type="piercing", raw=10, armor=True, traits=[])]
        self.assertEqual(e.damage(self.db, "wr", wraith, raw, "piercing", harm, rolls), 5)
        self.assertEqual(e.damage(self.db, "wr", wraith, raw, "piercing", harm, rolls, supernatural=True), 10)
        # A mixed hit: the supernatural flag is per component, so the mundane slashing part stays resisted.
        mixed = [dict(type="slashing", raw=10, armor=True, traits=[]), dict(type="fire", raw=10, armor=False, traits=[])]
        self.assertEqual(e.damage(self.db, "wr", c.load(self.db, "wr"), mixed, "slashing", harm, rolls, supernatural=[False, True]), 15)
        with self.assertRaisesRegex(ValueError, "one supernatural flag per component"):
            e.damage(self.db, "wr", c.load(self.db, "wr"), mixed, "slashing", harm, rolls, supernatural=[True])
        self.spawn("gs", "creature.glass_serpent")           # DR 2, +2 against slashing only, vulnerable blunt
        serpent = c.load(self.db, "gs")
        self.assertEqual(e.damage(self.db, "gs", serpent, [dict(type="slashing", raw=10, armor=True, traits=[])],
                                  "slashing", harm, rolls), 6)
        self.assertEqual(e.damage(self.db, "gs", serpent, [dict(type="bludgeoning", raw=10, armor=True, traits=[])],
                                  "bludgeoning", harm, rolls), 12)
        self.spawn("fe", "creature.flame_elemental")
        self.assertEqual(e.damage(self.db, "fe", c.load(self.db, "fe"), [dict(type="fire", raw=30, armor=False, traits=[])],
                                  "fire", harm, rolls), 0)
        with self.assertRaisesRegex(ValueError, "no biological bleeding"):
            e.damage(self.db, "sk", c.load(self.db, "sk"), raw, "piercing", dict(HARM, wound="hemorrhage"), rolls)
        self.assertEqual(e.damage(self.db, "sk", c.load(self.db, "sk"), [dict(type="poison", raw=8, armor=False, traits=[])],
                                  "poison", harm, rolls), 0)

    def test_battle_movement_uses_the_authored_speed(self):
        self.make("pc")
        self.spawn("eg", "creature.eagle")
        speed = self.src("creature.eagle")["movement_m"]
        self.op(dict(op="start_battle", actors=["eg", "pc"], tie_order=["eg", "pc"], public=True), [20, 1])
        with self.assertRaises(ValueError):
            self.op(dict(op="move", actor="eg", meters=speed + 1, public=True))
        self.assertEqual(self.op(dict(op="move", actor="eg", meters=speed, public=True))["moved_m"], speed)

    def test_rewards_are_a_bounded_once_only_ceiling(self):
        self.make("pc")
        self.make("ally")
        self.spawn("rat", "creature.rat")
        ceiling = self.src("creature.rat")["reward_xp_reference"]
        reward = lambda who, n, **kw: self.dm("creature_reward", actor=who, creature="rat", amount=n,
                                             basis="Synthetic resolution", **{"resolution": "defeated", **kw})
        with self.assertRaisesRegex(ValueError, "not resolved"):
            reward("pc", 1)
        out = reward("pc", 4, resolution="noncombat")          # talked down: noncombat resolution is eligible
        self.assertEqual(out["remaining_ceiling"], ceiling - 4)
        with self.assertRaisesRegex(ValueError, "already used"):
            reward("pc", 1, resolution="noncombat")
        with self.assertRaisesRegex(ValueError, "ceiling"):
            reward("ally", ceiling, resolution="noncombat")
        reward("ally", ceiling - 4, resolution="noncombat")
        self.assertEqual(c.load(self.db, "rat")["creature"]["rewarded"], ceiling)

    def test_harvest_needs_remains_a_declared_check_and_respects_the_ceiling(self):
        self.make("pc")
        self.spawn("bear", "creature.bear")
        src = self.src("creature.bear")
        cand = src["harvest_candidates"][0]
        material = {"id": cand["material_id"], "version": 1}
        whole = int(cand["quantity"])
        check = dict(attribute="INT", skill="Survival", dc=10)
        harvest = lambda faces, n, who="pc": self.dm("harvest", faces, actor=who, creature="bear", material=material,
                                                       quantity={"count": n}, check=check, basis="Synthetic butchery")
        with self.assertRaisesRegex(ValueError, "remains"):
            harvest([20], 1)
        beast = c.load(self.db, "bear")
        beast["life"] = "dead"; beast["resources"]["hp"] = 0
        self.db.execute("UPDATE actor SET document=? WHERE id='bear'", (k.encode(beast),))
        with self.assertRaisesRegex(ValueError, "ceiling"):
            harvest([20], whole + 1)
        with self.assertRaisesRegex(ValueError, "not a harvest candidate"):
            self.dm("harvest", [20], actor="pc", creature="bear", material={"id": "material.iron", "version": 1},
                    quantity={"count": 1}, check=check, basis="Synthetic")
        self.assertFalse(harvest([1], 1)["harvested"])         # a failed attempt yields nothing
        with self.assertRaisesRegex(ValueError, "already attempted"):
            harvest([20], 1)
        self.make("ally")
        self.assertTrue(harvest([20], whole, who="ally")["harvested"])
        line = next(g for g in c.load(self.db, "ally")["gear"] if g["entry"] == material)
        self.assertEqual(line["count"], whole)
        self.assertEqual(c.load(self.db, "bear")["creature"]["harvested"][cand["material_id"]], whole * 1_000_000)


class Magic(Creatures):
    """C2: innate magical attacks and the wight's fear, as paid actions against magical resistance."""
    test_every_archetype_spawns_with_its_exact_authored_numbers = None
    test_a_changed_or_unmapped_row_fails_closed = None
    test_natural_attacks_use_the_authored_profile = None
    test_natural_protection_and_traits_apply_to_every_hit = None
    test_battle_movement_uses_the_authored_speed = None
    test_rewards_are_a_bounded_once_only_ceiling = None
    test_harvest_needs_remains_a_declared_check_and_respects_the_ceiling = None

    def use(self, who, name, faces, target="pc", distance=1, harm=HARM, **kw):
        a = dict(op="creature_ability", actor=who, target=target, ability=name, distance_m=distance,
                 reason="Synthetic contest", public=True, **kw)
        if harm is not None: a["harm"] = harm
        return self.op(a, list(faces) + TRAIL)

    def test_every_innate_magical_attack_resolves_with_its_authored_terms(self):
        # (creature, ability, current rank, range, dice, damage type, MP): checked against the pinned row by the program.
        CASES = (("creature.ember_hound", "flame", 3, 10, (2, 6), "fire", 4),
                 ("creature.thunderhawk", "lightning", 3, 15, (2, 6), "lightning", 4),
                 ("creature.crypt_oracle", "force", 4, 15, (3, 6), "force", 7),
                 ("creature.crystal_sentinel", "force", 4, 10, (2, 6), "force", 4),
                 ("creature.astral_colossus", "force_blast", 5, 15, (5, 6), "force", 11),
                 ("creature.radiant_elemental", "natural", 3, 2, (2, 6), "radiant", 2),
                 ("creature.flame_elemental", "natural", 3, 2, (2, 8), "fire", 2),
                 ("creature.frost_elemental", "natural", 3, 2, (2, 8), "cold", 2),
                 ("creature.storm_elemental", "natural", 4, 5, (2, 8), "lightning", 2),
                 ("creature.arcane_elemental", "natural", 4, 10, (2, 10), "force", 4))
        self.make("pc", level=4)
        for n, (key, name, rank, reach, (count, sides), kind, mp) in enumerate(CASES):
            who = f"c{n}"
            self.spawn(who, key)
            beast = c.load(self.db, who)
            spec = cr.terms(self.db, beast)["abilities"][name]
            self.assertEqual((spec["rank"], spec["range_m"], spec["dice"], spec["type"], spec["mp"]), (rank, reach, (count, sides), kind, mp), key)
            self.assertNotIn("C-MAGIC", cr.terms(self.db, beast)["blocked"].values(), key)
            with self.assertRaisesRegex(ValueError, "beyond ability range"):
                self.use(who, name, [20], distance=reach + 1)
            stat = beast["stats"]
            mr = c.derived(self.db, c.load(self.db, "pc"))["magical_resistance"]
            face = max(1, min(19, mr - stat["INT"] - rank))                      # the lowest face that meets resistance
            hp = c.load(self.db, "pc")["resources"]["hp"]
            out = self.use(who, name, [face] + [1] * count, distance=reach)
            self.assertTrue(out["applied"], key)
            self.assertEqual(out["payment"]["mp"], mp, key)
            self.assertEqual(c.load(self.db, who)["resources"]["mp"], beast["resources"]["mp"] - mp, key)
            self.assertEqual(hp - c.load(self.db, "pc")["resources"]["hp"], out["damage"], key)
            self.assertEqual(out["damage"], max(0, count + stat["SPI"]), key)    # every die shows 1, plus SPI
            self.op(dict(op="rest", actor="pc", seconds=28800, safe=True))
        # A natural 20 doubles the dice; a miss still pays; no vitality substitution for a creature.
        self.spawn("fe", "creature.flame_elemental")
        crit = self.use("fe", "natural", [20] + [1] * 4)
        self.assertEqual(crit["damage"], 4 + c.load(self.db, "fe")["stats"]["SPI"])
        miss = self.use("fe", "natural", [1])
        self.assertEqual((miss["applied"], miss["payment"]["mp"]), (False, 2))
        beast = c.load(self.db, "fe"); beast["resources"]["mp"] = 1
        self.db.execute("UPDATE actor SET document=? WHERE id='fe'", (k.encode(beast),))
        with self.assertRaisesRegex(ValueError, "insufficient creature mana"):
            self.use("fe", "natural", [20])
        with self.assertRaisesRegex(ValueError, "use creature_ability"):
            self.hit("fe", "pc", [20, 4], attribute="INT")
        with self.assertRaisesRegex(ValueError, "only a creature"):
            self.use("pc", "natural", [20], target="fe")

    def test_radiant_ward_reacts_to_a_creature_ability(self):
        # R-M8-04: Radiant Ward covers damaging supernatural attacks, typed creature abilities included.
        ward = sp.ref("radiance.radiant_ward")
        self.learn("pc", [ward])
        self.spawn("fe", "creature.flame_elemental")
        spi = c.load(self.db, "fe")["stats"]["SPI"]
        out = self.use("fe", "natural", [3, 20, 1, 1, 1, 1], target_reaction=self.guard(ward, "pc"))
        absorbed = out["reaction"]["absorbed"]
        self.assertGreater(absorbed, 0)
        self.assertEqual(out["damage"], 4 + spi - absorbed)

    def test_conflicting_attack_blocks_stay_blocked(self):
        self.make("pc")
        for key in ("creature.ember_hound", "creature.thunderhawk"):
            self.spawn(key[9:], key)
            blocked = cr.terms(self.db, c.load(self.db, key[9:]))["blocked"]
            self.assertIn("AUTH-CONFLICT", blocked.values(), key)
            with self.assertRaisesRegex(ValueError, "use creature_ability"):
                self.hit(key[9:], "pc", [20, 4], attribute="INT")

    def test_wight_fear_and_shade_lash_conditions_are_spent_by_the_next_action(self):
        self.make("pc")
        self.spawn("wight", "creature.wight")
        with self.assertRaisesRegex(ValueError, "visible"):
            self.use("wight", "fear", [1], harm=None)
        resisted = self.use("wight", "fear", [20], harm=None, visible=True)       # SPI check meets DC 16
        self.assertEqual((resisted["applied"], resisted["payment"]["mp"]), (False, 4))
        feared = self.use("wight", "fear", [1], harm=None, visible=True)
        self.assertEqual(feared["condition"], "dread")
        self.assertEqual(e.protection(self.db, "pc", "condition:dread"), 1)
        swing = self.hit("pc", "wight", [20, 1])                                   # disadvantage: the 1 is taken
        self.assertFalse(swing["hit"])
        self.assertEqual(e.protection(self.db, "pc", "condition:dread"), 0)
        self.spawn("shade", "creature.shade_elemental")
        with self.assertRaisesRegex(ValueError, "harm terms"):
            self.use("shade", "natural", [20])
        lash = self.use("shade", "natural", [20], harm=None)                     # illusory: no damage, a hindrance
        self.assertEqual((lash["applied"], lash["condition"], "damage" in lash), (True, "hindered", False))
        action = dict(op="character_check", actor="pc", attribute="AGI", skill="Athletics", modifier=0, dc=10,
                      stakes="Synthetic stakes", public=True)
        rev = k.state(self.db)["revision"]
        check = k.transact(self.db, dict(id="chk", expected_revision=rev, actions=[action]), Faces([20, 1]), dm=True)["outcomes"][0]
        self.assertEqual(check["selected"], 1)                                    # disadvantage on the next action
        self.assertEqual(e.protection(self.db, "pc", "condition:hindered"), 0)
        portable.export(self.db, self.root / "c2.zip"); portable.restore(self.root / "c2.zip", self.root / "c2")

if __name__ == "__main__":
    unittest.main()
