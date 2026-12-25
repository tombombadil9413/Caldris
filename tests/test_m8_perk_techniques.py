"""M8 section 5: the perk techniques and extended-work perks, on disposable synthetic saves.

Perks are placed with their whole prerequisite closure through the native validator; purchase is tested in test_m8_perks."""
import json
import unittest

import test_m82_limited_use as m82
import test_stream_a_rituals as tr
from test_m3 import DART, HARM, HYBRID, MEND
from test_m81_perk_tranche import W, perk
from engine import catalogue_map as cm, characters as c, encounter as e, equipment as eq, kernel as k, portable, techniques as tq

ZERO = dict.fromkeys(c.ATTRIBUTES, 0)
FIREBALL = {"id": "flame.fireball", "version": 1}
BLAST = dict(requirements=cm.SPELLS["flame.fireball"]["program"]["requirements"], distance_m=10)


class Base(m82.Base):
    def closure(self, *keys):
        out = []
        for key in keys:
            for p in c.record(self.db, perk(key), {"perk"})["prerequisites"]:
                out += [x for x in self.closure(p["id"]) if x not in out]
            out += [key] if key not in out else []
        return out

    def minima(self, perks):
        stats = {}
        for key in perks:
            for a, v in c.record(self.db, perk(key), {"perk"})["natural_minima"].items():
                stats[a] = max(stats.get(a, 0), v)
        return stats

    def duel(self, perks=(), foe_perks=(), gear=("longsword",), foe_gear=("longsword",), extra=(), stats=None, foe_stats=None, **kw):
        self.fresh()
        both = lambda w: self.held(w, "both" if "two-handed" in c.record(self.db, W(w), {"weapon"})["properties"] else "right")
        for who, keys, items, given in (("pc", perks, gear, stats), ("foe", foe_perks, foe_gear, foe_stats), *((x, (), (), None) for x in extra)):
            held = self.closure(*keys)
            self.person(who, stats=dict.fromkeys(c.ATTRIBUTES, 2) | self.minima(held) | (given or {}), perks=held,
                        gear=[g if isinstance(g, dict) else both(g) for g in items], **(kw if who == "pc" else {}))
            actor = self.worker(who)
            actor["resources"].update(c.derived(self.db, actor)["maxima"])
            e.save(self.db, who, actor)
        self.tx("start_battle", actor=None, actors=["pc", "foe", *extra], faces=[18, 2] + [1] * len(extra))

    def attack(self, who, target, faces, weapon="longsword", dm=False, **kw):
        a = dict(target=target, reason="Synthetic strike", weapon=W(weapon) if weapon else None, skill="Bladed Weapons", attribute="STR",
                 modifier=0, advantage=False, disadvantage=False, harm=HARM) | kw
        return self.dm("attack", list(faces) + [20] * 6, actor=who, public=True, **a) if dm else self.tx("attack", actor=who, faces=list(faces) + [20] * 6, **a)

    def res(self, who="pc"):
        return self.worker(who)["resources"]

    def last(self):
        return json.loads(self.db.execute("select result from dice order by rowid desc limit 1").fetchone()[0])

    def check(self, who="pc", skill="Athletics", attribute="STR", faces=(10,), **kw):
        return self.dm("character_check", faces, actor=who, attribute=attribute, skill=skill, modifier=0, dc=kw.pop("dc", 10),
                       stakes="Synthetic", public=True, **kw)

    def claim(self, key, **kw):
        purpose = next(iter(cm.PERKS[key]["checks"]))
        return [dict(source=perk(key), purpose=purpose, **kw)]

    def round_trip(self):
        n = len(list(self.root.glob("t*.zip")))
        portable.export(self.db, self.root / f"t{n}.zip")
        portable.restore(self.root / f"t{n}.zip", self.root / f"t{n}")

    def bonus(self):
        roll = next(r["result"] for r in self.last() if "dc" in r.get("result", {}))
        return roll["total"] - roll["selected"]

    def dc(self):
        return next(r["result"]["dc"] for r in self.last() if "dc" in r.get("result", {}))

    def sides(self, attacker=0, defender=0):
        side = lambda n: dict(attribute="STR", skill="Athletics", modifier=n)
        return dict(binary="threshold", attacker=side(attacker), defender=side(defender))


