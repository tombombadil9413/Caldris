"""M8E batch C1: pinned creature sheets, natural attacks, natural protection, rewards and harvest."""
import random
import unittest
from pathlib import Path
import test_m3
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
        (version,) = self.db.execute("SELECT version FROM head WHERE id=?", (key,)).fetchone()   # the reviewed head
        return self.dm("spawn_creature", actor=ident, creature={"id": key, "version": version},
                       place=c.load(self.db, near)["place"], name="Synthetic " + key[9:])

    def hit(self, who, target, faces, harm=HARM, attribute="STR", skill="Unarmed", **kw):
        return self.op(dict(op="attack", actor=who, target=target, reason="Synthetic contest", weapon=None, skill=skill,
                            attribute=attribute, modifier=0, advantage=False, disadvantage=False, harm=harm, public=True, **kw),
                       list(faces) + TRAIL)

    def src(self, key):
        return cr.source(self.db, {"id": key, "version": 1})

    def test_creature_dm_operations_are_classified_as_dm_adjudication(self):
        # The CLI adjudicate command and the host consoles route by kernel.dm_actions(); the dispatcher also refuses.
        self.make()
        self.assertLessEqual(cr.DM_ACTIONS, k.dm_actions())
        (version,) = self.db.execute("SELECT version FROM head WHERE id='creature.rat'").fetchone()
        rev = k.state(self.db)["revision"]
        spawn = dict(op="spawn_creature", actor="rat1", creature={"id": "creature.rat", "version": version},
                     place=c.load(self.db, "pc")["place"], name="Synthetic rat")
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            k.transact(self.db, dict(id="player-spawn", expected_revision=rev, actions=[spawn]))
        self.assertIsNone(self.db.execute("SELECT 1 FROM actor WHERE id='rat1'").fetchone())
        self.assertEqual(self.dm(**spawn)["spawned"], "rat1")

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
        structural = dict(HARM, wound="structural")          # R-M8-08 (c): a nonliving body takes no biological wound
        with self.assertRaisesRegex(ValueError, "no biological injury"):
            self.hit("pc", "sk", [15, 4])                    # the default acute class is refused before any dice
        self.hit("pc", "sk", [15, 4], harm=structural)       # (4+2-1 DR) x 1.5 = 7.5, floored once
        self.assertEqual(before - hp("sk"), 7)
        self.spawn("ig", "creature.iron_golem")              # DR 6: an unarmed 1d4+2 hit never gets through
        self.hit("pc", "ig", [19, 4], harm=structural)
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
        self.spawn("eg", "creature.eagle")                   # "Flight; ground movement 4 m": movement_m 18 is flight
        speed = self.src("creature.eagle")["movement_m"]
        self.assertEqual(cr.terms(self.db, c.load(self.db, "eg"))["modes"],
                         {"flight": {"speed": 18, "media": None}, "ground": {"speed": 4, "media": None}})
        self.op(dict(op="start_battle", actors=["eg", "pc"], tie_order=["eg", "pc"], public=True), [20, 1])
        move = lambda who, m, **kw: self.op(dict(op="move", actor=who, meters=m, public=True, **kw))
        with self.assertRaisesRegex(ValueError, "no authored speed"):
            move("eg", 1)                                    # a creature declares its mode
        with self.assertRaises(ValueError):
            move("eg", speed + 1, mode="flight")
        self.assertEqual(move("eg", 9, mode="flight")["moved_m"], 9)
        # Landing carries the unused half of the round to the ground speed: 4 x 9/18 = 2 m remain, never more.
        with self.assertRaises(ValueError):
            move("eg", 3, mode="ground")
        out = move("eg", 2, mode="ground")
        self.assertEqual((out["moved_m"], out["mode"]), (2, {"from": "flight", "to": "ground"}))
        self.assertEqual(c.load(self.db, "eg")["creature"]["mode"], "ground")
        self.op(dict(op="end_turn", actor="eg", public=True))
        with self.assertRaisesRegex(ValueError, "characters move on the ground"):
            move("pc", 1, mode="flight")
        self.assertEqual(move("pc", 10)["moved_m"], 10)
        self.op(dict(op="end_turn", actor="pc", public=True))
        with self.assertRaises(ValueError):
            move("eg", 5, mode="ground")                     # a grounded eagle walks 4 m, not its best speed
        self.assertEqual(move("eg", 4, mode="ground")["moved_m"], 4)
        self.op(dict(op="end_battle", actor="eg", resolution="truce", reason="Synthetic", public=True))

        self.spawn("bat", "creature.giant_bat")              # "Flight" with no ground figure: ground fails closed
        self.spawn("bdg", "creature.badger")                 # burrow 2 m "through loose soil, not solid stone"
        self.op(dict(op="start_battle", actors=["bat", "bdg"], tie_order=["bat", "bdg"], public=True), [20, 1])
        with self.assertRaisesRegex(ValueError, "no authored speed"):
            move("bat", 1, mode="ground")
        self.assertEqual(move("bat", 16, mode="flight")["moved_m"], 16)
        self.op(dict(op="end_turn", actor="bat", public=True))
        with self.assertRaisesRegex(ValueError, "authored medium"):
            move("bdg", 1, mode="burrow")
        with self.assertRaisesRegex(ValueError, "authored medium"):
            move("bdg", 1, mode="burrow", medium="solid stone")
        with self.assertRaises(ValueError):
            move("bdg", 3, mode="burrow", medium="loose soil")
        self.assertEqual(move("bdg", 2, mode="burrow", medium="loose soil")["moved_m"], 2)
        # A changed row (a speed the prose no longer states) fails closed.
        src = self.src("creature.badger")
        with self.assertRaisesRegex(ValueError, "movement modes"):
            cr.program({"id": "creature.badger", "version": 1},
                       dict(src, special_abilities_text="Burrow through loose soil 3 m per round, not solid stone."))

    def test_resistance_checks_pair_each_attribute_with_its_approved_skill(self):
        # R-M8-09(e): VIT/Endurance, AGI/Acrobatics, SPI/Spiritual Attunement, STR/Athletics, nothing else added.
        self.assertEqual(cr.RESIST_SKILL, {"VIT": "Endurance", "AGI": "Acrobatics", "SPI": "Spiritual Attunement",
                                           "STR": "Athletics"})
        self.make("pc")
        body = c.load(self.db, "pc")
        for r, skill in enumerate(cr.RESIST_SKILL.values(), 1):
            body["skills"][skill] = {"allocated": r, "earned_units": 0}            # distinct ranks expose the pairing
        self.db.execute("UPDATE actor SET document=? WHERE id='pc'", (k.encode(body),))
        stat = c.derived(self.db, body)["effective"]
        for attribute, skill in cr.RESIST_SKILL.items():
            out = cr.resist(self.db, "pc", attribute, 15, None, "Synthetic", e.Rolls(Faces([10])))
            self.assertEqual(out["total"], 10 + stat[attribute] + e.rank(body, skill), attribute)
        with self.assertRaises(KeyError):
            cr.resist(self.db, "pc", "INT", 15, None, "Synthetic", e.Rolls(Faces([10])))   # no fifth pairing
        # creature.wight's fear names SPI only, so it resolves with Spiritual Attunement.
        self.spawn("wt", "creature.wight")
        self.assertEqual(cr.terms(self.db, c.load(self.db, "wt"))["abilities"]["fear"]["skill"], "Spiritual Attunement")

    def test_repeated_mode_switches_conserve_the_exact_round_share(self):
        # R-M8-09(g): flight 18 m, ground 4 m. Fly 5 (5/18), walk 1 (1/4), then fly: 17/36 of the round is left,
        # 18 x 17/36 = 8.5, floored to 8. The superseded round-up conversion left only 4 m here.
        self.make("pc")
        self.spawn("eg", "creature.eagle")
        self.op(dict(op="start_battle", actors=["eg", "pc"], tie_order=["eg", "pc"], public=True), [20, 1])
        move = lambda m, mode: self.op(dict(op="move", actor="eg", meters=m, mode=mode, public=True))
        move(5, "flight"); move(1, "ground")
        self.assertEqual(c.load(self.db, "eg")["creature"]["round_used"], [5, 18])
        with self.assertRaises(ValueError):
            move(9, "flight")
        portable.export(self.db, self.root / "m.zip"); portable.restore(self.root / "m.zip", self.root / "m")
        self.assertEqual(c.load(k.connect(self.root / "m/state.sqlite"), "eg")["creature"]["round_used"], [5, 18])
        self.assertEqual(move(8, "flight")["moved_m"], 8)
        with self.assertRaises(ValueError):
            move(1, "ground")                                # 35/36 spent: 4/36 m of walking is no legal metre
        self.assertEqual(move(0, "ground")["moved_m"], 0)
        self.op(dict(op="end_turn", actor="eg", public=True)); self.op(dict(op="end_turn", actor="pc", public=True))
        self.assertNotIn("round_used", c.load(self.db, "eg")["creature"])     # a new round starts a full share
        self.assertEqual(move(4, "ground")["moved_m"], 4)
        self.op(dict(op="end_battle", actor="eg", resolution="truce", reason="Synthetic", public=True))
        self.assertNotIn("round_used", c.load(self.db, "eg")["creature"])
    def test_rewards_are_a_bounded_once_only_ceiling(self):
        self.make("pc")
        self.make("ally")
        self.spawn("rat", "creature.rat")
        ceiling = self.src("creature.rat")["reward_xp_reference"]
        reward = lambda who, n, **kw: self.dm("creature_reward", actor=who, creature="rat", amount=n,
                                             basis="Synthetic contribution",
                                             **{"resolution": "defeated", "challenge": "Synthetic cellar standoff", **kw})
        with self.assertRaisesRegex(ValueError, "not resolved"):
            reward("pc", 1)
        out = reward("pc", 4, resolution="noncombat")          # talked down: noncombat resolution is eligible
        self.assertEqual(out["remaining_ceiling"], ceiling - 4)
        with self.assertRaisesRegex(ValueError, "already used"):
            reward("pc", 1, resolution="noncombat")
        with self.assertRaisesRegex(ValueError, "ceiling"):
            reward("ally", ceiling, resolution="noncombat")
        # R-M8-08 (a): one resolution identity. The rat fleeing and being cornered again is not a fresh challenge.
        beast = c.load(self.db, "rat")
        beast["life"] = "dead"; beast["resources"]["hp"] = 0
        self.db.execute("UPDATE actor SET document=? WHERE id='rat'", (k.encode(beast),))
        with self.assertRaisesRegex(ValueError, "already resolved"):
            reward("ally", 1)
        with self.assertRaisesRegex(ValueError, "already resolved"):
            reward("ally", 1, resolution="noncombat", challenge="Synthetic second cornering")
        reward("ally", ceiling - 4, resolution="noncombat")
        self.assertEqual(c.load(self.db, "rat")["creature"]["rewarded"], ceiling)
        tampered = dict(beast, creature=dict(c.load(self.db, "rat")["creature"], resolution=None))
        with self.assertRaisesRegex(ValueError, "needs its resolution"):
            c.validate_actor(self.db, "rat", tampered)

    def harvest_world(self):
        self.make("pc")
        self.spawn("bear", "creature.bear")
        src = self.src("creature.bear")
        cand = src["harvest_candidates"][0]
        material = {"id": cand["material_id"], "version": 1}
        check = dict(attribute="INT", skill="Survival", dc=10)

        def harvest(faces, n, who="pc", **kw):
            terms = dict(actor=who, creature="bear", material=material, quantity={"count": n}, check=check, tools=[],
                         feasibility="Synthetic: intact hide, ordinary anatomy", risk="none known", seconds=1800,
                         safe=True, basis="Synthetic butchery")
            return self.dm("harvest", faces, **{**terms, **kw})
        return cand, material, int(cand["quantity"]), harvest

    def kill(self, who):
        beast = c.load(self.db, who)
        beast["life"] = "dead"; beast["resources"]["hp"] = 0
        self.db.execute("UPDATE actor SET document=? WHERE id=?", (k.encode(beast), who))

    def test_harvest_needs_remains_a_declared_check_and_respects_the_ceiling(self):
        cand, material, whole, harvest = self.harvest_world()
        with self.assertRaisesRegex(ValueError, "remains"):
            harvest([20], 1)
        self.kill("bear")
        with self.assertRaisesRegex(ValueError, "ceiling"):
            harvest([20], whole + 1)
        with self.assertRaisesRegex(ValueError, "not a harvest candidate"):
            harvest([20], 1, material={"id": "material.iron", "version": 1})
        with self.assertRaisesRegex(ValueError, "missing or unexpected"):  # every term is declared: no free extraction
            self.dm("harvest", [20], actor="pc", creature="bear", material=material, quantity={"count": 1},
                    check=dict(attribute="INT", skill="Survival", dc=10), basis="Synthetic", safe=True)
        start = k.state(self.db)["seconds"]
        failed = harvest([1], 1)
        self.assertFalse(failed["harvested"])                # a failed attempt yields nothing
        self.assertEqual(k.state(self.db)["seconds"] - start, 1800)  # the declared work elapsed
        self.make("ally")
        # R-M8-08 (b): one genuine attempt per material across every harvester; a retry needs a recorded basis.
        for who in ("pc", "ally"):
            with self.assertRaisesRegex(ValueError, "already attempted"):
                harvest([20], 1, who=who)
        ok = harvest([20], whole, who="ally", retry="Synthetic: the unworked flank, skinned with a fresh method")
        self.assertTrue(ok["harvested"])
        with self.assertRaisesRegex(ValueError, "already used"):
            harvest([20], 1, retry="Synthetic: the unworked flank, skinned with a fresh method")
        line = next(g for g in c.load(self.db, "ally")["gear"] if g["entry"] == material)
        self.assertEqual((line["count"], ok["lot"]), (whole, "harvest:bear:%s:2" % cand["material_id"]))
        self.assertEqual(c.load(self.db, "bear")["creature"]["harvested"][cand["material_id"]], whole * 1_000_000)
        with self.assertRaisesRegex(ValueError, "ceiling"):
            harvest([20], 1, retry="Synthetic: nothing left")

    def test_harvest_spoilage_tools_and_interrupted_work(self):
        cand, material, whole, harvest = self.harvest_world()
        self.kill("bear")
        self.make("ally")
        with self.assertRaises(ValueError):
            harvest([20], 1, tools=["no-such-lot"])
        with self.assertRaisesRegex(ValueError, "part of the requested"):
            harvest([1], 1, spoilage={"count": 2})
        # Declared spoilage on failure consumes exactly that quantity of the remains, never an invented fraction.
        out = harvest([1], 1, spoilage={"count": 1})
        self.assertEqual((out["harvested"], out["spoiled"]), (False, 1_000_000))
        with self.assertRaisesRegex(ValueError, "ceiling"):
            harvest([20], whole, who="ally", retry="Synthetic: second portion")
        # An interruption keeps the elapsed work for the same harvester and identical terms; the check waits.
        now = k.state(self.db)["seconds"]
        self.db.execute("INSERT INTO scheduled VALUES('alarm',?, 'Synthetic alarm',1,1,0)", (now + 600,))
        part = harvest([], whole - 1, who="ally", retry="Synthetic: second portion")
        self.assertEqual((part["harvested"], part["remaining_seconds"]), (None, 1200))
        self.op(dict(op="answer", id="alarm", choice="Synthetic: carry on"))
        with self.assertRaisesRegex(ValueError, "in progress"):
            harvest([20], whole - 1, retry="Synthetic: second portion")
        with self.assertRaisesRegex(ValueError, "in progress"):
            harvest([20], whole - 1, who="ally", retry="Synthetic: second portion", risk="Synthetic: changed")
        start = k.state(self.db)["seconds"]
        done = harvest([20], whole - 1, who="ally", retry="Synthetic: second portion")
        self.assertEqual((done["harvested"], k.state(self.db)["seconds"] - start), (True, 1200))
        self.assertEqual(c.load(self.db, "bear")["creature"]["harvested"][cand["material_id"]], whole * 1_000_000)

    def test_a_decision_already_due_stops_a_fresh_harvest_before_any_work(self):
        """BB-09: no time passed, so there is no work to record; the harvest then starts afresh."""
        cand, material, whole, harvest = self.harvest_world()
        self.kill("bear")
        now = k.state(self.db)["seconds"]
        self.db.execute("INSERT INTO scheduled VALUES('alarm',?, 'Synthetic alarm',1,1,0)", (now,))
        stopped = harvest([], 1)
        self.assertEqual((stopped["harvested"], stopped["remaining_seconds"], k.state(self.db)["waiting"]), (None, 1800, "alarm"))
        self.assertEqual(c.load(self.db, "bear")["creature"]["work"], {})
        portable.validate(self.db)
        self.op(dict(op="answer", id="alarm", choice="Synthetic: carry on"))
        self.assertTrue(harvest([20], 1)["harvested"])
        self.assertEqual(k.state(self.db)["seconds"], now + 1800)

    def test_nonliving_bodies_take_no_biological_recovery(self):
        self.make("pc")
        self.spawn("sk", "creature.skeleton")
        self.spawn("wolf", "creature.wolf")
        rolls = e.Rolls(random.Random(0))
        for who in ("sk", "wolf"):
            body = c.load(self.db, who)
            e.damage(self.db, who, body, [dict(type="bludgeoning", raw=6, armor=False, traits=[])],
                     "bludgeoning", dict(HARM, wound="structural"), rolls)
            e.save(self.db, who, body)
        hurt = {w: c.load(self.db, w)["resources"]["hp"] for w in ("sk", "wolf")}
        with self.assertRaisesRegex(ValueError, "ordinary healing does not repair a nonliving creature"):
            test_m3.M3.cast(self, test_m3.MEND, target="sk", faces=[20, 6, 6, 6])
        for who in ("sk", "wolf"):
            self.op(dict(op="rest", actor=who, seconds=28800, safe=True, injury_recovery_limit=99))
        after = {w: c.load(self.db, w)["resources"]["hp"] for w in ("sk", "wolf")}
        self.assertEqual(after["sk"], hurt["sk"])            # no natural healing without a living body
        self.assertGreater(after["wolf"], hurt["wolf"])
        beast = c.load(self.db, "sk")
        beast["life"] = "dying"
        self.db.execute("UPDATE actor SET document=? WHERE id='sk'", (k.encode(beast),))
        with self.assertRaisesRegex(ValueError, "medical stabilization does not repair"):
            self.op(dict(op="stabilize", actor="pc", target="sk", dc=10, binary="threshold", public=True), [20])


