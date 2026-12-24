"""M8 section 4: the creature abilities that depend on the scene. The DM states the circumstance, the engine owns every
authored number. Each creature is named with its authored terms, and every effect is followed to where it is consumed."""
import unittest

import test_m8_creatures as base
from test_m3 import HARM
from test_m8_spells import TRAIL
from engine import ancestry, characters as c, creatures as cr, encounter as e, kernel as k, portable

PLAIN = dict(HARM, injury_dc=1)


class Scenes(base.Creatures):
    for _name in [n for n in dir(base.Creatures) if n.startswith("test_")]:   # they run in their own module
        locals()[_name] = None
    del _name

    def setUp(self):
        super().setUp()
        self.make("pc", level=4)

    def act(self, who, name, faces=(), **kw):
        return self.op(dict(op="creature_ability", actor=who, ability=name, reason="Synthetic", public=True, **kw), list(faces) + TRAIL)

    def needs(self, who, name):
        return cr.terms(self.db, c.load(self.db, who))["abilities"][name]["needs"]

    def res(self, who):
        return c.load(self.db, who)["resources"]

    def set(self, who, **values):
        doc = c.load(self.db, who)
        doc["resources"].update(values)
        self.db.execute("UPDATE actor SET document=? WHERE id=?", (k.encode(doc), who))

    def no(self, pattern, call, *args, **kw):
        before = self.db.execute("SELECT revision FROM state").fetchone()[0], \
            {r[0]: r[1] for r in self.db.execute("SELECT id,document FROM actor")}
        with self.assertRaisesRegex(ValueError, pattern):
            call(*args, **kw)
        self.assertEqual(before, (self.db.execute("SELECT revision FROM state").fetchone()[0],
                                  {r[0]: r[1] for r in self.db.execute("SELECT id,document FROM actor")}))

    def fight(self, *order):
        """The first name acts first."""
        self.op(dict(op="start_battle", actors=list(order), public=True), [20] + [1] * (len(order) - 1))
        first = self.db.execute("SELECT actor FROM combatant WHERE position=0").fetchone()[0]
        self.assertEqual(first, order[0])

    def stop(self, who):
        self.op(dict(op="end_battle", actor=who, resolution="truce", reason="Synthetic", public=True), TRAIL)

    def move(self, who, meters, mode="ground", **kw):
        return self.op(dict(op="move", actor=who, public=True, meters=meters, mode=mode, **kw))

    def round_trip(self, name):
        portable.export(self.db, self.root / f"{name}.zip")
        portable.restore(self.root / f"{name}.zip", self.root / name)
        return k.connect(self.root / f"{name}/state.sqlite")

    def test_breaths_and_the_pressure_wave(self):
        self.make("two", level=4)
        for key, name, size, count, kind, spi, attribute in (
                ("creature.ash_dragon", "breath", 15, 5, "fire", True, "AGI"), ("creature.white_dragon", "breath", 15, 5, "cold", True, "VIT"),
                ("creature.storm_dragon", "breath", 20, 5, "lightning", True, "AGI"),
                ("creature.abyssal_leviathan", "pressure_wave", 8, 3, "bludgeoning", False, "VIT")):
            who = key[9:]
            self.spawn(who, key)
            spec = cr.terms(self.db, c.load(self.db, who))["abilities"][name]
            self.assertEqual((spec["size_m"], spec["dice"], spec["type"], spec["mp"], spec["dc"], spec["attribute"]), (size, (count, 6), kind, 11, 22, attribute))
            push = dict(displacement_feasible=True) if spec["push"] else {}
            seen = lambda t, metres=size, **kw: dict(target=t, basis="Synthetic", distance_m=metres, harm=PLAIN, **push, **kw)
            for t in ("pc", "two"): self.set(t, hp=c.derived(self.db, c.load(self.db, t))["maxima"]["hp"])
            self.no("beyond the authored area", self.act, who, name, exposed=[seen("pc", size + 1)])
            self.no("cannot include its source", self.act, who, name, exposed=[seen(who)])
            self.no("exposed only once", self.act, who, name, exposed=[seen("pc"), seen("pc")])
            before = self.res("pc")["hp"], self.res("two")["hp"], self.res(who)["mp"]
            # pc fails the check and takes it all; the other succeeds through a declared circumstance and takes half.
            faces = [1] + [1] * count + [20] + [2] * count
            bonus = c.load(self.db, who)["stats"]["SPI"] if spi else 0
            out = self.act(who, name, faces, exposed=[seen("pc"), seen("two", resistance={"modifier": 20, "circumstances": "Synthetic cover"})])
            full, half = count + bonus, (2 * count + bonus) // 2
            self.assertEqual((out["targets"]["pc"]["damage"], out["targets"]["two"]["damage"]), (full, half), key)
            self.assertEqual((before[0] - self.res("pc")["hp"], before[1] - self.res("two")["hp"], before[2] - self.res(who)["mp"]), (full, half, 11))
            if push:
                self.assertEqual((out["targets"]["pc"]["displaced_m"], out["targets"]["two"]["displaced_m"]), (5, 0))

    def test_a_breath_meets_a_warding_reaction(self):
        ward = base.sp.ref("radiance.radiant_ward")
        self.learn("mage", [ward])
        self.spawn("d", "creature.ash_dragon")
        out = self.act("d", "breath", [3, 1] + [1] * 5, exposed=[dict(target="mage", basis="Synthetic", distance_m=3, harm=PLAIN,
                                                                     target_reaction=self.guard(ward, "mage"))])
        hit = out["targets"]["mage"]
        self.assertGreater(hit["reaction"]["absorbed"], 0)
        self.assertEqual(hit["damage"], 5 + c.load(self.db, "d")["stats"]["SPI"] - hit["reaction"]["absorbed"])

    def test_teleports_spend_mana_and_the_action(self):
        for key, reach, mp in (("creature.arcane_elemental", 10, 4), ("creature.astral_colossus", 10, 7),
                               ("creature.folding_hound", 10, 4), ("creature.prism_gecko", 5, 4)):
            who = key[9:]
            self.spawn(who, key)
            needs, start = self.needs(who, "teleport"), self.res(who)["mp"]
            self.assertIn("no anti-teleport ward bars it", needs)
            self.no("beyond ability range", self.act, who, "teleport", distance_m=reach + 1, at="A ledge", confirmed=needs)
            self.no("the DM confirms exactly", self.act, who, "teleport", distance_m=reach, at="A ledge", confirmed=needs[:1])
            self.assertEqual(self.act(who, "teleport", distance_m=reach, at="A ledge", confirmed=needs)["teleported_m"], reach)
            self.assertEqual(start - self.res(who)["mp"], mp, key)
        self.fight("folding_hound", "pc")
        self.act("folding_hound", "teleport", distance_m=4, at="Behind", confirmed=self.needs("folding_hound", "teleport"))
        self.no("no action available", self.hit, "folding_hound", "pc", [20, 1])      # "no attack in same action"

    def test_a_held_creature_cannot_teleport_away(self):
        self.spawn("g", "creature.prism_gecko")
        self.spawn("b", "creature.bear")
        self.fight("b", "g")
        self.op(dict(op="maneuver", name="grapple", actor="b", target="g", public=True, outcome="restrained", opposition=dict(
            binary="threshold", attacker=dict(attribute="STR", skill="Athletics", modifier=0),
            defender=dict(attribute="AGI", skill="Acrobatics", modifier=0))), [20, 1])
        self.op(dict(op="end_turn", actor="b", public=True), TRAIL)
        self.no("release the hold first", self.act, "g", "teleport", distance_m=3, at="A wall", confirmed=self.needs("g", "teleport"))

    def test_concealment_hides_from_sight_until_a_hostile_act(self):
        self.spawn("fox", "creature.shade_fox")
        self.no("the DM confirms exactly", self.act, "fox", "conceal", confirmed=[])     # not in full light
        self.act("fox", "conceal", confirmed=["the light is dim"])
        self.assertEqual(self.res("fox")["mp"], 18)
        seen = self.hit("pc", "fox", [20, 1], sight_dependent=True)                     # two faces: disadvantage
        self.assertFalse(seen["hit"])
        self.hit("fox", "pc", [1])
        self.assertTrue(self.hit("pc", "fox", [20, 1, 1], sight_dependent=True)["hit"])  # revealed by its own attack
        self.act("fox", "conceal", confirmed=["the light is dim"])
        effect, = self.db.execute("SELECT id FROM effect WHERE target='fox' AND channel='state:invisible'").fetchone()
        self.dm("end_item_effect", effect=effect, reason="It ran into full light", public=True)
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE channel='state:invisible'").fetchone())

    def test_the_night_court_hides_two_companions_and_resists_fear(self):
        self.make("two", level=4); self.make("three", level=4)
        self.spawn("s", "creature.night_court_stag")
        friends = [dict(target=x, willing=True) for x in ("pc", "two")]
        self.no("too many companions", self.act, "s", "conceal", companions=friends + [dict(target="three", willing=True)])
        self.no("willing", self.act, "s", "conceal", companions=[dict(target="pc", willing=False)])
        self.act("s", "conceal", companions=friends)
        hidden = lambda: {r[0] for r in self.db.execute("SELECT target FROM effect WHERE channel='state:invisible' AND concentration=1")}
        self.assertEqual((hidden(), self.res("s")["mp"]), ({"s", "pc", "two"}, 29))
        self.assertEqual(self.round_trip("hidden").execute("SELECT count(*) FROM effect").fetchone()[0], 3)
        self.hit("pc", "three", [1])
        self.assertEqual(hidden(), {"s", "two"})                                          # each recipient reveals only itself
        self.op(dict(op="advance", seconds=60))
        self.assertEqual(hidden(), set())
        # +2 against fear: claimed on a resistance check, and part of the defense a Dread spell rolls against.
        check = dict(op="character_check", actor="s", attribute="SPI", skill="Spiritual Attunement", modifier=0, dc=15, stakes="Resist terror",
                     public=True, context="resistance", circumstances="A terrifying roar", creature_scope="vs fear")
        fear = self.dm(faces=[10], **check, against="fear")["bonus"]
        plain = self.dm(faces=[10], **{x: v for x, v in check.items() if x != "creature_scope"})["bonus"]
        self.assertEqual(fear - plain, 2)
        self.assertEqual((cr.fear_guard(c.load(self.db, "s")), cr.fear_guard(c.load(self.db, "pc"))), (2, 0))

    def test_effects_placed_in_the_scene_last_their_written_time(self):
        for key, name, mp, terms, seconds in (
                ("creature.mist_stag", "mist", 4, dict(radius_m=3, obscures=True), 60),
                ("creature.mirror_beast", "duplicate", 4, dict(illusion=True), 60),
                ("creature.mirror_sphinx", "illusion", 11, dict(illusion=True, radius_m=10), 60),
                ("creature.frost_hare", "freeze", 2, dict(dc=12), 60)):
            who = key[9:]
            self.spawn(who, key)
            start = self.res(who)["mp"]
            out = self.act(who, name, at="The ford", confirmed=self.needs(who, name))
            self.assertEqual((start - self.res(who)["mp"], out["seconds"]), (mp, seconds), key)
            for x, v in terms.items(): self.assertEqual(out[x], v)
            self.no("still active", self.act, who, name, at="The ford", confirmed=self.needs(who, name))
        place = c.load(self.db, "pc")["place"]["id"]
        from engine import features, professions
        self.assertEqual(len(features.player_view(self.db, place)), 2)                    # mist and ice; never the two illusions
        self.assertEqual(professions.item_states(self.db, "pc"), [])
        restored = self.round_trip("scene")
        self.assertEqual(restored.execute("SELECT count(*) FROM feature").fetchone()[0], 4)
        # Touching the duplicate exposes it. The mist and the illusion are held by concentration.
        beast, = self.db.execute("SELECT id FROM feature WHERE source='creature.mirror_beast'").fetchone()
        self.dm("end_item_effect", effect=beast, reason="Touched", public=True)
        self.assertEqual({r[0] for r in self.db.execute("SELECT caster FROM effect WHERE concentration=1")}, {"mist_stag", "mirror_sphinx"})
        # Frozen ground is the frost patch the engine already knows, with the hare's own DC 12.
        ice, = self.db.execute("SELECT id FROM feature WHERE source='creature.frost_hare'").fetchone()
        agi = c.load(self.db, "pc")["stats"]["AGI"] + e.rank(c.load(self.db, "pc"), "Acrobatics")
        self.assertTrue(self.dm("cross_ground", [12 - agi], actor="pc", feature=ice, reason="Running", public=True)["crossed"])
        self.assertTrue(self.dm("cross_ground", [11 - agi], actor="pc", feature=ice, reason="Running", public=True)["prone"])
        self.spawn("fe", "creature.frost_elemental")
        self.assertEqual(self.dm("cross_ground", actor="fe", feature=ice, reason="Running", public=True), {"crossed": True, "prone": False})
        self.op(dict(op="advance", seconds=60))
        self.assertEqual(self.db.execute("SELECT count(*) FROM feature").fetchone()[0], 0)

    def test_tampered_creature_effects_fail_the_audit(self):
        self.spawn("h", "creature.frost_hare")
        self.act("h", "freeze", at="The ford", confirmed=self.needs("h", "freeze"))
        from engine import features
        features.audit(self.db)
        for change in ("terms='{\"dc\":30}'", "source='creature.mist_stag'", "owner='pc'"):
            self.db.execute("SAVEPOINT t")
            self.db.execute("UPDATE feature SET " + change)
            with self.assertRaises(ValueError, msg=change): features.audit(self.db)
            self.db.execute("ROLLBACK TO t")
            self.db.execute("RELEASE t")

    def test_the_moth_veil_is_paid_for_each_round(self):
        self.spawn("m", "creature.sable_moth_swarm")
        self.fight("m", "pc")
        self.act("m", "veil", at="Around the swarm")
        count = lambda: self.db.execute("SELECT count(*) FROM feature").fetchone()[0]
        self.assertEqual((count(), self.res("m")["mp"]), (1, 18))
        self.round_trip("veil")
        self.op(dict(op="end_turn", actor="m", public=True), TRAIL)
        self.assertEqual(count(), 1)
        self.op(dict(op="end_turn", actor="pc", public=True), TRAIL)                        # its own next turn begins
        self.assertEqual(count(), 0)
        self.act("m", "veil", at="Around the swarm")
        self.assertEqual((count(), self.res("m")["mp"]), (1, 16))
        self.stop("m")
        self.op(dict(op="advance", seconds=6))
        self.assertEqual(count(), 0)

    def test_deceptions_are_contested_by_investigation(self):
        self.spawn("s", "creature.mirror_sphinx")
        ill = self.act("s", "illusion", at="The hall")["feature"]
        look = lambda faces, **kw: self.dm("see_through", faces, actor="pc", reason="Studying it", public=True, **kw)
        pc = c.load(self.db, "pc")
        mine = pc["stats"]["INT"] + e.rank(pc, "Investigation")
        edge = 7 + 5 - mine                                                                 # the sphinx: INT 7 + Umbra rank 5
        self.assertFalse(look([1 + edge, 1], feature=ill)["revealed"])                      # a tie keeps the illusion
        self.assertTrue(look([2 + edge, 1], feature=ill)["revealed"])
        self.spawn("m", "creature.mimic")
        self.no("a moving mimic", look, [10, 10], target="m", stationary=False)
        self.assertEqual((look([20, 1], target="m", stationary=True)["revealed"], look([1, 20], target="m", stationary=True)["revealed"]), (True, False))
        self.no("does not mimic", look, [10, 10], target="s", stationary=True)

    def test_charges_need_the_run_and_happen_in_battle(self):
        for key in ("creature.boar", "creature.bison", "creature.stone_ram"):
            who = key[9:]
            self.spawn(who, key)
            self.no("a charge needs 6 m", self.hit, who, "pc", [20], harm=PLAIN, charge=dict(approach_m=6))
            self.set("pc", hp=c.derived(self.db, c.load(self.db, "pc"))["maxima"]["hp"])
            self.fight(who, "pc")
            self.move(who, 5)
            self.no("a charge needs 6 m", self.hit, who, "pc", [20], harm=PLAIN, charge=dict(approach_m=6))
            self.move(who, 1)
            attack = cr.terms(self.db, c.load(self.db, who))["attack"]
            out = self.hit(who, "pc", [19] + [1] * 4, harm=PLAIN, charge=dict(approach_m=6))
            self.assertEqual(out["damage"], attack["dice_count"] + c.load(self.db, who)["stats"]["STR"] + 2, key)
            self.stop(who)
        self.spawn("w", "creature.wolf")
        self.no("has no charge", self.hit, "w", "pc", [20], charge=dict(approach_m=6))

    def test_the_giant_boar_shoves_what_it_hits(self):
        self.spawn("b", "creature.giant_boar")
        self.spawn("elk", "creature.giant_elk")
        self.fight("b", "elk")
        self.move("b", 6)
        charge = dict(approach_m=6, outcome="prone", creature_scope="against forced movement")
        out = self.hit("b", "elk", [19] + [1] * 2, harm=PLAIN, charge=charge)               # TRAIL's 20 resists or not by total
        beast, elk = c.load(self.db, "b"), c.load(self.db, "elk")
        total = 19 + beast["stats"]["STR"] + e.rank(beast, "Unarmed")
        self.assertEqual(out["charge"]["applied"], 20 + elk["stats"]["STR"] + 3 < total)
        self.op(dict(op="end_turn", actor="b", public=True), TRAIL)
        self.op(dict(op="end_turn", actor="elk", public=True), TRAIL)
        self.move("b", 6)
        dice = cr.terms(self.db, beast)["attack"]["dice_count"]
        out = self.hit("b", "elk", [19] + [1] * dice + [2], harm=PLAIN, charge=charge)
        self.assertEqual(out["charge"], {"applied": True, "outcome": "prone"})
        self.assertTrue(self.db.execute("SELECT 1 FROM condition_instance WHERE target='elk' AND kind='prone' AND source='b'").fetchone())
        self.assertEqual(cr.terms(self.db, elk)["attack"]["reach_or_range_m"], 3)            # "Reach 3 m"

    def test_a_giant_elk_reaches_three_metres_and_no_further(self):
        self.spawn("elk", "creature.giant_elk")
        self.assertIn("hit", self.hit("elk", "pc", [1], distance_m=3))
        self.no("beyond natural reach", self.hit, "elk", "pc", [1], distance_m=4)

    def test_a_wolf_gains_one_for_an_ally_beside_the_target(self):
        self.spawn("w", "creature.wolf"); self.spawn("w2", "creature.wolf")
        beast = c.load(self.db, "w")
        need = c.derived(self.db, c.load(self.db, "pc"))["physical_defense"] - beast["stats"]["STR"] - e.rank(beast, "Unarmed")
        self.assertFalse(self.hit("w", "pc", [need - 1])["hit"])
        self.assertTrue(self.hit("w", "pc", [need - 1, 1, 1], pack_ally="w2")["hit"])
        self.no("third creature", self.hit, "w", "pc", [20], pack_ally="pc")
        self.set("w2", hp=0)
        self.no("incapacitated", self.hit, "w", "pc", [20], pack_ally="w2")

    def test_senses_find_what_sight_cannot(self):
        for key, metres in (("creature.giant_bat", 20), ("creature.burrow_wyrm", 15), ("creature.whisper_ray", 10),
                            ("creature.shark", None), ("creature.clockwork_hound", None)):
            who = key[9:]
            self.spawn(who, key)
            spec = cr.terms(self.db, c.load(self.db, who))["sense"]
            near = {} if metres is None else {"distance_m": metres}
            call = dict(actor=who, target="pc", reason="Synthetic", public=True)
            self.assertEqual(self.dm("creature_sense", **call, **near, confirmed=spec["needs"])["located"], "pc", key)
            self.no("the DM confirms exactly", self.dm, "creature_sense", **call, **near, confirmed=[])
            if metres:
                self.no("beyond the authored sense", self.dm, "creature_sense", **call, distance_m=metres + 1, confirmed=spec["needs"])
        self.no("no authored special sense", self.dm, "creature_sense", actor="pc", target="shark", confirmed=[], reason="x", public=True)

    def test_keen_senses_and_dark_sight_on_checks(self):
        self.spawn("e", "creature.eagle"); self.spawn("f", "creature.fox"); self.spawn("o", "creature.night_owl")
        check = lambda who, scope, skill="Investigation", **kw: dict(actor=who, attribute="INT", skill=skill, modifier=0, dc=10,
            stakes="Notice it", public=True, creature_scope=scope, **kw)
        for who, scope in (("e", "distance vision"), ("f", "excellent hearing")):
            self.assertEqual(self.dm("character_check", [2, 15], **check(who, scope))["selected"], 15)
            self.no("does not cover this skill", self.dm, "character_check", [2, 15], **check(who, scope, "Athletics"))
        look = lambda light, metres: self.dm("character_check", [10], actor="o", attribute="INT", skill="Investigation", modifier=0, dc=10, stakes="Look",
                                             public=True, sight="other", surroundings={"lighting": dict(light=light, distance_m=metres, penalty=4)})["bonus"]
        self.assertEqual(look("ordinary_darkness", 30) - look("ordinary_darkness", 31), 4)
        self.assertEqual(look("ordinary_dim", 30) - look("magical_darkness", 30), 4)

    def test_passage_costs_and_roots(self):
        self.spawn("r", "creature.rat"); self.spawn("w", "creature.wraith"); self.spawn("st", "creature.stone_elemental"); self.spawn("t", "creature.thorn_maw")
        self.fight("r", "pc")
        self.assertEqual(self.move("r", 6, passage=dict(through="a rat-sized opening", meters=2))["passed"], "a rat-sized opening")
        self.stop("r")
        self.fight("w", "pc")
        wall = lambda m, clear=True: dict(through="a thin nonwarded wall", meters=m, clear_end=clear)
        self.no("cannot end inside", self.move, "w", 4, "flight", passage=wall(4, False))
        self.no("integer outside", self.move, "w", 12, "flight", passage=wall(1))
        self.assertEqual(self.move("w", 10, "flight", passage=wall(2))["spent_m"], 12)
        self.stop("w")
        self.fight("st", "pc")
        self.no("passes only through", self.move, "st", 4, passage=dict(through="intact stone", meters=4))
        self.assertEqual(self.move("st", 4, passage=dict(through="loose gravel", meters=4))["spent_m"], 8)
        self.no("no action available", self.hit, "st", "pc", [20])
        self.stop("st")
        self.fight("t", "pc")
        self.no("declare whether the thorn maw", self.move, "t", 1)
        self.no("cannot pursue", self.move, "t", 1, roots="beyond")
        self.move("t", 1, roots="within_range")
        self.no("no authored passage", self.move, "t", 1, roots="uprooted", passage=dict(through="loose gravel", meters=1))

    def test_carrying(self):
        self.spawn("mule", "creature.mule"); self.spawn("horse", "creature.horse"); self.spawn("eagle", "creature.giant_eagle")
        view = lambda who: c.derived(self.db, c.load(self.db, who))["carry_kg"]
        self.assertEqual((view("mule"), view("horse"), view("eagle")), (100, 70, 70))        # an authored figure, then the STR formula
        self.fight("eagle", "pc")
        self.no("carries only a creature it is grappling", self.move, "eagle", 5, "flight", carrying=dict(target="pc", weight_kg=50))
        self.op(dict(op="maneuver", name="grapple", actor="eagle", target="pc", public=True, outcome="restrained", opposition=dict(
            binary="threshold", attacker=dict(attribute="STR", skill="Athletics", modifier=0),
            defender=dict(attribute="AGI", skill="Acrobatics", modifier=0))), [20, 1])
        self.no("too heavy", self.move, "eagle", 5, "flight", carrying=dict(target="pc", weight_kg=71))
        self.assertEqual(self.move("eagle", 5, "flight", carrying=dict(target="pc", weight_kg=50))["carried"], "pc")

    def test_a_called_strike_finds_the_turtles_head(self):
        self.spawn("t", "creature.world_turtle")
        shell = self.hit("pc", "t", [20] + [4] * 2, maneuver="called", harm=PLAIN)
        head = self.hit("pc", "t", [20] + [4] * 2, maneuver="called", harm=PLAIN, exposed=True)
        raw = 8 + c.load(self.db, "pc")["stats"]["STR"]
        self.assertEqual((shell["damage"], head["damage"]), (max(0, raw - 8), raw - 2))
        self.no("a called strike", self.hit, "pc", "t", [20], exposed=True)
        self.spawn("w", "creature.wolf")
        self.no("a called strike", self.hit, "pc", "w", [20], maneuver="called", exposed=True)

    def test_water_wears_paper_and_salt(self):
        for key in ("creature.paper_familiar", "creature.salt_horror"):
            who = key[9:]
            self.spawn(who, key)
            flood = lambda kind: self.op(dict(op="trauma", actor="pc", target=who, reason="Sustained flood", category="catastrophic environment", public=True,
                harm=dict(PLAIN, wound="structural"), components=[dict(type=kind, count=1, sides=6, flat=0, armor=False, traits=[])]), [2] + TRAIL)["damage"]
            self.assertEqual((flood("cold"), flood("water")), (2, 3), key)

    def test_the_moth_light_and_the_elemental_fire(self):
        self.spawn("l", "creature.lantern_moth"); self.spawn("f", "creature.flame_elemental")
        self.no("already in that state", self.act, "l", "light", lit=True)
        self.assertEqual(self.act("l", "light", lit=False)["radius_m"], 0)
        self.assertEqual(self.round_trip("dark").execute("SELECT channel FROM effect").fetchone()[0], cr.UNLIT)
        self.assertEqual(self.act("l", "light", lit=True)["radius_m"], 3)
        self.assertFalse(self.db.execute("SELECT 1 FROM effect").fetchone())
        self.assertEqual(self.act("f", "ignite", at="Dry hay", confirmed=self.needs("f", "ignite"))["ignited"], "Dry hay")

    def test_the_mercy_serpent_holds_venom_back_for_a_minute(self):
        self.spawn("s", "creature.mercy_serpent"); self.spawn("v", "creature.snake")
        call = dict(target="pc", distance_m=0, toxin="Snake venom", confirmed=self.needs("s", "soothe"))
        self.hit("v", "pc", [19, 4, 1], harm=PLAIN, rider_harm=PLAIN)
        venom, = c.load(self.db, "pc")["delayed"]
        out = self.act("s", "soothe", venom=venom["id"], **call)
        self.assertEqual((out["venom_due"], self.res("s")["mp"]), (venom["due"] + 60, 20))
        self.op(dict(op="advance", seconds=30))
        self.assertIsNone(k.state(self.db)["waiting"])
        self.op(dict(op="advance", seconds=60))
        self.assertTrue(k.state(self.db)["waiting"].startswith("venom/"))                    # held back, never cured
        hp = self.res("pc")["hp"]
        self.op(dict(op="answer", id=k.state(self.db)["waiting"], choice="settle"), [3] + TRAIL)
        self.assertEqual(hp - self.res("pc")["hp"], 3)
        self.act("s", "soothe", **call)                                                     # a poison only the DM tracks is timed
        self.no("already held back", self.act, "s", "soothe", **call)
        self.op(dict(op="advance", seconds=60))
        self.assertFalse(self.db.execute("SELECT 1 FROM effect").fetchone())

    def test_venom_held_back_in_battle_leaves_the_turn_order(self):
        self.spawn("s", "creature.mercy_serpent"); self.spawn("v", "creature.snake")
        self.fight("v", "s", "pc")
        self.hit("v", "pc", [19, 4, 1], harm=PLAIN, rider_harm=PLAIN)
        self.op(dict(op="end_turn", actor="v", public=True), TRAIL)
        venom, = c.load(self.db, "pc")["delayed"]
        hp = self.res("pc")["hp"]
        self.act("s", "soothe", target="pc", distance_m=0, toxin="Snake venom", confirmed=self.needs("s", "soothe"), venom=venom["id"])
        self.op(dict(op="end_turn", actor="s", public=True), TRAIL)
        self.assertEqual(self.res("pc")["hp"], hp)
        self.round_trip("held")

    def test_what_is_left_to_the_dm_is_stated_and_only_a4_stays_blocked(self):
        left = {}
        for key in sorted(cr.PROGRAMS):
            version, = self.db.execute("SELECT version FROM head WHERE id=?", ("creature." + key,)).fetchone()
            ref = {"id": "creature." + key, "version": version}
            left.update({key: set(p["blocked"].values()) for p in [cr.program(ref, cr.source(self.db, ref))] if p["blocked"]})
        self.assertEqual(left, {"shade_elemental": {"C-STATE"}})                            # DECISIONS.md A4: the player's to author
        self.spawn("g", "creature.giant_lizard"); self.spawn("h", "creature.horse")
        view = cr.dm_view(self.db, "g")
        self.assertEqual(view["facts"], ["cold exposure affects as ordinary ectotherm."])
        self.assertIn("Climbs rough stone", view["authored"])
        self.assertTrue(cr.dm_view(self.db, "h")["facts"])
        k.encode(view)
        with self.assertRaisesRegex(ValueError, "not a creature"): cr.dm_view(self.db, "pc")

    def test_a_player_cannot_declare_the_dm_operations(self):
        self.spawn("bat", "creature.giant_bat")
        for op in ("creature_sense", "see_through"):
            with self.assertRaisesRegex(ValueError, "DM adjudication required"):
                self.op(dict(op=op, actor="pc", reason="x", public=True))


if __name__ == "__main__":
    unittest.main()