class Defense(Base):
    def test_evasive_reflexes_pays_with_its_own_reaction(self):
        "perk.agi.evasive_reflexes"
        self.duel(foe_perks=["perk.agi.evasive_reflexes"])
        self.attack("pc", "foe", [2, 2], reaction="dodge")
        e.turn_available(self.db, "foe", True)              # the ordinary one is still free
        self.assertEqual(self.uses()[0][1], "perk.agi.evasive_reflexes")
        self.assertEqual(self.res("foe")["sp"], c.derived(self.db, self.worker("foe"))["maxima"]["sp"] - 2)

    def test_perfect_evasion_reuses_the_dice(self):
        "perk.agi.perfect_evasion"
        self.duel(foe_perks=["perk.agi.perfect_evasion"])
        self.attack("pc", "foe", [2, 2], reaction="dodge")
        base = self.dc()
        for roll_over, avoided in ((0, True), (4, False)):
            self.duel(foe_perks=["perk.agi.perfect_evasion"], stats={"STR": 7})
            sp, hp = self.res("foe")["sp"], self.res("foe")["hp"]
            face = base - 7 + roll_over
            out = self.attack("pc", "foe", [face, face, 3], reaction="dodge", perfect_evasion=True)
            self.assertEqual(out["hit"], not avoided)
            self.assertEqual(self.dc(), base + 4)
            self.assertEqual(self.res("foe")["sp"], sp - 5)
            self.assertEqual(self.res("foe")["hp"] < hp, not avoided)
        self.duel(foe_perks=["perk.agi.perfect_evasion"])
        sp = self.res("foe")["sp"]
        self.attack("pc", "foe", [2, 2], reaction="dodge", perfect_evasion=True)       # the Dodge alone was enough
        self.assertEqual(self.res("foe")["sp"], sp - 2)
        self.duel(foe_perks=["perk.agi.perfect_evasion"])
        self.refused("follows a Dodge", self.attack, "pc", "foe", [9], reaction="parry", perfect_evasion=True)

    def riposte(self, face, **kw):
        counter = dict(harm=HARM, weapon=W("longsword"), skill="Bladed Weapons", attribute="STR", modifier=0, advantage=False, disadvantage=False)
        return self.attack("pc", "foe", [face, 19, 5], reaction="parry", riposte=counter | kw)

    def test_riposte_only_when_the_parry_bonus_made_the_miss(self):
        "perk.agi.riposte"
        self.duel(foe_perks=["perk.agi.riposte"])
        self.attack("pc", "foe", [2], reaction="parry")
        edge = self.dc() - 2                                                       # the die that just meets the parried defense
        for face, expected in ((edge - 1, True), (edge - 4, False)):
            self.duel(foe_perks=["perk.agi.riposte"])
            hp, sp = self.res()["hp"], self.res("foe")["sp"]
            out = self.riposte(face)
            self.assertFalse(out["hit"])
            self.assertEqual("riposte" in out, expected)
            self.assertEqual(self.res("foe")["sp"], sp - (4 if expected else 2))
            self.assertEqual(self.res()["hp"] < hp, expected)
        self.duel(foe_perks=["perk.agi.riposte"])
        self.refused("held item required", self.riposte, edge - 1, weapon=W("dagger"))         # proved legal before any die

    def test_shield_fortress_and_living_fortress_reduce_after_dr(self):
        "perk.str.shield_fortress"; "perk.vit.living_fortress"
        shield = dict(entry={"id": "shield.round", "version": 1}, location="left", count=1)
        ids = [r[0] for r in self.db.execute("select id from content where kind='shield' and id not like 'fixture%'")]
        shield["entry"]["id"] = ids[0]
        def taken(foe_perks, **kw):
            self.duel(foe_perks=foe_perks, foe_gear=[shield], stats={"STR": 7})
            hp = self.res("foe")["hp"]
            self.attack("pc", "foe", [19, 8], **kw)
            return hp - self.res("foe")["hp"]
        block = dict(reaction="shield_block", defending_item=shield["entry"])
        plain = ["perk.str.shield_ram"]
        self.assertEqual(taken(plain, **block) - taken(["perk.str.shield_fortress"], **block), 2)
        self.assertEqual(taken(plain), taken(["perk.str.shield_fortress"]))            # only on a Block
        self.assertEqual(taken([]) - taken(["perk.vit.living_fortress"]), 3)

    def test_guardian_raises_defense_and_last_bastion_takes_the_attack(self):
        "perk.vit_cha.guardian"; "perk.vit_cha.last_bastion"
        spec = dict(protector="ally", adjacent=True, willing=True)
        def scene(key):
            self.duel(extra=("ally",))
            held = self.closure(key)
            self.person("ally", stats=dict.fromkeys(c.ATTRIBUTES, 2) | self.minima(held), perks=held)
            self.heal("ally")
        scene("perk.vit_cha.guardian")
        self.attack("pc", "foe", [2])
        base = self.dc()
        scene("perk.vit_cha.guardian")
        sp = self.res("ally")["sp"]
        self.attack("pc", "foe", [2], guardian=spec)
        self.assertEqual((self.dc(), self.res("ally")["sp"]), (base + 2, sp - 2))
        self.refused("technique not held|reaction|acted|active", self.attack, "pc", "foe", [2], guardian=spec | dict(take_place=True, harm=HARM))
        scene("perk.vit_cha.last_bastion")
        hp, mine = self.res("foe")["hp"], self.res("ally")["hp"]
        out = self.attack("pc", "foe", [19, 5], guardian=spec | dict(take_place=True, harm=HARM))
        self.assertEqual((out["protector"], self.res("foe")["hp"]), ("ally", hp))
        self.assertLess(self.res("ally")["hp"], mine)

    def heal(self, who):
        actor = self.worker(who)
        actor["resources"].update(c.derived(self.db, actor)["maxima"])
        e.save(self.db, who, actor)