class Magic(Creatures):
    """C2: innate magical attacks and the wight's fear, as paid actions against magical resistance."""
    test_every_archetype_spawns_with_its_exact_authored_numbers = None
    test_a_changed_or_unmapped_row_fails_closed = None
    test_natural_attacks_use_the_authored_profile = None
    test_natural_protection_and_traits_apply_to_every_hit = None
    test_battle_movement_uses_the_authored_speed = None
    test_rewards_are_a_bounded_once_only_ceiling = None
    test_harvest_needs_remains_a_declared_check_and_respects_the_ceiling = None
    test_harvest_spoilage_tools_and_interrupted_work = None
    test_nonliving_bodies_take_no_biological_recovery = None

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

    def test_reviewed_amendments_keep_revision_one_and_change_only_their_fields(self):
        # Approved authoring A1, A3, A5 (A2 needs none). Revision 1 stays intact and pinned; revision 2 is the head.
        self.make("pc")
        for key in ("creature.ember_hound", "creature.thunderhawk", "creature.night_owl", "creature.world_turtle"):
            v1, v2 = (cr.source(self.db, {"id": key, "version": n}) for n in (1, 2))
            changed = {f for f in v1 if v1[f] != v2[f]}
            self.assertEqual(changed, {"revision", "attack" if "A5" == cr.AMENDMENTS[key]["authority"] else "special_abilities_text"}, key)
            with self.assertRaisesRegex(ValueError, "superseded creature revision"):
                self.dm("spawn_creature", actor="old_" + key[9:], creature={"id": key, "version": 1},
                        place=c.load(self.db, "pc")["place"], name="Synthetic")
            self.assertIn("AUTH-CONFLICT" if key in ("creature.ember_hound", "creature.thunderhawk") else "",
                          list(cr.program({"id": key, "version": 1}, v1)["blocked"].values()) + [""])
        # A5: the bite and talon are physical (1d8 piercing, 2 m, STR + Unarmed 3, 0 MP); the magic is unchanged.
        for key, ability, rng, kind in (("creature.ember_hound", "flame", 10, "fire"), ("creature.thunderhawk", "lightning", 15, "lightning")):
            self.spawn(key[9:], key)
            prog = cr.terms(self.db, c.load(self.db, key[9:]))
            self.assertNotIn("AUTH-CONFLICT", prog["blocked"].values())
            self.assertEqual({f: prog["attack"][f] for f in ("dice_count", "dice_sides", "type", "reach_or_range_m",
                              "resolution", "attribute", "skill", "skill_rank", "mp_cost")},
                             dict(dice_count=1, dice_sides=8, type="piercing", reach_or_range_m=2, resolution="physical_attack",
                                  attribute="STR", skill="Unarmed", skill_rank=3, mp_cost=0))
            spec = prog["abilities"][ability]
            self.assertEqual((spec["range_m"], spec["dice"], spec["type"], spec["mp"], spec["rank"]), (rng, (2, 6), kind, 4, 3))
            mp = c.load(self.db, key[9:])["resources"]["mp"]
            bite = self.hit(key[9:], "pc", [20, 1, 1])
            self.assertTrue(bite["hit"])
            self.assertEqual(c.load(self.db, key[9:])["resources"]["mp"], mp)       # zero MP: a physical attack
        # A1: flight 18 m only, no ground speed. A3: the world turtle swims 12 m and walks 4 m. A2: flight 8 m only.
        for key, modes in (("creature.night_owl", {"flight": 18}), ("creature.world_turtle", {"swim": 12, "ground": 4}),
                           ("creature.paper_familiar", {"flight": 8})):
            self.spawn(key[9:], key)
            self.assertEqual({m: v["speed"] for m, v in cr.terms(self.db, c.load(self.db, key[9:]))["modes"].items()}, modes, key)
        for key in ("creature.giant_bat", "creature.thunderhawk", "creature.sunwing"):   # A3: authored only if needed
            self.assertNotIn("ground", cr.program({"id": key, "version": 1}, self.src(key))["modes"])
        self.spawn("sh", "creature.shade_elemental")                                # A4: authored by S4-00 as a program, not a source amendment
        self.assertEqual(cr.AMENDMENTS.get("creature.shade_elemental"), None)
        self.assertEqual((cr.terms(self.db, c.load(self.db, "sh"))["blocked"], cr.terms(self.db, c.load(self.db, "sh"))["incorporeal"]), ({}, True))
        # A changed amendment text fails its pin; the v2 sheet restores intact.
        with self.assertRaisesRegex(ValueError, "unreviewed population source"):
            ci.population_record(dict(cr.source(self.db, {"id": "creature.night_owl", "version": 2}), movement_m=20))
        portable.export(self.db, self.root / "a.zip"); portable.restore(self.root / "a.zip", self.root / "a")
        self.assertEqual(c.load(k.connect(self.root / "a/state.sqlite"), "world_turtle"), c.load(self.db, "world_turtle"))

    def test_wight_fear_and_shade_lash_conditions_are_spent_by_the_next_action(self):
        self.make("pc")
        self.spawn("wight", "creature.wight")
        # R-M8-09(b): an encounter-bound rider needs a declared encounter, refused before RNG or payment.
        mp = c.load(self.db, "wight")["resources"]["mp"]
        with self.assertRaisesRegex(ValueError, "declare the encounter"):
            self.use("wight", "fear", [1], harm=None, visible=True)
        self.assertEqual(c.load(self.db, "wight")["resources"]["mp"], mp)
        self.op(dict(op="encounter", actor="pc", active=True))
        with self.assertRaisesRegex(ValueError, "visible"):
            self.use("wight", "fear", [1], harm=None)
        resisted = self.use("wight", "fear", [20], harm=None, visible=True)       # SPI check meets DC 16
        self.assertEqual((resisted["applied"], resisted["payment"]["mp"]), (False, 4))
        feared = self.use("wight", "fear", [1], harm=None, visible=True)
        self.assertEqual(feared["condition"], "dread")
        self.assertEqual(e.protection(self.db, "pc", "condition:dread"), 1)
        swing = self.hit("pc", "wight", [20, 1], harm=dict(HARM, wound="structural"))   # disadvantage: the 1 is taken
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



class Riders(Creatures):
    """C3: on-hit riders of natural attacks: delayed venom, slow, chill and numbing, each resisted where authored."""
    for _name in [n for n in dir(Creatures) if n.startswith("test_")]:
        locals()[_name] = None
    put = sp.CheckModifiers.put
    check = sp.CheckModifiers.check
    master = sp.Protection.master

    def battle(self, *order):
        """Initiative faces chosen so the totals (face + AGI) fall in the listed order."""
        agi = [c.derived(self.db, c.load(self.db, who))["effective"]["AGI"] for who in order]
        self.op(dict(op="start_battle", actors=list(order), tie_order=list(order), public=True),
                [17 - i - a for i, a in enumerate(agi)])

    def end(self, who, faces=()):
        return self.op(dict(op="end_turn", actor=who, public=True), list(faces))

    def move(self, who, m):
        return self.op(dict(op="move", actor=who, meters=m, public=True))

    def test_venom_waits_for_the_targets_turn_and_is_resisted_where_authored(self):
        self.make("pc")
        self.spawn("sn", "creature.snake")                   # bite 1d4-3 piercing; VIT DC12 or 1d4 poison next turn
        hp = lambda: c.load(self.db, "pc")["resources"]["hp"]
        full = hp()
        venom = dict(HARM, lethal=False)
        self.battle("sn", "pc")
        with self.assertRaisesRegex(ValueError, "harm terms exactly for a venom rider"):
            self.hit("sn", "pc", [19, 4, 1])
        out = self.hit("sn", "pc", [19, 4, 1], rider_harm=venom)
        self.assertEqual((out["damage"], out["rider"]), (1, {"resisted": False, "venom": "at the start of the target's next turn"}))
        self.assertEqual(hp(), full - 1)
        turn = self.end("sn", [3])                           # the venom die is rolled when the target's turn starts
        self.assertEqual((turn["active"], turn["venom"], hp()), ("pc", [3], full - 4))
        self.assertNotIn("delayed", c.load(self.db, "pc"))
        self.end("pc")
        resisted = self.hit("sn", "pc", [19, 4, 20], rider_harm=venom)
        self.assertEqual(resisted["rider"], {"resisted": True})
        self.end("sn")
        self.end("pc")
        # R-M8-09(f): creature.snake venom whose target's turn never comes converts to world time, six seconds
        # from application, not restarted and not cancelled by the truce.
        self.hit("sn", "pc", [19, 4, 1], rider_harm=venom)
        applied = k.state(self.db)["seconds"]
        ended = self.op(dict(op="end_battle", actor="sn", resolution="truce", reason="Synthetic", public=True))
        self.assertNotIn("venom", ended)
        self.assertEqual(c.load(self.db, "pc")["delayed"][0]["due"], applied + 6)
        before = hp()
        portable.export(self.db, self.root / "v.zip"); portable.restore(self.root / "v.zip", self.root / "v")
        self.assertEqual(c.load(k.connect(self.root / "v/state.sqlite"), "pc")["delayed"], c.load(self.db, "pc")["delayed"])
        stop = self.op(dict(op="advance", seconds=60))
        self.assertEqual((stop["seconds"], stop["decision_required"], hp()), (applied + 6, True, before))
        event = k.state(self.db)["waiting"]
        with self.assertRaisesRegex(ValueError, "not declined"):
            self.op(dict(op="answer", id=event, choice="decline"))
        portable.export(self.db, self.root / "w.zip"); portable.restore(self.root / "w.zip", self.root / "w")
        settled = self.op(dict(op="answer", id=event, choice="settle"), [2])
        self.assertEqual((settled["venom"], hp()), ({"pc": [2]}, before - 2))
        self.assertNotIn("delayed", c.load(self.db, "pc"))
        # Already due when the battle ends (a bystander's turn never comes): it settles before any further action.
        self.make("p2")
        self.battle("pc", "sn")
        self.end("pc")
        self.hit("sn", "p2", [19, 4, 1], rider_harm=venom)
        self.end("sn")                                       # a round: six seconds have passed
        p2 = c.load(self.db, "p2")["resources"]["hp"]
        ended = self.op(dict(op="end_battle", actor="pc", resolution="truce", reason="Synthetic", public=True), [3])
        self.assertEqual((ended["venom"], c.load(self.db, "p2")["resources"]["hp"]), ({"p2": [3]}, p2 - 3))
        # Outside combat: six seconds after application, never at once.
        before = hp()
        outside = self.hit("sn", "pc", [19, 4, 1], rider_harm=venom)
        due = k.state(self.db)["seconds"] + 6
        self.assertEqual((outside["rider"]["venom"], hp()), ({"due": due}, before - 1))
        self.assertEqual(self.op(dict(op="advance", seconds=6))["decision_required"], True)
        self.assertEqual(self.op(dict(op="answer", id=k.state(self.db)["waiting"], choice="settle"), [4])["venom"], {"pc": [4]})
        self.assertEqual(hp(), before - 5)
        # An event without its carrier, or a carrier whose event is missing, fails closed.
        self.hit("sn", "pc", [19, 4, 1], rider_harm=venom)
        portable.export(self.db, self.root / "x.zip"); portable.restore(self.root / "x.zip", self.root / "x")
        copy = k.connect(self.root / "x/state.sqlite")
        (pending,) = copy.execute("SELECT id FROM scheduled WHERE id GLOB 'venom/*' AND resolved=0").fetchone()
        copy.execute("UPDATE scheduled SET resolved=1 WHERE id=?", (pending,))
        with self.assertRaisesRegex(ValueError, "invalid delayed venom"):
            e.save(copy, "pc", c.load(copy, "pc"))
        body = c.load(copy, "pc"); body.pop("delayed"); e.save(copy, "pc", body)
        copy.execute("UPDATE scheduled SET resolved=0 WHERE id=?", (pending,))
        with self.assertRaisesRegex(ValueError, "orphan venom event"):
            e.audit_world(copy)
        copy.close()
        self.op(dict(op="advance", seconds=6)); self.op(dict(op="answer", id=k.state(self.db)["waiting"], choice="settle"), [1])
        missed = self.hit("sn", "pc", [2], rider_harm=venom)
        self.assertNotIn("rider", missed)
        with self.assertRaisesRegex(ValueError, "rider terms belong to a natural attack"):
            self.hit("pc", "sn", [19, 4], rider_harm=venom)
        self.spawn("wolf", "creature.wolf")
        with self.assertRaisesRegex(ValueError, "harm terms exactly"):
            self.hit("wolf", "pc", [19, 4], rider_harm=venom)  # a creature without venom declares none
        with self.assertRaisesRegex(ValueError, "rider"):
            src = self.src("creature.snake")
            cr.program({"id": "creature.snake", "version": 1},
                       dict(src, special_abilities_text=src["special_abilities_text"].replace("DC12", "DC13")))

    def test_slow_and_chill_reduce_movement_without_stacking(self):
        self.make("pc")
        self.spawn("rw", "creature.rime_wolf")               # after a damaging bite: -2 m until the wolf's next turn
        self.battle("rw", "pc")
        out = self.hit("rw", "pc", [19, 4])
        self.assertEqual(out["rider"], {"slowed_m": 2})       # no resistance is authored for this rider
        self.end("rw")
        with self.assertRaises(ValueError):
            self.move("pc", 9)
        self.assertEqual(self.move("pc", 8)["moved_m"], 8)
        self.end("pc")                                       # the wolf's turn starts: its slow ends
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE target='pc'").fetchone())
        self.op(dict(op="end_battle", actor="rw", resolution="truce", reason="Synthetic", public=True))
        self.spawn("g1", "creature.ghoul")                   # VIT DC15 or -2 m through the target's next turn
        self.spawn("g2", "creature.ghoul")
        self.battle("g1", "g2", "pc")
        self.assertEqual(self.hit("g1", "pc", [19, 4, 1])["rider"], {"resisted": False, "slowed_m": 2})
        self.end("g1")
        self.assertEqual(self.hit("g2", "pc", [19, 4, 1])["rider"], {"resisted": False, "slowed_m": 2})
        self.end("g2")
        with self.assertRaises(ValueError):
            self.move("pc", 9)                               # nonstacking: two ghouls still take 2 m
        self.assertEqual(self.move("pc", 8)["moved_m"], 8)
        self.end("pc")                                       # through the target's turn, then gone
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE channel='slow:through'").fetchone())

    def test_numbing_and_claimed_resistance_effects(self):
        self.make("pc")
        self.spawn("cc", "creature.carrion_crawler")         # VIT DC15 or disadvantage on the next physical check
        with self.assertRaisesRegex(ValueError, "declare the encounter"):
            self.hit("cc", "pc", [19, 4, 1])                 # R-M8-09(b), before the attack roll
        self.op(dict(op="encounter", actor="pc", active=True))
        out = self.hit("cc", "pc", [19, 4, 1])
        self.assertEqual(out["rider"], {"resisted": False, "condition": "numbed"})
        self.assertEqual(self.check("pc", "Lore", [], [10], attribute="INT")["total"],
                         10 + c.derived(self.db, c.load(self.db, "pc"))["effective"]["INT"] + e.rank(c.load(self.db, "pc"), "Lore"))
        self.assertTrue(self.db.execute("SELECT 1 FROM effect WHERE channel='condition:numbed'").fetchone())
        numbed = self.check("pc", "Athletics", [], [15, 3], attribute="STR")
        self.assertEqual(numbed["faces"], [15, 3])
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE channel='condition:numbed'").fetchone())
        # A resistance effect the target holds applies to a creature rider through the check bridge.
        bless = sp.ref("radiance.bless")
        self.learn("pr", [bless])
        fx = self.put("pr", bless, target="pc", distance=10)
        pc = c.load(self.db, "pc")
        face = 15 - c.derived(self.db, pc)["effective"]["VIT"] - e.rank(pc, "Endurance") - 1
        claimed = self.hit("cc", "pc", [19, 4, face], rider_resistance={"effects": [fx]})
        self.assertEqual(claimed["rider"], {"resisted": True})
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE id=?", (fx,)).fetchone())   # expended
        with self.assertRaisesRegex(ValueError, "no resisted rider"):
            self.spawn("rw", "creature.rime_wolf")
            self.hit("rw", "pc", [19, 4], rider_resistance={})