class Spells(Base):
    def fresh(self):
        super().fresh()
        from test_m3 import ROOT, content, fixture_records
        from engine import author, spells
        spells.import_dm(self.db, ROOT / "dm/Caldris-v0.2.zip")
        known = {r[0] for r in self.db.execute("select id from content")}
        author.author_import(self.db, [r for r in fixture_records() if r["id"] not in known])

    def bolt(self, faces, spell=HYBRID, **kw):
        d = c.record(self.db, spell, {"spell"})
        return self.tx("cast", target="foe", spell=spell, distance_m=5, requirements=(d.get("program") or cm.SPELLS[spell["id"]]["program"])["requirements"],
                       vitality=False, harm=HARM, faces=list(faces) + [20] * 6, **kw)

    def mage(self, foe=(), perks=(), **kw):
        self.duel(perks=perks, foe_perks=foe, spells=[MEND, DART, HYBRID], stats={"INT": 5, "SPI": 5}, **kw)

    def test_dodge_mana_and_spellstep_answer_a_physical_defense_spell(self):
        "perk.agi_spi.arcane_duelist"; "perk.agi_spi.spellstep"
        self.mage(["perk.agi_spi.spellstep"])
        before = self.res("foe")
        out = self.bolt([19, 1], dodge=True, dodge_mana=True, spellstep_m=3)
        self.assertEqual((out["applied"], out["defense"]), (False, {"reaction": "dodge", "stepped_m": 3}))   # disadvantage kept the 1
        self.assertEqual((self.res("foe")["sp"], self.res("foe")["mp"]), (before["sp"], before["mp"] - 1))
        self.mage(["perk.agi_spi.arcane_duelist"])
        self.refused("not held|missing|Spellstep", self.bolt, [19, 1], dodge=True, spellstep_m=3)
        self.mage()
        self.assertEqual(self.bolt([19, 1], dodge=True)["defense"], {"reaction": "dodge"})                # an ordinary Dodge: 2 SP, no perk

    def test_spiritual_ward_raises_magical_resistance_for_its_price(self):
        "perk.spi.spiritual_ward"; "perk.spi.spiritual_anchor"
        self.mage(["perk.spi.spiritual_ward"])
        self.refused("magical resistance alone", self.bolt, [10], spiritual_ward=True)
        for key, cost in (("perk.spi.spiritual_ward", 2), ("perk.spi.spiritual_anchor", 1)):
            self.mage([key])
            other = self.worker("foe"); sp = other["resources"]["sp"]
            guard = tq.spell_defense(self.db, "foe", other, {"spiritual_ward": True}, "magical")
            self.assertEqual((guard["resistance"], other["resources"]["sp"]), (3, sp - cost))

    def test_overcast_scales_the_rolled_magnitude_and_the_discounted_cost(self):
        "perk.spi.overcast"; "perk.spi.greater_overcast"; "perk.spi.extreme_overcast"
        base = None
        for key, name, halves in ((None, None, 2), ("perk.spi.overcast", "enhanced", 3), ("perk.spi.greater_overcast", "greater", 4),
                                  ("perk.spi.extreme_overcast", "extreme", 6)):
            self.duel(
                perks=[key or "perk.spi.extreme_overcast"], spells=[FIREBALL], stats={"SPI": 7, "INT": 7}, affinities=["Flame"])
            entry = c.record(self.db, FIREBALL, {"spell"})
            plan = e.spell_plan(self.db, dict(BLAST, overcast=name) if name else BLAST, self.worker(), FIREBALL, entry)
            if not key:
                base = plan["cost"]
                continue
            self.assertEqual((plan["scale"], e.scaled(11, plan)), (halves, 11 * halves // 2))
            self.assertEqual(plan["cost"], -(-base * halves // 2))
        self.duel(perks=["perk.spi.overcast"], spells=[FIREBALL], stats={"SPI": 7, "INT": 7}, affinities=["Flame"])
        with self.assertRaisesRegex(ValueError, "Overcast perk missing"):
            e.spell_plan(self.db, dict(BLAST, overcast="greater"), self.worker(), FIREBALL, c.record(self.db, FIREBALL, {"spell"}))
        lance = {"id": "arcane.force_lance", "version": 1}
        dealt = []
        for scale in ({}, {"overcast": "enhanced"}):                                    # through a real cast: 2d6+7, then half as much again
            self.duel(perks=["perk.spi.overcast"], spells=[lance], stats={"SPI": 7, "INT": 7}, affinities=["Arcane"], foe_stats={"VIT": 7})
            hp, mp = self.res("foe")["hp"], self.res()["mp"]
            self.tx("cast", target="foe", spell=lance, distance_m=10, requirements=cm.SPELLS[lance["id"]]["program"].get("requirements", []),
                    vitality=False, harm=HARM, faces=[15, 1, 2] + [20] * 6, **scale)
            dealt.append((hp - self.res("foe")["hp"], mp - self.res()["mp"]))
        self.assertEqual(dealt[0][0], 10)
        self.assertEqual(dealt[1], (15, -(-dealt[0][1] * 3 // 2)))
        self.duel(perks=["perk.spi.overcast"], spells=[FIREBALL], stats={"SPI": 7, "INT": 7}, affinities=["Flame"])
        with self.assertRaisesRegex(ValueError, "only Extreme Overcast"):
            e.spell_plan(self.db, dict(BLAST, overcast="enhanced", overcast_control=dict(dc=12, reason="Wild")), self.worker(), FIREBALL,
                         c.record(self.db, FIREBALL, {"spell"}))

    def test_spellblade_and_battle_conduit(self):
        "perk.str_spi.spellblade"; "perk.str_spi.battle_conduit"
        self.duel(perks=["perk.str_spi.battle_conduit"], affinities=["Arcane"])
        hp = self.res("foe")["hp"]; self.attack("pc", "foe", [15, 4]); plain = hp - self.res("foe")["hp"]
        self.duel(perks=["perk.str_spi.battle_conduit"], affinities=["Arcane"])
        hp, mp = self.res("foe")["hp"], self.res()["mp"]
        out = self.attack("pc", "foe", [15, 4, 5], spellblade=True)
        self.assertEqual((hp - self.res("foe")["hp"] - plain, self.res()["mp"], out["conduit"]), (5, mp - 2, 2))
        self.assertEqual(tq.use_aid(self.db, "pc", "aid:conduit:round"), 2)
        self.duel(perks=["perk.str_spi.spellblade"], affinities=["Frost"], spells=[])
        self.refused("Arcane affinity", self.attack, "pc", "foe", [15, 4, 5], spellblade=True)


class Offense(Base):
    def test_peerless_precision(self):
        "perk.agi.peerless_precision"
        harm = HARM | dict(dr=5)
        def strike(**kw):
            self.duel(perks=["perk.agi.peerless_precision"], gear=("dagger",))
            hp, sp = self.res("foe")["hp"], self.res()["sp"]
            self.attack("pc", "foe", [18, 4], weapon="dagger", attribute="AGI", harm=harm, maneuver="called", **kw)
            return hp - self.res("foe")["hp"], sp - self.res()["sp"], self.bonus()
        plain, better = strike(), strike(peerless=True)
        self.assertEqual(tuple(b - a for a, b in zip(plain, better)), (3, 2, 2))
        self.duel(perks=["perk.agi.peerless_precision"])
        self.refused("finesse or ranged Called", self.attack, "pc", "foe", [18, 4], maneuver="called", peerless=True)

    def charge(self, perks, extra=(), faces=(18, 4), **spec):
        self.duel(perks=perks, extra=extra)
        self.tx("move", meters=6)
        return self.attack("pc", "foe", faces, driving_charge=dict(approach_m=5, **spec))

    def test_driving_charge_line_and_warlord(self):
        "perk.str.driving_charge"; "perk.str.linebreaker"; "perk.str.unstoppable_force"; "perk.str_cha.warlord"; "perk.str_cha.vanguard_captain"
        self.duel(perks=["perk.str.driving_charge"])
        hp = self.res("foe")["hp"]; self.attack("pc", "foe", [18, 4]); plain = hp - self.res("foe")["hp"]
        self.duel(perks=["perk.str.driving_charge"])
        self.refused("5 m of straight movement", self.attack, "pc", "foe", [18, 4], driving_charge=dict(approach_m=5))
        shove = dict(outcome="displaced", opposition=self.sides(5))
        full = dict(faces=(18, 4, 20, 1))
        out = self.charge(["perk.str.driving_charge"], **full, shove=shove)
        self.assertEqual(self.worker("foe")["resources"]["hp"], c.derived(self.db, self.worker("foe"))["maxima"]["hp"] - plain - 2)
        self.assertTrue(out["driving_charge"]["applied"]); self.assertNotIn("may_follow_m", out["driving_charge"])
        self.assertEqual(self.charge(["perk.str.linebreaker"], **full, shove=shove)["driving_charge"]["may_follow_m"], 3)
        out = self.charge(["perk.str.unstoppable_force"], extra=("a", "b"), faces=(18, 4, 20, 1, 20, 1, 20, 1), shove=shove,
                          others=[dict(shove, target="a"), dict(shove, target="b")])
        self.assertTrue(all(x["applied"] for x in out["driving_charge"]["others"].values()))
        ally = lambda who: dict(target=who, distance_m=5, willing=True, sees=True)
        for key, allies, fine in (("perk.str_cha.warlord", ("a",), True), ("perk.str_cha.warlord", ("a", "b"), False), ("perk.str_cha.vanguard_captain", ("a", "b"), True)):
            self.duel(perks=[key], extra=("a", "b"))
            args = dict(name="shove", target="foe", warlord=dict(allies=[ally(x) for x in allies]), faces=(20, 1), **shove)
            if not fine:
                self.refused("too many allies", self.tx, "maneuver", **args)
                continue
            sp = self.res()["sp"]
            self.assertEqual(self.tx("maneuver", **args)["warlord"]["bonus"], 2)
            self.assertEqual(self.db.execute("select count(*) from effect where channel='aid:warlord:foe'").fetchone()[0], len(allies))
            self.round_trip()
        self.assertEqual(tq.attack_aid(self.db, "a", "foe", True, True), 2)
        self.assertEqual(tq.attack_aid(self.db, "a", "foe", True, True), 0)                                  # one attack

    def test_shield_bash_arm_and_ram(self):
        "perk.str.shield_arm"; "perk.str.shield_ram"
        key = self.db.execute("select id from content where kind='shield' and id not like 'fixture%'").fetchone()[0]
        shield = dict(entry={"id": key, "version": 1}, location="left", count=1)
        blow = dict(target="foe", reason="Bash", modifier=0, advantage=False, disadvantage=False, harm=HARM)
        for perks, cost in (((), 2), (("perk.str.shield_arm",), 1)):
            self.duel(perks=perks, gear=[shield])
            sp, hp = self.res()["sp"], self.res("foe")["hp"]
            self.assertTrue(self.tx("maneuver", name="shield_bash", attack=blow, faces=[19, 3] + [20] * 6)["hit"])
            self.assertEqual((sp - self.res()["sp"], hp - self.res("foe")["hp"]), (cost, 3 + self.worker()["stats"]["STR"]))
        ram = dict(outcome="displaced", opposition=self.sides(5))
        self.ready("pc")
        self.refused("technique not held", self.tx, "maneuver", name="shield_bash", attack=blow, ram=ram)
        self.duel(perks=["perk.str.shield_ram"], gear=[shield])
        sp = self.res()["sp"]
        self.assertTrue(self.tx("maneuver", name="shield_bash", attack=blow, ram=ram, faces=[19, 3, 20, 1] + [20] * 6)["ram"]["applied"])
        self.assertEqual(sp - self.res()["sp"], 2)
        self.duel()
        self.refused("held shield", self.tx, "maneuver", name="shield_bash", attack=blow)
        totals = []
        for perks in ((), ("perk.str.shield_arm",)):                                # Shield Arm also resists displacement
            self.duel(foe_perks=perks, foe_gear=[shield], foe_stats={"STR": 2})
            self.tx("maneuver", name="shove", target="foe", outcome="displaced", opposition=self.sides(), faces=[1, 20])
            totals.append(self.last()[1]["result"]["total"] if "result" in self.last()[1] else self.last()[1]["total"])
        self.assertEqual(totals[1] - totals[0], 2)

    def test_crushing_hold_and_master_of_the_clinch(self):
        "perk.str.crushing_hold"; "perk.str.master_of_the_clinch"
        self.duel(perks=["perk.str.master_of_the_clinch"], gear=(), foe_gear=("dagger",))
        crush = dict(name="crush", target="foe", opposition=self.sides(5), harm=HARM)
        self.refused("maintain a grapple", self.tx, "maneuver", **crush)
        out = self.tx("maneuver", name="grapple", target="foe", outcome="restrained", opposition=self.sides(5), clinch=dict(limb="right arm"), faces=[20, 1])
        self.assertEqual(out["clinch"], {"held_limb": "right arm"})
        self.round_trip()
        self.until("foe")
        self.refused("that arm is held", self.attack, "foe", "pc", [10], weapon="dagger", attribute="AGI")
        self.ready("pc")
        hp, sp = self.res("foe")["hp"], self.res()["sp"]
        self.assertEqual(self.tx("maneuver", **crush, faces=[20, 1, 4] + [20] * 6)["applied"], True)
        self.assertEqual((hp - self.res("foe")["hp"], sp - self.res()["sp"]), (4 + 7, 2))
        row = self.db.execute("select * from condition_instance where cause='grapple'").fetchone()
        from engine import adjudication
        adjudication.remove_condition(self.db, row)
        self.assertEqual(self.db.execute("select count(*) from effect where channel like 'limb:%'").fetchone()[0], 0)

    def test_grips(self):
        "perk.str.titans_grip"; "perk.str_agi.weaponmaster"; "perk.str_agi.adaptive_blade"
        greatsword = dict(entry=W("greatsword"), location="right", count=1)
        self.fresh()
        with self.assertRaisesRegex(ValueError, "two hands required"):
            self.person("pc", stats={"STR": 7}, gear=[greatsword])
        held = self.closure("perk.str.titans_grip")
        self.person("pc", stats=self.minima(held), perks=held, gear=[greatsword, dict(entry=W("shortsword"), location="left", count=1)])
        with self.assertRaisesRegex(ValueError, "light weapon"):
            self.person("pc", stats=self.minima(held), perks=held, gear=[greatsword, dict(entry=W("longsword"), location="left", count=1)])
        def modifier(perks, hand):
            self.duel(perks=perks, gear=[self.held("longsword", hand)], stats={"STR": 5, "AGI": 5})
            self.attack("pc", "foe", [10, 4])
            return self.bonus()
        two = ["perk.str_agi.weaponmaster"]
        self.assertEqual(modifier(two, "both") - modifier([], "both"), 1)
        self.assertEqual(modifier(two, "right") - modifier([], "right"), 0)
        dcs = []
        for perks in ([], two):
            self.duel(foe_perks=perks, foe_stats={"STR": 5, "AGI": 5})
            self.attack("pc", "foe", [2], reaction="parry", defending_item=W("longsword"))
            dcs.append(self.dc())
        self.assertEqual(dcs[1] - dcs[0], 1)
        self.duel(perks=["perk.str_agi.adaptive_blade"])
        self.assertEqual(self.attack("pc", "foe", [18, 4], regrip="both")["grip"], "both")
        self.assertEqual(eq.where(self.worker()["gear"][-1]), "both")
        self.until("foe")
        sp = self.res()["sp"]
        self.attack("foe", "pc", [2], reaction="parry", defending_item=W("longsword"))
        self.assertEqual(sp - self.res()["sp"], 1)


class Movement(Base):
    def test_acrobatic_recovery_stands_free_once_a_turn(self):
        "perk.agi.acrobatic_recovery"
        from engine import adjudication
        for perks, acted in (((), 1), (("perk.agi.acrobatic_recovery",), 0)):
            self.duel(perks=perks)
            adjudication.condition(self.db, "pc", "foe", "prone", "shove", None)
            self.tx("release_condition", target="pc", condition="prone", source="foe", route="recover", reason="Stand up")
            self.assertEqual(self.db.execute("select acted from combatant where actor='pc'").fetchone()[0], acted)

    def test_iron_advance_and_marathoner(self):
        "perk.str_vit.iron_advance"; "perk.vit.marathoner"
        mud = dict(kind="mud", extra_m=4)
        moved = lambda: self.db.execute("select moved from combatant where actor='pc'").fetchone()[0]
        self.duel(perks=["perk.str_vit.iron_advance"])
        self.tx("move", meters=4, footing=mud)
        self.assertEqual(moved(), 8)
        self.duel(perks=["perk.str_vit.iron_advance"])
        sp = self.res()["sp"]
        self.tx("move", meters=4, footing=mud, iron_advance=True)
        self.assertEqual((moved(), sp - self.res()["sp"]), (4, 2))
        self.assertEqual(e.protection(self.db, "pc", "aid:footing"), 2)
        self.round_trip()
        self.tx("end_turn")
        self.assertEqual(e.protection(self.db, "pc", "aid:footing"), 0)
        self.duel(perks=["perk.vit.marathoner"])
        sp = self.res()["sp"]
        self.tx("maneuver", name="sprint")
        self.assertEqual(self.res()["sp"], sp)
        self.assertEqual(c.perk_effects(self.db, self.worker())["sp_rest_seconds"][-1], 60)

    def test_steady_march_keeps_pace_when_loaded(self):
        "perk.vit.steady_march"
        paces = []
        for perks in ((), ("perk.vit.steady_march",)):
            self.duel(perks=perks, stats={"VIT": 5})
            actor = self.worker()
            actor["carried_g"] = int(c.derived(self.db, actor)["carry_kg"] * 1000 * 0.9)
            paces.append((eq.movement(self.db, actor, 10), eq.movement(self.db, actor, 20)))
        self.assertEqual((paces[1][0] - paces[0][0], paces[1][1] - paces[0][1]), (2, 0))

    def test_vanishing_act_and_phantom_step(self):
        "perk.agi.vanishing_act"; "perk.agi.phantom_step"
        act = dict(cover="A pillar", modifier=0, dc=10)
        self.duel(perks=["perk.agi.phantom_step"])
        sp = self.res()["sp"]
        self.assertEqual({x: v for x, v in self.tx("vanish", **act, step_m=5, faces=[20]).items() if x in ("hidden", "stepped_m")}, {"hidden": True, "stepped_m": 5})
        self.assertEqual((sp - self.res()["sp"], self.db.execute("select acted from combatant where actor='pc'").fetchone()[0]), (2, 0))
        self.refused("already used", self.tx, "vanish", **act, faces=[20])
        self.duel(perks=["perk.agi.vanishing_act"])
        self.refused("integer|range|invalid|between|must", self.tx, "vanish", **act, step_m=5, faces=[20])

    def test_ghostwalk_and_pain_tolerance_reduce_stated_penalties(self):
        "perk.agi.ghostwalk"; "perk.vit.pain_tolerance"
        totals = {}
        for key in (None, "perk.agi.ghostwalk", "perk.vit.pain_tolerance"):
            self.duel(perks=[key] if key else [], stats={"AGI": 7, "VIT": 5})
            for pace in ("normal", "running"):
                self.check(skill="Stealth", attribute="AGI", surroundings=dict(pace=dict(pace=pace, penalty=3)))
                totals[key, pace] = self.last()["total"]
            actor = self.worker(); actor["injuries"] = [1]
            totals[key, "pain"] = tq.scene_penalties(self.db, actor, dict(skill="Athletics", surroundings=dict(injury_pain=3)))[0]
        self.assertEqual(totals["perk.agi.ghostwalk", "normal"] - totals[None, "normal"], 3)
        self.assertEqual(totals["perk.agi.ghostwalk", "running"], totals[None, "running"])
        self.assertEqual((totals[None, "pain"], totals["perk.vit.pain_tolerance", "pain"]), (-3, -1))


class Allies(Base):
    def test_commanding_voice_born_leader_and_rally(self):
        "perk.cha.commanding_voice"; "perk.cha.born_leader"; "perk.cha.rally"
        ally = lambda who, toward="attack", distance=10: dict(target=who, distance_m=distance, willing=True, understands=True, toward=toward)
        self.duel(perks=["perk.cha.commanding_voice"], extra=("a", "b"))
        self.refused("too many allies", self.tx, "command_allies", allies=[ally("a"), ally("b")], task="Hold")
        sp = self.res()["sp"]
        out = self.tx("command_allies", allies=[ally("a", "check")], task="Lift the gate")
        self.assertEqual(sp - self.res()["sp"], 2)
        self.round_trip()
        self.check("a"); plain = self.last()["total"]
        self.check("a", aids=[out["aids"]["a"]])
        self.assertEqual(self.last()["total"], plain + 2)
        with self.assertRaisesRegex(ValueError, "no such aid"):
            self.check("a", aids=[out["aids"]["a"]])
        self.duel(perks=["perk.cha.born_leader"], extra=("a", "b"))
        self.tx("command_allies", allies=[ally("a", distance=20), ally("b", distance=20)], task="Strike")
        self.until("a"); self.tx("end_turn", actor="a")
        self.assertEqual([r[0] for r in self.db.execute("select target from effect where channel like 'aid:command%'")], ["b"])   # its turn ended
        self.duel(perks=["perk.cha.rally"], extra=("a", "b"))
        fear = lambda who: dict(target=who, distance_m=5, willing=True, understands=True, fear="A dragon's roar", attribute="SPI", skill="Spiritual Attunement", modifier=0, dc=10)
        sp = self.res()["sp"]
        self.assertEqual(self.dm("rally", [20, 1], actor="pc", allies=[fear("a"), fear("b")], reason="Courage", public=True)["freed"], {"a": True, "b": False})
        self.assertEqual(sp - self.res()["sp"], 3)

    def test_sanctified_endurance_rerolls_a_failed_resistance_once(self):
        "perk.vit_spi.sanctified_endurance"
        self.duel(perks=["perk.vit_spi.sanctified_endurance"])
        terms = dict(skill="Endurance", attribute="VIT", context="resistance", circumstances="A lingering curse", sanctified="curse", dc=15)
        sp = self.res()["sp"]
        out = self.check(faces=(2, 19), **terms)
        self.assertTrue(out["met_dc"] and out["rerolled"])
        self.assertEqual((sp - self.res()["sp"], set(self.last())), (3, {"first", "reroll"}))
        with self.assertRaisesRegex(ValueError, "already used"):
            self.check(faces=(2, 19), **terms)

    def test_trauma_specialist_and_fine_surgery(self):
        "perk.vit_int.trauma_specialist"; "perk.agi_int.fine_surgery"
        for key, extra in (("perk.vit_int.trauma_specialist", dict(trauma_specialist=True)), ("perk.agi_int.fine_surgery", dict(precise=True))):
            self.duel(perks=[key], stats={"STR": 7}, extra=("a",))
            other = self.worker("a"); other["resources"]["hp"] = 1; e.save(self.db, "a", other)
            self.attack("pc", "a", [19, 8]); self.next_round(("pc",)); self.ready("pc")
            if not self.db.execute("select 1 from survival where actor='a'").fetchone(): self.skipTest("no dying episode")
            sp = self.res()["sp"]
            self.tx("stabilize", target="a", dc=30, binary="threshold", faces=[2, 9], **extra)
            self.assertEqual(sp - self.res()["sp"], 1 if "trauma_specialist" in extra else 0)


class Work(Base):
    def test_undertakings_progress_at_the_perks_rate(self):
        "perk.str.laborers_strength"; "perk.int.archivist"; "perk.cha.whisper_network"; "perk.cha.trade_strategist"
        "perk.int_cha.institutional_architect"; "perk.agi_vit.survivalist"
        for key, kind, pct in (("perk.str.laborers_strength", "labor", 125), ("perk.int.archivist", "records", 150),
                               ("perk.cha.whisper_network", "rumors", 150), ("perk.cha.trade_strategist", "planning", 125),
                               ("perk.int_cha.institutional_architect", "reform", 150), ("perk.agi_vit.survivalist", "camp", 125)):
            with self.subTest(key):
                self.fresh()
                held = self.closure(key)
                self.person("pc", stats=self.minima(held), perks=held)
                args = dict(actor="pc", kind=kind, reason="Synthetic", public=True, **({"strength_limited": True} if kind == "labor" else {}))
                start = k.state(self.db)["seconds"]
                out = self.dm("undertake", task="t", seconds=600, work_seconds=3000, **args)
                self.assertEqual((out["worked"], out["complete"]), (600 * pct // 100, False))
                self.round_trip()
                self.assertTrue(self.dm("undertake", task="t", seconds=9999, **args)["complete"])
                self.assertEqual(k.state(self.db)["seconds"] - start, 3000 * 100 // pct)
                self.assertEqual(self.dm("undertake", task="u", seconds=100, work_seconds=1000, **(args | dict(kind="other") if kind != "labor" else args | dict(strength_limited=False)))["worked"], 100)

    def test_a_failed_closing_check_adds_scheduled_work(self):
        "perk.agi_int.fine_surgery"
        extra = []
        for perks in ([], ["perk.agi_int.fine_surgery"]):
            self.fresh()
            held = self.closure(*perks)
            self.person("pc", stats=ZERO | self.minima(held), perks=held)
            for face in range(2, 20):
                out = self.dm("undertake", [face], actor="pc", task=f"s{face}", kind="procedure", seconds=6000, work_seconds=6000, precise=True, reason="Synthetic", public=True,
                              check=dict(attribute="CHA", skill="Medicine", modifier=0, dc=18))
                if out["degree"] == "near success": break
            extra.append(out["extra_seconds"])
        self.assertEqual(extra, [600, 300])

    def test_preparations_and_once_only_claims(self):
        "perk.agi_cha.social_chameleon"; "perk.cha.master_of_masks"; "perk.cha.captive_audience"; "perk.int.forensic_reconstruction"
        "perk.cha.legendary_presence"; "perk.cha.second_offer"; "perk.cha.renowned_performer"
        for key, seconds, skill, once in (("perk.agi_cha.social_chameleon", 1800, "Deception", False), ("perk.cha.master_of_masks", 3600, "Deception", False),
                                          ("perk.cha.captive_audience", 60, "Performance", True), ("perk.int.forensic_reconstruction", 600, "Investigation", True)):
            with self.subTest(key):
                self.fresh()
                held = self.closure(key)
                self.person("pc", stats=self.minima(held), perks=held)
                claim = dict(trait_scopes=self.claim(key, subject="The hall"), skill=skill, attribute="CHA", faces=(7, 13))
                with self.assertRaisesRegex(ValueError, "not been prepared"): self.check(**claim)
                start = k.state(self.db)["seconds"]
                self.assertTrue(self.dm("prepare_perk", actor="pc", perk=perk(key), subject="The hall", reason="Synthetic", public=True)["prepared"])
                self.assertEqual(k.state(self.db)["seconds"] - start, seconds)
                self.round_trip()
                self.check(**claim)
                if once:
                    with self.assertRaisesRegex(ValueError, "already used"): self.check(**claim)
                else: self.check(**claim)
        for key in ("perk.cha.legendary_presence", "perk.cha.second_offer"):
            self.fresh()
            held = self.closure(key)
            self.person("pc", stats=self.minima(held), perks=held)
            claim = dict(trait_scopes=self.claim(key, subject="The duke"), skill="Persuasion", attribute="CHA")
            self.check(**claim)
            with self.assertRaisesRegex(ValueError, "already used"): self.check(**claim)
            self.check(**claim | dict(trait_scopes=self.claim(key, subject="The duchess")))
        self.fresh()
        held = self.closure("perk.cha.renowned_performer")
        self.person("pc", stats=self.minima(held), perks=held)
        ask = lambda who: dict(trait_scopes=self.claim("perk.cha.renowned_performer", subject="The feast", person=who), skill="Persuasion", attribute="CHA")
        self.check(skill="Performance", attribute="CHA", performance="The feast", faces=(1,), dc=30)
        with self.assertRaisesRegex(ValueError, "not been prepared"): self.check(**ask("Mara"))
        self.check(skill="Performance", attribute="CHA", performance="The feast", faces=(20,))
        self.check(**ask("Mara")); self.check(**ask("Joss"))
        with self.assertRaisesRegex(ValueError, "already used"): self.check(**ask("Mara"))
        self.dm("undertake", actor="pc", task="wait", kind="other", seconds=86400, work_seconds=86400, reason="Wait", public=True)
        with self.assertRaisesRegex(ValueError, "not been prepared"): self.check(**ask("Ana"))

    def test_legendary_presence_replaces_every_flat_charisma_bonus(self):
        "perk.cha.legendary_presence"
        flat = {key for key, p in cm.PERKS.items() if key.startswith("perk.cha.") and key != "perk.cha.legendary_presence" for s in p["checks"].values()
                if s["grant"] != "advantage" and s["amount"] and {"Persuasion", "Intimidation"} & set(s["skills"])}
        self.assertEqual(flat, set(cm.CHA_FLAT))

    def test_ritual_convener(self):
        "perk.spi_cha.ritual_convener"
        self.fresh()
        held = self.closure("perk.spi_cha.ritual_convener")
        self.person("pc", stats=self.minima(held), perks=held); self.person("foe")
        out = self.dm("prepare_perk", actor="pc", perk=perk("perk.spi_cha.ritual_convener"), subject="The rite", beneficiary=dict(target="foe", willing=True),
                      lasts_seconds=3600, reason="Synthetic", public=True)
        self.check("foe", skill="Spiritual Attunement", attribute="SPI"); plain = self.last()["total"]
        self.check("foe", skill="Spiritual Attunement", attribute="SPI", aids=[out["aid"]])
        self.assertEqual(self.last()["total"], plain + 1)

    def test_study_and_mundane_research(self):
        "perk.int.well_read"; "perk.int.polymath"; "perk.int.experimental_mind"; "perk.int.master_researcher"; "perk.int.revolutionary_mind"; "perk.int.perfect_understanding"
        for skill, expected in (("Lore", 100 * 125 // 100 * 120 // 100), ("Spellcraft", 125)):
            actor = dict(perks=[perk("perk.int.well_read"), perk("perk.int.polymath")])
            self.assertEqual(tq.study_units(self.db, actor, "study", skill, 100), expected)
            self.assertEqual(tq.study_units(self.db, actor, "practice", skill, 100), 100)
        self.fresh()
        held = self.closure("perk.int.revolutionary_mind")
        self.person("pc", stats=self.minima(held), perks=held)
        stage = lambda name, faces=(), **kw: self.dm("research", faces, actor="pc", project="p", stage=name, seconds=kw.pop("seconds", 0), reason="Synthetic", public=True, **kw)
        stage("concept", mundane=dict(topic="A better pump", skill="Lore", hours=4))
        out = stage("theory", [1], dc=60, binary="threshold", revolutionary=True)
        self.assertEqual(out["extra_seconds"], 4 * 3600 * 10 // 100)
        with self.assertRaisesRegex(ValueError, "one failed theory check"): stage("theory", [1], dc=60, binary="threshold", revolutionary=True)
        self.assertEqual(stage("theory", [1], dc=60, binary="threshold")["extra_seconds"], 4 * 3600 // 2)
        self.round_trip()

    def craft(self, perks, skill="Smithing", quality="fine", **kw):
        """One real project: the seconds it needs, then its first completion check."""
        import copy
        import test_m4 as m4
        from engine import author
        self.fresh()
        r = copy.deepcopy(k.lookup(self.db, "fixture.recipe"))
        r["data"]["outputs"] = [dict(entry=m4.ref("equipment"), count=1)]
        r["data"]["production"]["quality_limit"] = "masterwork"
        r["data"].update(skill=skill)
        r["version"] = 2
        author.author_import(self.db, [r])
        recipe = dict(id=r["id"], version=2)
        held = self.closure(*perks)
        self.person("pc", stats=self.minima(self.closure("perk.str_int.enginewright", "perk.int.master_of_methods")), perks=held, gear=[dict(entry=m4.ref("equipment"), count=1)])
        self.tx("learn_recipe", source="Synthetic instruction", recipe=recipe)
        self.tx("start_project", project="a", recipe=recipe, station="fixture.equipment", batch=1, quality=quality, **kw)
        required, start = self.worker()["projects"]["a"]["required"], k.state(self.db)["seconds"]
        self.tx("work_project", project="a", seconds=10 ** 6)
        elapsed = k.state(self.db)["seconds"] - start
        self.round_trip()
        self.tx("finish_project", project="a", faces=[10])
        roll = self.last()[0]
        return dict(required=required, elapsed=elapsed, dc=roll["terms"]["dc"], bonus=roll["terms"]["modifier"])

    def test_crafting_rates_methods_and_device_quality(self):
        "perk.int.efficient_craftsman"; "perk.str_int.master_artificer"; "perk.str_int.enginewright"; "perk.int.master_of_methods"
        fast, device, engine, methods = "perk.int.efficient_craftsman", "perk.str_int.master_artificer", "perk.str_int.enginewright", "perk.int.master_of_methods"
        up = lambda n, d, x: -(-x * n // d)
        plain, arts = self.craft([]), self.craft([], "Artifice")
        self.assertEqual(plain["elapsed"], plain["required"])
        self.assertEqual(self.craft([fast])["elapsed"], up(4, 5, plain["required"]))
        self.assertEqual(self.craft([device])["elapsed"], plain["elapsed"] if fast not in self.closure(device) else up(4, 5, plain["required"]))
        made, base = self.craft([device], "Artifice"), self.craft([x for x in self.closure(device) if x != device], "Artifice")
        self.assertEqual((made["elapsed"], made["bonus"] - base["bonus"]), (up(4, 5, base["elapsed"]), 2))
        without = [x for x in self.closure(engine) if x != engine]
        for quality, ease in (("standard", 0), ("fine", 2), ("superior", 2)):
            self.assertEqual(self.craft(without, "Artifice", quality)["dc"] - self.craft([engine], "Artifice", quality)["dc"], ease, quality)
        self.assertEqual(self.craft(without)["dc"], self.craft([engine])["dc"])                          # not a device
        without = [x for x in self.closure(methods) if x != methods]
        base, check, time = self.craft(without), self.craft([methods], method="check"), self.craft([methods], method="time")
        self.assertEqual((check["bonus"] - base["bonus"], check["required"]), (3, base["required"]))
        from engine.professions import methodical
        self.assertEqual((time["bonus"], time["required"]), (base["bonus"], methodical(base["required"])))
        self.assertLessEqual(time["required"], base["required"])
        with self.assertRaisesRegex(ValueError, "no such project method"): self.craft([], method="time")
        self.assertEqual((methodical(6000), methodical(6010)), (4500, 4560))                               # whole minutes, rounded up

    def test_living_relic_lightens_one_worn_enchantment(self):
        "perk.spi.living_relic"
        import test_m4 as m4
        band = lambda i: dict(lot=f"band{i}", entry=m4.ref("equipment"), location="wrists", count=1, enchants=[m4.ref("enchantment")])
        self.fresh()
        held = self.closure("perk.spi.living_relic")
        self.person("pc", stats=self.minima(held), perks=held, gear=[band(0), band(1)])
        load = lambda: c.derived(self.db, self.worker())["arcane_load"]
        before = load()
        self.assertEqual(self.tx("choose_relic", lot="band0", enchantment=m4.ref("enchantment"))["arcane_load"], before - 2)
        self.round_trip()
        self.tx("choose_relic", lot="band1", enchantment=m4.ref("enchantment"))
        self.assertEqual(load(), before - 2)                                                              # one at a time
        self.person("foe")
        self.tx("start_battle", actor=None, actors=["pc", "foe"], faces=[18, 2])
        self.refused("combat|encounter|battle|active", self.tx, "choose_relic", lot="band0", enchantment=m4.ref("enchantment"))
        self.person("foe", gear=[band(2)])
        self.assertRaisesRegex(ValueError, "technique not held", tq.ref_of, self.db, self.worker("foe"), "relic_load")


class Layout(Base):
    def test_an_m84_archive_keeps_its_exact_layout_and_opens(self):
        from zipfile import ZipFile
        self.fresh()
        portable.export(self.db, self.root / "now.zip")
        for name, build, dropped in (("old", portable.M84_BUILD, True), ("mixed", portable.M84_BUILD, False), ("short", portable.BUILD, True)):
            with ZipFile(self.root / "now.zip") as z:
                files = {n: z.read(n) for n in z.namelist()}
            manifest = json.loads(files.pop("manifest.json"))
            if dropped:
                for member in portable.M85_FILES | portable.M86_FILES: files.pop(member)
            digests = {n: portable.sha(b) for n, b in files.items()}
            manifest.update(build=build, digests=digests, runtime=portable.fingerprint(digests))
            with ZipFile(self.root / f"{name}.zip", "x") as z:
                for n, b in files.items(): z.writestr(n, b)
                z.writestr("manifest.json", k.encode(manifest))
        self.assertEqual(portable.restore(self.root / "old.zip", self.root / "old")["build"], portable.M84_BUILD)
        for name in ("mixed", "short"):
            with self.assertRaisesRegex(ValueError, "unexpected bundle layout"):
                portable.restore(self.root / f"{name}.zip", self.root / name)


class RitualWork(tr.Rituals):
    for _name in [n for n in dir(tr.Rituals) if n.startswith("test_")]:
        locals()[_name] = None

    def test_ritual_architect_shortens_the_casters_own_work(self):
        "perk.int_spi.ritual_architect"
        from unittest import mock
        self.druid(); self.make("ally")
        with mock.patch.object(c, "perk_effects", lambda db, actor: {"ritual_work_pct": [125]}):   # the caster's level cannot hold the perk
            start = self.now()
            self.assertEqual(self.begin("druid", tr.RECOVERY, "ally")["due_in"], 1440)
            portable.export(self.db, self.root / "r.zip"); portable.restore(self.root / "r.zip", self.root / "r")
            self.assertTrue(self.go("druid", 5000)["cast"]["applied"])
            self.assertEqual(self.now() - start, 1440)


if __name__ == "__main__":
    unittest.main()