class Grapples(Riders):
    """C3: creature grapples through the ordinary maneuver, at the authored rank, reach, medium and pull."""
    test_venom_waits_for_the_targets_turn_and_is_resisted_where_authored = None
    test_slow_and_chill_reduce_movement_without_stacking = None
    test_numbing_and_claimed_resistance_effects = None
    TERMS = dict(attribute="STR", skill="Athletics", modifier=0)

    def grab(self, who, target, faces, **kw):
        return self.op(dict(op="maneuver", actor=who, name="grapple", target=target, outcome="restrained", public=True,
                            opposition=dict(attacker=self.TERMS, defender=self.TERMS, binary="threshold"), **kw), faces)

    def test_grapples_use_the_authored_rank_reach_medium_and_pull(self):
        self.make("pc")
        pc = c.load(self.db, "pc")
        mine = c.derived(self.db, pc)["effective"]["STR"] + e.rank(pc, "Athletics")
        self.spawn("br", "creature.bear")                    # "May grapple using Athletics rank 3" (sheet rank 2)
        bear = 4 + 3
        self.battle("br", "pc")
        # Faces where only the authored rank wins: at the sheet rank 2 the bear would tie and lose.
        face = mine - bear + 1 + 10
        self.assertTrue(self.grab("br", "pc", [10, face])["applied"])
        self.end("br")
        escape = dict(op="release_condition", actor="pc", target="pc", source="br", condition="restrained",
                      reason="Synthetic struggle", route="escape", public=True)
        # The hold also uses rank 3: a total that would beat the sheet rank still fails.
        self.assertFalse(self.op(escape, [bear - mine + 10, 10])["released"])
        self.op(dict(op="end_battle", actor="pc", resolution="truce", reason="Synthetic", public=True))
        self.spawn("fr", "creature.giant_frog")              # tongue reach 5 m; pulled up to 3 m on success
        self.spawn("cr", "creature.crocodile")               # "Athletics rank 3 to grapple in water"
        self.spawn("wf", "creature.wolf")                    # no authored grapple: the ordinary maneuver
        self.make("ally")
        self.battle("fr", "cr", "wf", "ally")
        with self.assertRaisesRegex(ValueError, "reach"):
            self.grab("fr", "ally", [20, 1], distance_m=6)
        with self.assertRaises(ValueError):
            self.grab("fr", "ally", [20, 1], distance_m=5, pull_m=4)
        out = self.grab("fr", "ally", [20, 1], distance_m=5, pull_m=3)
        self.assertEqual((out["applied"], out["pulled_m"], out["rolls"][0]["modifier"]), (True, 3, 2 + 2))  # sheet rank: none authored
        self.end("fr")
        with self.assertRaisesRegex(ValueError, "medium"):
            self.grab("cr", "ally", [20, 1])
        with self.assertRaisesRegex(ValueError, "medium"):
            self.grab("cr", "ally", [20, 1], medium="mud")
        self.assertTrue(self.grab("cr", "ally", [20, 1], medium="water")["applied"])
        self.end("cr")
        with self.assertRaisesRegex(ValueError, "no authored grapple terms"):
            self.grab("wf", "ally", [20, 1], distance_m=1)
        with self.assertRaisesRegex(ValueError, "STR \\+ Athletics"):
            cr.grapple_terms(self.db, c.load(self.db, "fr"),
                             dict(opposition=dict(attacker=dict(self.TERMS, skill="Unarmed"))))
        self.assertTrue(self.grab("wf", "ally", [20, 1])["applied"])


class Holds(Riders):
    """C3: restraining abilities: resisted per target, authored escape DC, concentration or expiry, scene features."""
    test_venom_waits_for_the_targets_turn_and_is_resisted_where_authored = None
    test_slow_and_chill_reduce_movement_without_stacking = None
    test_numbing_and_claimed_resistance_effects = None

    def hold(self, who, name, targets, faces, **kw):
        return self.op(dict(op="creature_ability", actor=who, ability=name, targets=targets, reason="Synthetic contest",
                            public=True, **kw), faces)

    def escape(self, who, source, faces, attribute="STR", skill="Athletics"):
        return self.op(dict(op="release_condition", actor=who, target=who, source=source, condition="restrained",
                            reason="Synthetic struggle", route="escape", public=True,
                            ability=dict(attribute=attribute, skill=skill)), faces)

    def held(self, who):
        return [r[0] for r in self.db.execute("SELECT source FROM condition_instance WHERE target=? AND kind='restrained'", (who,))]

    def test_web_and_vines_restrain_with_their_authored_escape(self):
        self.make("pc")
        pc = c.load(self.db, "pc")
        brawn = c.derived(self.db, pc)["effective"]["STR"] + e.rank(pc, "Athletics")
        self.spawn("sp", "creature.giant_spider")            # web 5 m, AGI DC14, escape STR+Athletics DC14, no MP
        with self.assertRaisesRegex(ValueError, "range"):
            self.hold("sp", "web", [dict(target="pc", distance_m=6)], [1])
        out = self.hold("sp", "web", [dict(target="pc", distance_m=5)], [1])
        self.assertEqual(out["targets"], {"pc": {"restrained": True, "hold_hp": 4}})
        self.assertEqual(self.held("pc"), ["sp"])
        with self.assertRaisesRegex(ValueError, "movement restricted"):
            self.battle("pc", "sp"); self.move("pc", 1)
        with self.assertRaisesRegex(ValueError, "does not allow that escape"):
            self.escape("pc", "sp", [20], attribute="AGI", skill="Acrobatics")
        self.assertFalse(self.escape("pc", "sp", [14 - brawn - 1])["released"])   # one short of DC14
        self.end("pc"); self.end("sp")
        self.assertTrue(self.escape("pc", "sp", [14 - brawn])["released"])
        self.assertEqual(self.held("pc"), [])
        self.op(dict(op="end_battle", actor="pc", resolution="truce", reason="Synthetic", public=True))
        self.spawn("vc", "creature.vinecat")                 # existing vines, VIT DC15, escape DC15, 4 MP, conc. 1 min
        vines = [dict(target="pc", distance_m=5)]
        with self.assertRaisesRegex(ValueError, "scene feature"):
            self.hold("vc", "vines", vines, [1])
        mp = c.load(self.db, "vc")["resources"]["mp"]
        out = self.hold("vc", "vines", vines, [1], scene="existing vines")
        self.assertEqual((out["targets"]["pc"]["restrained"], out["payment"]["mp"]), (True, 4))
        self.assertEqual(c.load(self.db, "vc")["resources"]["mp"], mp - 4)
        with self.assertRaisesRegex(ValueError, "already concentrating"):
            self.hold("vc", "vines", vines, [1], scene="existing vines")
        cat = c.load(self.db, "vc")                          # damage tests a creature's concentration (no spell focus)
        e.damage(self.db, "vc", cat, [dict(type="slashing", raw=4, armor=True, traits=[])], "slashing", HARM, e.Rolls(Faces([20])))
        self.assertEqual(len(e.maintained(self.db, "vc")), 1)
        self.op(dict(op="advance", seconds=61))              # concentration up to 1 min
        self.assertEqual(self.held("pc"), [])
        resisted = self.hold("vc", "vines", vines, [20], scene="existing vines")
        self.assertEqual(resisted["targets"], {"pc": {"restrained": False}})

    def test_glare_expires_with_the_targets_turn_and_roots_take_three(self):
        self.make("pc")
        self.make("a1"); self.make("a2"); self.make("a3")
        self.spawn("bs", "creature.basilisk")                # visible target 10 m, VIT DC17 or restrained to turn end
        self.battle("bs", "pc")
        with self.assertRaisesRegex(ValueError, "visible"):
            self.hold("bs", "glare", [dict(target="pc", distance_m=10)], [1])
        self.hold("bs", "glare", [dict(target="pc", distance_m=10, visible=True)], [1])
        self.assertEqual(self.held("pc"), ["bs"])
        self.end("bs")
        with self.assertRaisesRegex(ValueError, "does not allow an escape"):
            self.escape("pc", "bs", [20])
        with self.assertRaisesRegex(ValueError, "movement restricted"):
            self.move("pc", 1)
        self.end("pc")                                       # the glare ends with the target's turn
        self.assertEqual(self.held("pc"), [])
        self.op(dict(op="end_battle", actor="bs", resolution="truce", reason="Synthetic", public=True))
        self.spawn("tr", "creature.elder_treant")            # up to three targets in roots within 10 m, VIT DC22
        four = [dict(target=t, distance_m=10) for t in ("pc", "a1", "a2", "a3")]
        with self.assertRaisesRegex(ValueError, "too many"):
            self.hold("tr", "roots", four, [1] * 4, scene="existing roots")
        out = self.hold("tr", "roots", four[:3], [1, 20, 1], scene="existing roots")   # DC22: even a 20 fails here
        self.assertEqual({t: v["restrained"] for t, v in out["targets"].items()}, {"pc": True, "a1": True, "a2": True})
        self.assertEqual(len(e.maintained(self.db, "tr")), 3)
        e.stop_concentration(self.db, "tr")                  # concentration ends: every root hold ends
        self.assertEqual(self.held("pc") + self.held("a1") + self.held("a2"), [])
        src = self.src("creature.vinecat")
        with self.assertRaisesRegex(ValueError, "vines"):
            cr.program({"id": "creature.vinecat", "version": 1},
                       dict(src, special_abilities_text=src["special_abilities_text"].replace("DC15, escape", "DC14, escape")))



class Lifetimes(Riders):
    """R-M8-09(b) and (d): rider lifetimes bound to the encounter and to exact turn boundaries, never a timer."""
    test_venom_waits_for_the_targets_turn_and_is_resisted_where_authored = None
    test_slow_and_chill_reduce_movement_without_stacking = None
    test_numbing_and_claimed_resistance_effects = None

    def fear(self, faces=(1,)):
        return self.op(dict(op="creature_ability", actor="wt", target="pc", ability="fear", distance_m=5, visible=True,
                            reason="Synthetic contest", public=True), list(faces) + TRAIL)

    def dread(self, db=None):
        return (db or self.db).execute("SELECT expiry FROM effect WHERE channel='condition:dread'").fetchall()

    def stop(self, who, **kw):
        return self.op(dict(op="end_battle", actor=who, resolution="truce", reason="Synthetic", public=True, **kw))

    def test_encounter_bound_riders_end_only_with_the_encounter(self):
        # creature.wight: dread on the next attack roll, spent by that act or ended with the encounter.
        self.make("pc")
        self.spawn("wt", "creature.wight")
        self.op(dict(op="encounter", actor="pc", active=True))
        self.assertEqual(self.fear()["condition"], "dread")
        self.assertEqual([tuple(r) for r in self.dread()], [(None,)])       # no timer of any length
        self.assertFalse(self.db.execute("SELECT 1 FROM scheduled WHERE resolved=0").fetchone())
        portable.export(self.db, self.root / "b.zip"); portable.restore(self.root / "b.zip", self.root / "b")
        self.assertEqual(len(self.dread(k.connect(self.root / "b/state.sqlite"))), 1)
        with self.assertRaisesRegex(ValueError, "encounter"):
            self.op(dict(op="advance", seconds=60))                          # the scene holds world time
        # A battle inside the same encounter, ended with the encounter declared continuing: the rider survives,
        # so ending and restarting combat cannot erase it.
        self.battle("wt", "pc")
        self.assertEqual(self.stop("wt", encounter_continues=True), {"ended": True, "encounter_continues": True})
        self.assertEqual(len(self.dread()), 1)
        self.assertTrue(cr.scene_active(self.db))
        self.battle("pc", "wt")
        swing = self.hit("pc", "wt", [20, 1], harm=dict(HARM, wound="structural"))   # disadvantage takes the 1
        self.assertFalse(swing["hit"])
        self.assertEqual(self.dread(), [])
        # Unspent at the encounter's end: a plain battle end terminates the encounter and the rider.
        self.end("pc")
        self.fear()
        self.assertEqual(len(self.dread()), 1)
        self.assertEqual(self.stop("wt"), {"ended": True})
        self.assertEqual(self.dread(), [])
        self.assertFalse(cr.scene_active(self.db))
        # Outside battle, the scene's end (the encounter op) ends it.
        self.op(dict(op="encounter", actor="pc", active=True))
        self.fear()
        self.op(dict(op="encounter", actor="pc", active=False))
        self.assertEqual(self.dread(), [])
        # A stored rider with no active encounter fails the audit.
        self.op(dict(op="encounter", actor="pc", active=True)); self.fear()
        self.db.execute("UPDATE encounter_guard SET active=0")
        with self.assertRaisesRegex(ValueError, "orphan encounter rider"):
            e.audit_world(self.db)
        self.db.rollback()

    def test_a_continuing_encounter_refreshes_nothing(self):
        # creature.ironback_boar: once per encounter. Ending combat with the encounter declared continuing and
        # restarting it neither refreshes the use nor erases an unspent rider; terminating the encounter does.
        self.make("pc")
        self.spawn("ib", "creature.ironback_boar")
        self.spawn("wt", "creature.wight")
        self.battle("ib", "wt", "pc")
        self.op(dict(op="creature_ability", actor="ib", ability="stone_hide", reason="Synthetic", public=True))
        self.end("ib")
        self.fear()
        self.stop("wt", encounter_continues=True)
        self.battle("ib", "wt", "pc")
        with self.assertRaisesRegex(ValueError, "already used this encounter"):
            self.op(dict(op="creature_ability", actor="ib", ability="stone_hide", reason="Synthetic", public=True))
        self.assertEqual(len(self.dread()), 1)
        self.stop("ib")
        self.assertEqual((c.load(self.db, "ib")["creature"]["spent"], self.dread()), ([], []))
        self.op(dict(op="encounter", actor="pc", active=True))
        self.battle("ib", "pc")                                              # a new encounter: available again
        self.assertEqual(self.op(dict(op="creature_ability", actor="ib", ability="stone_hide", reason="Synthetic",
                                      public=True))["dr_bonus"], 2)

    def test_turn_bound_riders_end_at_the_declared_boundary(self):
        # creature.rime_wolf: -2 m until the wolf's next turn starts.
        self.make("pc")
        self.spawn("rw", "creature.rime_wolf")
        self.battle("pc", "rw")
        self.end("pc")
        self.hit("rw", "pc", [19, 4])
        (expiry,) = self.db.execute("SELECT expiry FROM effect WHERE channel='slow'").fetchone()
        applied = k.state(self.db)["seconds"]
        self.assertEqual(tuple(self.db.execute("SELECT due,resolved FROM scheduled WHERE id=?", (expiry,)).fetchone()),
                         (applied, 1))                                         # an inert anchor, never fired by time
        self.end("rw")                                                         # the round passes: still slowed
        self.assertEqual(k.state(self.db)["seconds"], applied + 6)
        with self.assertRaises(ValueError):
            self.move("pc", 9)
        self.assertEqual(self.move("pc", 8)["moved_m"], 8)
        portable.export(self.db, self.root / "d.zip"); portable.restore(self.root / "d.zip", self.root / "d")
        self.end("pc")                                                         # exactly at the wolf's turn start
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE channel='slow'").fetchone())
        # Battle end before the boundary, after a full turn-equivalent: already due, it ends now.
        self.hit("rw", "pc", [19, 4]); self.end("rw")
        self.assertEqual(self.stop("pc"), {"ended": True})
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE channel='slow'").fetchone())
        # Battle end in the application round: a world boundary one turn-equivalent after application.
        self.battle("rw", "pc")
        self.hit("rw", "pc", [19, 4])
        applied = k.state(self.db)["seconds"]
        self.stop("rw")
        (expiry,) = self.db.execute("SELECT expiry FROM effect WHERE channel='slow'").fetchone()
        self.assertEqual(tuple(self.db.execute("SELECT due,resolved FROM scheduled WHERE id=?", (expiry,)).fetchone()),
                         (applied + 6, 0))
        e.audit_world(self.db)
        self.op(dict(op="advance", seconds=5))
        self.assertTrue(self.db.execute("SELECT 1 FROM effect WHERE channel='slow'").fetchone())
        self.op(dict(op="advance", seconds=1))
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE channel='slow'").fetchone())
        # Outside any turn order: one six-second turn-equivalent from application.
        self.make("p2")
        self.assertEqual(self.hit("rw", "p2", [19, 4])["rider"], {"slowed_m": 2})
        (due,) = self.db.execute("SELECT s.due FROM effect e JOIN scheduled s ON s.id=e.expiry WHERE e.channel='slow'").fetchone()
        self.assertEqual(due, k.state(self.db)["seconds"] + 6)

    def test_glare_and_chill_end_with_the_targets_next_turn(self):
        # creature.basilisk glare and creature.ghoul chill: through the target's next turn end, whatever the order.
        self.make("pc")
        self.spawn("bs", "creature.basilisk")
        self.spawn("gh", "creature.ghoul")
        self.battle("pc", "bs", "gh")
        self.end("pc")
        self.op(dict(op="creature_ability", actor="bs", ability="glare", reason="Synthetic contest", public=True,
                     targets=[dict(target="pc", distance_m=10, visible=True)]), [1])
        self.end("bs")
        self.assertEqual(self.hit("gh", "pc", [19, 4, 1])["rider"], {"resisted": False, "slowed_m": 2})
        self.assertTrue(self.db.execute("SELECT 1 FROM condition_instance WHERE target='pc' AND expiry GLOB 'turn:*'").fetchone())
        e.audit_world(self.db)
        self.end("gh")                                                         # a round passes: both persist
        self.assertTrue(self.db.execute("SELECT 1 FROM condition_instance WHERE target='pc'").fetchone())
        self.assertTrue(self.db.execute("SELECT 1 FROM effect WHERE channel='slow:through'").fetchone())
        self.end("pc")                                                         # the target's turn ends: both end
        self.assertFalse(self.db.execute("SELECT 1 FROM condition_instance WHERE target='pc'").fetchone())
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE channel='slow:through'").fetchone())



class ZeroHP(Riders):
    """R-M8-10: a nonliving body at 0 HP has a typed terminal state on every damage path, never a dying window."""
    test_venom_waits_for_the_targets_turn_and_is_resisted_where_authored = None
    test_slow_and_chill_reduce_movement_without_stacking = None
    test_numbing_and_claimed_resistance_effects = None
    STRUCT = dict(HARM, wound="structural")

    def low(self, who, hp=1):
        body = c.load(self.db, who)
        body["resources"]["hp"] = hp
        self.db.execute("UPDATE actor SET document=? WHERE id=?", (k.encode(body), who))

    def state(self, who):
        body = c.load(self.db, who)
        survival = self.db.execute("SELECT 1 FROM survival WHERE actor=?", (who,)).fetchone()
        return body.get("life", "alive"), body["creature"].get("remains"), body["resources"]["hp"], bool(survival)

    def test_every_damage_path_reaches_the_category_state(self):
        self.make("pc")
        # Attack: creature.skeleton (undead) is destroyed; no survival deadline is created.
        self.spawn("sk", "creature.skeleton"); self.low("sk")
        self.hit("pc", "sk", [20, 1, 1], harm=self.STRUCT)
        self.assertEqual(self.state("sk"), ("dead", "destroyed", 0, False))
        # Trauma: creature.stone_golem (construct) becomes an inert wreck.
        self.spawn("sg", "creature.stone_golem"); self.low("sg")
        self.dm("trauma", [6] + TRAIL, actor="pc", target="sg", reason="Synthetic rockfall", category="traumatic",
                count=1, sides=6, flat=0, harm=self.STRUCT, public=True)
        self.assertEqual(self.state("sg"), ("dead", "wreck", 0, False))
        # Decisive "stable" on creature.bronze_guard (construct): still a wreck, a structural (not biological) wound.
        self.spawn("bg", "creature.bronze_guard")
        self.op(dict(op="decisive", actor="pc", target="bg", reason="Synthetic resolution", defenseless=True,
                     feasible=True, unprotected=True, uncertainty=False, outcome="stable", public=True))
        self.assertEqual(self.state("bg"), ("dead", "wreck", 0, False))
        self.assertEqual(c.load(self.db, "bg")["wounds"], ["structural"])
        # A cast: creature.flame_elemental, creature.astral_colossus and creature.salt_horror are destroyed.
        for who, key in (("fe", "creature.flame_elemental"), ("ac", "creature.astral_colossus"),
                         ("sh", "creature.salt_horror")):
            self.spawn(who, key); self.low(who)
            d = c.record(self.db, test_m3.DART, {"spell"})
            self.op(dict(op="cast", actor="pc", target=who, spell=test_m3.DART, distance_m=1, harm=self.STRUCT,
                         requirements=d["program"]["requirements"], vitality=False, public=True), [20, 6, 6, 6] + TRAIL)
            self.assertEqual(self.state(who), ("dead", "destroyed", 0, False), key)
        # Living controls keep the biological window: creature.wolf, and creature.shade_elemental (authored living).
        for who, key in (("wf", "creature.wolf"), ("se", "creature.shade_elemental")):
            self.spawn(who, key); self.low(who)
            self.hit("pc", who, [20, 1, 1])
            self.assertEqual(self.state(who), ("dying", None, 0, True), key)
        e.audit_world(self.db)
        portable.export(self.db, self.root / "z.zip"); portable.restore(self.root / "z.zip", self.root / "z")
        self.assertEqual(c.load(k.connect(self.root / "z/state.sqlite"), "sg")["creature"]["remains"], "wreck")

    def test_terminal_state_ends_holds_and_allows_no_recovery(self):
        self.make("pc")
        self.spawn("wa", "creature.weaver_automaton")        # a construct with an authored grapple (rank 2)
        self.battle("wa", "pc")
        terms = dict(attribute="STR", skill="Athletics", modifier=0)
        self.op(dict(op="maneuver", actor="wa", name="grapple", target="pc", outcome="restrained", public=True,
                     opposition=dict(attacker=terms, defender=terms, binary="threshold")), [20, 1])
        self.assertTrue(self.db.execute("SELECT 1 FROM condition_instance WHERE source='wa'").fetchone())
        self.end("wa")
        self.low("wa")
        self.dm("trauma", [6, 6] + TRAIL, actor="pc", target="wa", reason="Synthetic falling beam", category="traumatic",
                count=2, sides=6, flat=0, harm=self.STRUCT, public=True)
        self.assertEqual(self.state("wa"), ("dead", "wreck", 0, False))
        self.assertFalse(self.db.execute("SELECT 1 FROM condition_instance WHERE source='wa'").fetchone())
        with self.assertRaisesRegex(ValueError, "irreversible|incapacitated"):
            self.hit("wa", "pc", [20, 1, 1])                     # no voluntary action
        self.op(dict(op="end_battle", actor="pc", resolution="victory", reason="Synthetic", public=True))
        with self.assertRaisesRegex(ValueError, "irreversible|nonliving"):
            test_m3.M3.cast(self, test_m3.MEND, target="wa", faces=[20, 6, 6, 6])
        with self.assertRaisesRegex(ValueError, "not dying"):
            self.op(dict(op="stabilize", actor="pc", target="wa", dc=10, binary="threshold", public=True), [20])
        with self.assertRaisesRegex(ValueError, "irreversible"):
            self.op(dict(op="rest", actor="wa", seconds=28800, safe=True, injury_recovery_limit=99))
        # The finite reward and harvest identity hold: one resolution, bounded remains.
        ceiling = self.src("creature.weaver_automaton")["reward_xp_reference"]
        reward = lambda n, **kw: self.dm("creature_reward", actor="pc", creature="wa", amount=n, basis="Synthetic",
                                         **{"resolution": "defeated", "challenge": "Synthetic workshop fight", **kw})
        reward(ceiling)
        with self.assertRaisesRegex(ValueError, "ceiling|already"):
            reward(1)
        cand = self.src("creature.weaver_automaton")["harvest_candidates"][0]
        material = {"id": cand["material_id"], "version": 1}
        take = lambda n: self.dm("harvest", [20], actor="pc", creature="wa", material=material, quantity={"count": n},
                                 check=dict(attribute="INT", skill="Artifice", dc=10), tools=[],
                                 feasibility="Synthetic: intact casing", risk="none known", seconds=1800, safe=True,
                                 basis="Synthetic salvage")
        with self.assertRaisesRegex(ValueError, "ceiling"):
            take(int(cand["quantity"]) + 1)
        self.assertTrue(take(1)["harvested"])

    def test_terminal_cleanup_keeps_other_actors_lawful_effects(self):
        # creature.wight destroyed: its dread on the target stays until spent or the encounter ends, and a slow
        # another combatant laid on the wight is that combatant's effect, not the wight's to end.
        self.make("pc")
        self.spawn("wt", "creature.wight")
        self.spawn("rw", "creature.rime_wolf")
        self.battle("wt", "rw", "pc")
        self.op(dict(op="creature_ability", actor="wt", target="pc", ability="fear", distance_m=5, visible=True,
                     reason="Synthetic contest", public=True), [1] + TRAIL)
        self.end("wt")
        self.hit("rw", "wt", [19, 4], harm=self.STRUCT)
        self.low("wt")
        body = c.load(self.db, "wt")
        e.damage(self.db, "wt", body, [dict(type="bludgeoning", raw=20, armor=False, traits=[])], "bludgeoning",
                 self.STRUCT, e.Rolls(Faces([20] * 4)))
        e.save(self.db, "wt", body)
        self.assertEqual(self.state("wt"), ("dead", "destroyed", 0, False))
        self.assertTrue(self.db.execute("SELECT 1 FROM effect WHERE caster='wt' AND target='pc' AND channel='condition:dread'").fetchone())
        self.assertTrue(self.db.execute("SELECT 1 FROM effect WHERE caster='rw' AND target='wt' AND channel='slow'").fetchone())
        e.audit_world(self.db)

    def test_legacy_or_mistyped_zero_hp_states_fail_closed(self):
        self.make("pc")
        self.spawn("sk", "creature.skeleton")
        self.spawn("wf", "creature.wolf")
        body = c.load(self.db, "sk")
        for life in ("dying", "stable", "dead"):             # biological or untyped states from an earlier build
            with self.assertRaisesRegex(ValueError, "nonliving zero-HP state needs adjudication"):
                c.validate_actor(self.db, "sk", dict(body, life=life, resources=dict(body["resources"], hp=0)))
        wreck = dict(body, life="dead", resources=dict(body["resources"], hp=0), creature=dict(body["creature"], remains="wreck"))
        with self.assertRaisesRegex(ValueError, "invalid nonliving remains"):
            c.validate_actor(self.db, "sk", wreck)            # an undead body is destroyed, not a wreck
        wolf = c.load(self.db, "wf")
        with self.assertRaisesRegex(ValueError, "invalid nonliving remains"):
            c.validate_actor(self.db, "wf", dict(wolf, life="dead", resources=dict(wolf["resources"], hp=0),
                                                 creature=dict(wolf["creature"], remains="destroyed")))
        alive = dict(body, creature=dict(body["creature"], remains="destroyed"))
        with self.assertRaisesRegex(ValueError, "nonliving zero-HP state needs adjudication"):
            c.validate_actor(self.db, "sk", alive)


class Actions(Riders):
    """C3b: defensive actions, the troll's recovery, sweeps, the manticore's volley and creature heals."""
    test_venom_waits_for_the_targets_turn_and_is_resisted_where_authored = None
    test_slow_and_chill_reduce_movement_without_stacking = None
    test_numbing_and_claimed_resistance_effects = None

    def act(self, who, name, faces=(), **kw):
        return self.op(dict(op="creature_ability", actor=who, ability=name, reason="Synthetic contest", public=True, **kw),
                       list(faces))

    def slash(self, who, raw, kind="slashing"):
        body = c.load(self.db, who)
        out = e.damage(self.db, who, body, [dict(type=kind, raw=raw, armor=True, traits=[])], kind,
                       dict(HARM, wound="structural" if not cr.terms(self.db, body)["living"] else "acute"), e.Rolls(random.Random(0)))
        e.save(self.db, who, body)
        return out

    def test_defensive_actions(self):
        self.make("pc")
        self.spawn("ib", "creature.ironback_boar")           # natural DR from the row, +2 until its next turn start
        self.spawn("ct", "creature.cinder_tortoise")         # +3 DR in its shell, no movement or attack
        base_ib, base_ct = cr.terms(self.db, c.load(self.db, "ib"))["natural_dr"], cr.terms(self.db, c.load(self.db, "ct"))["natural_dr"]
        with self.assertRaisesRegex(ValueError, "in a battle"):
            self.act("ib", "stone_hide")
        self.battle("ib", "ct", "pc")
        mp = c.load(self.db, "ib")["resources"]["mp"]
        self.assertEqual(self.act("ib", "stone_hide")["dr_bonus"], 2)
        self.assertEqual(c.load(self.db, "ib")["resources"]["mp"], mp - 4)
        self.assertEqual(self.slash("ib", 10), 10 - base_ib - 2)
        self.end("ib")
        withdrawn = self.act("ct", "shell")
        self.assertTrue(withdrawn["withdrawn"])
        self.assertEqual(self.slash("ct", 10), 10 - base_ct - 3)
        self.end("ct")
        self.end("pc")                                       # the boar's turn starts: the surge ends
        self.assertEqual(self.slash("ib", 10), 10 - base_ib)
        with self.assertRaisesRegex(ValueError, "already used this encounter"):
            self.act("ib", "stone_hide")
        self.end("ib")
        with self.assertRaisesRegex(ValueError, "shell"):
            self.op(dict(op="move", actor="ct", meters=1, mode="ground", public=True))
        with self.assertRaisesRegex(ValueError, "shell"):
            self.hit("ct", "pc", [19, 4])
        self.assertFalse(self.act("ct", "shell")["withdrawn"])  # the next action releases it
        self.assertEqual(self.slash("ct", 10), 10 - base_ct)
        self.end("ct"); self.end("pc")
        self.op(dict(op="end_battle", actor="ib", resolution="truce", reason="Synthetic", public=True))
        self.battle("ib", "pc")                              # a new encounter refreshes the once-per-encounter use
        self.assertEqual(self.act("ib", "stone_hide")["dr_bonus"], 2)

    def test_built_in_shield_blocks_toward_the_declared_direction(self):
        self.make("pc")
        self.spawn("bg", "creature.bronze_guard")
        self.battle("pc", "bg")
        sp_before = c.load(self.db, "bg")["resources"]["sp"]
        with self.assertRaisesRegex(ValueError, "faces the attack"):
            self.hit("pc", "bg", [10, 4], reaction="shield_block", harm=dict(HARM, wound="structural"))
        pd = c.derived(self.db, c.load(self.db, "bg"))["physical_defense"]
        pc = c.load(self.db, "pc")
        total = c.derived(self.db, pc)["effective"]["STR"] + e.rank(pc, "Unarmed")
        out = self.hit("pc", "bg", [pd + 1 - total, 4], reaction="shield_block", interceptable=True,
                       harm=dict(HARM, wound="structural"))
        self.assertFalse(out["hit"])                         # would meet the bare defense; +2 turns it aside
        self.assertEqual(c.load(self.db, "bg")["resources"]["sp"], sp_before - 2)   # standard reaction cost

    def test_troll_recovers_unless_burned(self):
        self.make("pc")
        self.spawn("tr", "creature.cave_troll")
        self.battle("tr", "pc")
        self.slash("tr", 20)
        hp = c.load(self.db, "tr")["resources"]["hp"]
        self.end("tr"); self.end("pc")                       # turn start: +2
        self.assertEqual(c.load(self.db, "tr")["resources"]["hp"], hp + 2)
        self.end("tr")
        self.slash("tr", 5, kind="fire")
        burned = c.load(self.db, "tr")["resources"]["hp"]
        self.end("pc")                                       # fire since its previous turn: no recovery this time
        self.assertEqual(c.load(self.db, "tr")["resources"]["hp"], burned)
        self.end("tr"); self.end("pc")
        self.assertEqual(c.load(self.db, "tr")["resources"]["hp"], burned + 2)

    def test_sweeps_volley_and_heals(self):
        self.make("pc"); self.make("ally")
        self.spawn("hy", "creature.marsh_hydra")             # two attacks on distinct adjacent targets, 4 SP
        self.battle("hy", "pc", "ally")
        sweep = [dict(target=t, harm=HARM, modifier=0, advantage=False, disadvantage=False) for t in ("pc", "ally")]
        with self.assertRaisesRegex(ValueError, "adjacent"):
            self.act("hy", "sweep", attacks=sweep)
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.act("hy", "sweep", attacks=[sweep[0], sweep[0]], adjacent=True)
        sp_before = c.load(self.db, "hy")["resources"]["sp"]
        out = self.act("hy", "sweep", [19, 1, 1, 19, 1, 1] + TRAIL, attacks=sweep, adjacent=True)
        self.assertEqual([x["hit"] for x in out["attacks"]], [True, True])
        self.assertEqual(c.load(self.db, "hy")["resources"]["sp"], sp_before - 4)
        with self.assertRaisesRegex(ValueError, "no action available"):
            self.hit("hy", "pc", [19, 4, 4])                 # one action
        self.op(dict(op="end_battle", actor="hy", resolution="truce", reason="Synthetic", public=True))
        self.spawn("mt", "creature.manticore")               # spine volley 20 m, AGI + rank 4, 2d6 piercing, 3 SP
        volley = lambda faces, **kw: self.hit("mt", "pc", faces, **{"attribute": "AGI", "skill": "Archery", "profile": "volley", **kw})
        with self.assertRaisesRegex(ValueError, "beyond natural reach"):
            volley([19, 3, 3], distance_m=21)
        hp = c.load(self.db, "pc")["resources"]["hp"]
        sp_before = c.load(self.db, "mt")["resources"]["sp"]
        out = volley([19, 3, 3], distance_m=20)
        self.assertEqual((out["hit"], out["damage"]), (True, 6))   # no attribute damage on the ranged volley
        self.assertEqual((c.load(self.db, "pc")["resources"]["hp"], c.load(self.db, "mt")["resources"]["sp"]), (hp - 6, sp_before - 3))
        with self.assertRaisesRegex(ValueError, "use the authored volley"):
            volley([19, 3, 3], distance_m=5, attribute="STR")
        self.spawn("sw", "creature.sunwing")                 # touch: willing living creature, 1d6+SPI, 2 MP
        spi = self.src("creature.sunwing")["attributes"]["SPI"]
        with self.assertRaisesRegex(ValueError, "willing"):
            self.act("sw", "heal", [4], target="pc", distance_m=0)
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.act("sw", "heal", [4], target="pc", distance_m=1, willing=True)
        healed = self.act("sw", "heal", [4], target="pc", distance_m=0, willing=True)
        self.assertEqual((healed["healed"], healed["payment"]["mp"]), (4 + spi, 2))   # within the recoverable ceiling
        self.spawn("sk", "creature.skeleton")
        self.spawn("ph", "creature.phoenix")
        with self.assertRaisesRegex(ValueError, "does not repair a nonliving creature"):
            self.act("ph", "heal", [4, 4, 4, 4], target="sk", distance_m=0)
        self.kill("sk")
        with self.assertRaisesRegex(ValueError, "no resurrection"):
            self.act("ph", "heal", [4, 4, 4, 4], target="sk", distance_m=0)


class Scopes(Riders):
    """C3c: scoped creature check modifiers, claimed by the DM and verified by the engine."""
    test_venom_waits_for_the_targets_turn_and_is_resisted_where_authored = None
    test_slow_and_chill_reduce_movement_without_stacking = None
    test_numbing_and_claimed_resistance_effects = None

    def claim(self, who, skill, attribute, faces, **kw):
        action = dict(op="character_check", actor=who, attribute=attribute, skill=skill, modifier=0, dc=10,
                      stakes="Synthetic stakes", public=True, **kw)
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"check-{rev}", expected_revision=rev, actions=[action]), Faces(faces), dm=True)["outcomes"][0]

    def test_scoped_checks_apply_only_where_authored(self):
        self.make("pc")
        self.spawn("fx", "creature.fox")                     # sheet Survival 1; "Survival rank 2 for scent tracking"
        self.spawn("ml", "creature.mule")                    # "+2 to terrain checks on rocky paths"
        self.spawn("ow", "creature.night_owl")               # "Stealth rank 4 in flight", but no authored flight mode
        self.spawn("rv", "creature.revenant")                # "+2 resistance against fear"
        self.assertEqual(self.claim("fx", "Survival", "VIT", [10])["total"], 10 - 2 + 1)
        self.assertEqual(self.claim("fx", "Survival", "VIT", [10], creature_scope="scent tracking")["total"], 10 - 2 + 2)
        with self.assertRaisesRegex(ValueError, "cover this skill"):
            self.claim("fx", "Athletics", "STR", [10], creature_scope="scent tracking")
        with self.assertRaisesRegex(ValueError, "no such creature scope"):
            self.claim("ml", "Survival", "VIT", [10], creature_scope="scent tracking")
        self.assertEqual(self.claim("ml", "Athletics", "STR", [10], creature_scope="terrain checks on rocky paths")["total"],
                         10 + 3 + 1 + 2)
        # A1 revision 2 authors the owl's 18 m as flight, so its "Stealth rank 4 in flight" scope now applies.
        owl = c.load(self.db, "ow")
        self.assertEqual((owl["creature"]["entry"]["version"], owl["creature"]["mode"]), (2, "flight"))
        self.assertEqual(self.claim("ow", "Stealth", "AGI", [10], creature_scope="in flight")["total"],
                         10 + c.derived(self.db, owl)["effective"]["AGI"] + 4)
        with self.assertRaisesRegex(ValueError, "kind of check"):
            self.claim("rv", "Endurance", "VIT", [10], creature_scope="against fear")   # an active check, not resistance
        self.assertEqual(self.claim("rv", "Spiritual Attunement", "SPI", [10], creature_scope="against fear", context="resistance",
                                    circumstances="Synthetic fear", against="fear")["total"], 10 + 3 + 0 + 2)
        # The wight's fear on the revenant: the scope rides the resistance claim through the shared bridge.
        self.spawn("wt", "creature.wight")
        self.op(dict(op="encounter", actor="pc", active=True))
        out = self.op(dict(op="creature_ability", actor="wt", target="rv", ability="fear", distance_m=5, visible=True,
                           reason="Synthetic contest", public=True, resistance={"creature_scope": "against fear"}), [16 - 3 - 2])
        self.assertFalse(out["applied"])                     # 11 + SPI 3 + 2 meets DC16; without the scope it would not

    def test_forced_movement_resistance(self):
        self.make("pc")
        self.spawn("sg", "creature.stone_golem")             # "+2 resistance to forced movement"
        self.spawn("ge", "creature.giant_elk")               # "Athletics rank 3 against forced movement" (sheet 2)
        self.battle("pc", "sg", "ge")
        pc = c.load(self.db, "pc")
        push = c.derived(self.db, pc)["effective"]["STR"] + e.rank(pc, "Athletics")
        terms = dict(attribute="STR", skill="Athletics", modifier=0)
        shove = lambda target, faces, scope=None: self.op(dict(
            op="maneuver", actor="pc", name="shove", target=target, outcome="displaced", public=True,
            opposition=dict(attacker=terms, defender=dict(terms, **({"creature_scope": scope} if scope else {})), binary="threshold")), faces)
        # The golem defends with STR 5 + Athletics 3 + 2 = 10: a push total of exactly 10 ties and fails.
        self.assertFalse(shove("sg", [10 - push + 10, 10], "to forced movement")["applied"])
        self.end("pc"); self.end("sg"); self.end("ge")
        self.assertTrue(shove("ge", [10 - push + 10, 2], "against forced movement")["applied"])   # 2 + 5 + 3 = 10 < total
        self.end("pc"); self.end("sg"); self.end("ge")
        with self.assertRaisesRegex(ValueError, "no such creature scope"):
            shove("ge", [10, 10], "to forced movement")


class Recorder:
    """A test-only RNG that records every randint call and returns the forced face clamped to the die."""
    def __init__(self, face):
        self.face, self.calls = face, []

    def randint(self, lo, hi):
        self.calls.append((lo, hi))
        return max(lo, min(self.face, hi))


class PreRoll(Actions):
    """ChatGPT host QA M8-01 (8941bfa): an anatomically ineligible injury declaration is refused before any RNG,
    action or payment, identically whether the die would hit or miss, on every damage entry point."""
    test_sweeps_volley_and_heals = None
    adept = sp.AreaDamage.adept
    STRUCT = dict(HARM, wound="structural")

    def probe(self, action, face, dm=False):
        rev = k.state(self.db)["revision"]
        rng = Recorder(face)
        try:
            out = k.transact(self.db, dict(id=f"probe-{rev}-{face}", expected_revision=rev, actions=[action]), rng, dm=dm)
            return out["outcomes"][0], rng.calls, k.state(self.db)["revision"] - rev
        except ValueError as err:
            return str(err), rng.calls, k.state(self.db)["revision"] - rev

    def refused(self, action, message, dm=False, watch=("pc", "sk")):
        """Paired forced-miss and forced-hit probes: same refusal, no die consulted, no revision or sheet change."""
        before = {w: c.load(self.db, w) for w in watch}
        for face in (1, 20):
            out, calls, moved = self.probe(action, face, dm)
            self.assertIsInstance(out, str, (action["op"], face))
            self.assertIn(message, out)
            self.assertEqual((calls, moved), ([], 0), (action["op"], face))
        self.assertEqual({w: c.load(self.db, w) for w in watch}, before)

    def swing(self, who, target, harm, **kw):
        return dict(op="attack", actor=who, target=target, reason="Synthetic contest", weapon=None, skill="Unarmed",
                    attribute="STR", modifier=0, advantage=False, disadvantage=False, harm=harm, public=True, **kw)

    def test_ineligible_injury_is_refused_before_rng_on_every_damage_path(self):
        self.make("pc")
        self.spawn("sk", "creature.skeleton")                 # nonliving and authored no_bleeding
        # Ordinary physical attack: acute and hemorrhage on a skeleton (the QA probe's exact shape).
        self.refused(self.swing("pc", "sk", HARM), "no biological injury")
        self.refused(self.swing("pc", "sk", dict(HARM, wound="hemorrhage")), "no biological bleeding")
        # Circumstantial trauma.
        trauma = dict(op="trauma", actor="pc", target="sk", reason="Synthetic rockfall", category="traumatic",
                      count=1, sides=6, flat=0, harm=HARM, public=True)
        self.refused(trauma, "no biological injury", dm=True)
        # A creature's natural attack, and its venom rider's separate harm terms.
        self.spawn("sn", "creature.snake")
        self.refused(self.swing("sn", "sk", self.STRUCT, rider_harm=dict(HARM, lethal=False)), "no biological injury",
                     watch=("pc", "sk", "sn"))
        # A creature's innate magical attack.
        self.spawn("eh", "creature.ember_hound")
        self.refused(dict(op="creature_ability", actor="eh", target="sk", ability="flame", distance_m=1, harm=HARM,
                          reason="Synthetic contest", public=True), "no biological injury", watch=("sk", "eh"))
        # A sweep: one lawful head and one ineligible head; nothing is paid and neither head rolls.
        self.make("ally")
        self.spawn("hy", "creature.marsh_hydra")
        self.battle("hy", "pc", "ally", "sk")
        heads = [dict(target="ally", harm=HARM, modifier=0, advantage=False, disadvantage=False),
                 dict(target="sk", harm=HARM, modifier=0, advantage=False, disadvantage=False)]
        self.refused(dict(op="creature_ability", actor="hy", ability="sweep", attacks=heads, adjacent=True,
                          reason="Synthetic contest", public=True), "no biological injury", watch=("ally", "sk", "hy"))
        self.op(dict(op="end_battle", actor="hy", resolution="truce", reason="Synthetic", public=True))
        # A single-target damage spell.
        d = c.record(self.db, test_m3.DART, {"spell"})
        self.refused(dict(op="cast", actor="pc", target="sk", spell=test_m3.DART, distance_m=1, harm=HARM,
                          requirements=d["program"]["requirements"], vitality=False, public=True), "no biological injury")
        # An area spell: a lawful exposure alongside an ineligible one.
        fire = {"id": "flame.fireball", "version": 1}
        self.adept("ev", fire)
        at = lambda who, harm: dict(target=who, basis="Declared inside the blast radius", harm=harm, cover="none")
        self.refused(dict(op="cast", actor="ev", spell=fire, distance_m=20, vitality=False, public=True, shape="radius",
                          requirements=sp.cm.SPELLS["flame.fireball"]["program"]["requirements"],
                          exposed=[at("pc", HARM), at("sk", HARM)]), "no biological injury", watch=("pc", "sk", "ev"))
        # Delayed venom carried on a nonliving sheet is invalid state, not a deferred refusal (valid only in battle).
        self.battle("sn", "pc", "sk")
        venom = cr.terms(self.db, c.load(self.db, "sn"))["rider"]["venom"]
        item = dict(id="v1", source=c.load(self.db, "sn")["creature"]["entry"], count=venom[0], sides=venom[1], harm=HARM)
        with self.assertRaisesRegex(ValueError, "no biological injury"):
            cr.validate_delayed(self.db, [item], c.load(self.db, "sk"))
        cr.validate_delayed(self.db, [item], c.load(self.db, "pc"))

    def test_lawful_injury_classes_still_resolve_on_hit_and_miss(self):
        self.make("pc", stats=dict.fromkeys(("AGI", "VIT", "INT", "SPI", "CHA"), 0) | {"STR": 2}, perks=[])
        self.make("ally")
        self.spawn("sk", "creature.skeleton")
        for face, landed in ((1, False), (20, True)):
            out, calls, moved = self.probe(self.swing("pc", "sk", self.STRUCT), face)
            self.assertEqual((out["hit"], moved), (landed, 1))
            self.assertEqual(calls[0], (1, 20))                # the attack die is consulted for a lawful declaration
        self.assertLess(c.load(self.db, "sk")["resources"]["hp"], self.src("creature.skeleton")["resources"]["hp_max"])
        for face, landed in ((1, False), (20, True)):           # hemorrhage on a living, bleeding target stays lawful
            out, calls, moved = self.probe(self.swing("pc", "ally", dict(HARM, wound="hemorrhage")), face)
            self.assertEqual((out["hit"], moved), (landed, 1))

if __name__ == "__main__":
    unittest.main()
