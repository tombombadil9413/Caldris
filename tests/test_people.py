"""People as opponents, loot, rewards and starting packages (DECISIONS.md, 2026-12-25)."""
import unittest
from pathlib import Path
from zipfile import ZipFile

import test_beta_activation
import test_m8_enchanting as f
import test_m8_facets as facets
from engine import catalogue_integration as ci, characters as c, creatures as cr, equipment as eq, kernel as k, people, portable
from test_m3 import Faces, HARM

ROOT = Path(__file__).resolve().parents[1]
ref = facets.ref


class People(f.Base):
    def setUp(self):
        super().setUp()
        people.import_people(self.db)
        self.person("pc", stats=dict(STR=3, AGI=2, VIT=3, INT=0, SPI=0, CHA=0), copper=100)

    def tx(self, op, faces=(), actor="pc", **kw):
        rev = k.state(self.db)["revision"]
        action = {key: v for key, v in dict(kw, op=op, **(dict(reason="Synthetic", public=True) if op == "attack" else dict(public=True) if op == "start_battle" else {})).items() if v is not None}
        if actor is not None: action["actor"] = actor
        return k.transact(self.db, dict(id=f"action-{rev}", expected_revision=rev, actions=[action]), Faces(faces), dm=True)["outcomes"][0]

    def spawn(self, key, who="x"):
        return self.tx("spawn_creature", actor=who, creature=ref("creature." + key), place=c.load(self.db, "pc")["place"], name="Someone")

    def down(self, who="x"):
        actor = c.load(self.db, who)
        actor["resources"]["hp"] = 0
        actor["life"] = "stable"
        self.db.execute("update actor set document=? where id=?", (k.encode(actor), who))
        self.db.commit()

    def test_every_person_is_a_valid_sheet_with_legal_gear(self):
        for n, (key, row) in enumerate(people.ROWS.items()):
            with self.subTest(person=key):
                self.spawn(key, f"x{n}")
                actor = c.load(self.db, f"x{n}")
                seen = c.derived(self.db, actor)
                self.assertEqual((seen["encumbrance"], seen["arcane_status"], actor["copper"]), ("unencumbered", "stable", row["copper"]))
                self.assertEqual(len(actor["gear"]), len(row["kit"]))
                self.assertEqual(actor["resources"]["hp"], row["resources"]["hp_override"] or 24 + 4 * row["attributes"]["VIT"])
                for g in actor["gear"]:
                    entry = k.lookup(self.db, g["entry"]["id"], g["entry"]["version"])
                    if entry["kind"] == "armor": self.assertLessEqual(entry["data"].get("min_str", entry["data"].get("profile", {}).get("minimum_strength", -9)) or -9, actor["stats"]["STR"])
                view = cr.dm_view(self.db, f"x{n}")
                self.assertTrue(view["attacks"] or view["spells"])
        portable.validate(self.db)

    def test_an_altered_row_is_refused(self):
        row = people.record("bandit")
        row["data"]["m6_source"] = row["data"]["m6_source"].replace('"reward_xp_reference":50', '"reward_xp_reference":51')
        from engine import author
        with self.assertRaisesRegex(ValueError, "unreviewed population source"): author.validate_record(row, set())

    def test_a_person_fights_with_its_own_weapon_and_uses_its_shield(self):
        self.spawn("town_guard")
        self.tx("start_battle", actor=None, actors=["x", "pc"], faces=[19, 2])
        arm = cr.dm_view(self.db, "x")["attacks"][0]
        out = self.tx("attack", actor="x", target="pc", weapon=arm["weapon"], skill=arm["skill"], attribute=arm["attribute"], modifier=0, advantage=False, disadvantage=False,
                      harm=HARM, faces=[18, 5])
        self.assertTrue(out)
        self.assertLess(c.load(self.db, "pc")["resources"]["hp"], 36)

    def test_loot_needs_a_beaten_or_yielding_opponent_and_moves_what_is_named(self):
        self.spawn("bandit")
        take = dict(actor="pc", target="x", lots=[dict(lot="shortsword", new_lot="taken", count=1)], copper=30, basis="search")
        self.refused("beaten, or who yields", self.tx, "loot", **take)
        self.down()
        self.refused("that much coin", self.tx, "loot", **dict(take, copper=51))
        out = self.tx("loot", **take)
        hero, bandit = c.load(self.db, "pc"), c.load(self.db, "x")
        self.assertEqual((hero["copper"], bandit["copper"], out["left"]), (130, 20, ["leather"]))
        self.assertEqual([eq.identity(g) for g in hero["gear"]][-1:], ["taken"])
        self.assertEqual(hero["carried_g"], eq.mass(self.db, hero))
        self.refused(".", self.tx, "loot", **take)                                         # the sword is gone
        self.spawn("thug", "y")
        self.tx("loot", actor="pc", target="y", yielded=True, copper=40, basis="ransom")
        self.assertEqual(c.load(self.db, "pc")["copper"], 170)
        self.person("ally")
        self.refused("never looted", self.tx, "loot", actor="pc", target="ally", yielded=True, copper=1, basis="b")
        portable.validate(self.db)

    def test_no_looting_during_a_battle(self):
        self.spawn("bandit")
        self.tx("start_battle", actor=None, actors=["x", "pc"], faces=[19, 2])
        self.refused("after the encounter", self.tx, "loot", actor="pc", target="x", yielded=True, copper=1, basis="b")

    def test_coin_rewards_are_paid_once_and_from_the_payers_purse(self):
        self.tx("award_coin", actor="pc", copper=1500, source="quest.a", basis="paid")
        self.assertEqual(c.load(self.db, "pc")["copper"], 1600)
        self.refused("already used", self.tx, "award_coin", actor="pc", copper=1500, source="quest.a", basis="paid")
        self.spawn("bandit")
        self.refused("that much coin", self.tx, "award_coin", actor="pc", copper=51, source="quest.b", payer="x", basis="paid")
        self.tx("award_coin", actor="pc", copper=50, source="quest.b", payer="x", basis="paid")   # the refused try used nothing up
        self.assertEqual((c.load(self.db, "pc")["copper"], c.load(self.db, "x")["copper"]), (1650, 0))
        self.refused("a character earns", self.tx, "award_coin", actor="x", copper=5, source="quest.c", basis="paid")

    def test_reward_ceiling_and_animal_only_effects(self):
        self.spawn("thug")
        self.refused("ceiling", self.tx, "creature_reward", actor="pc", creature="x", amount=41, resolution="noncombat", challenge="c", basis="b")
        self.tx("creature_reward", actor="pc", creature="x", amount=40, resolution="noncombat", challenge="c", basis="b")
        with self.assertRaisesRegex(ValueError, "needs a living animal"): cr.animal_eligible(self.db, ref("creature.thug"), "animal_vigor", "this")

    def test_an_m85_archive_keeps_its_exact_layout_and_opens(self):
        import json
        portable.export(self.db, self.root / "now.zip")
        for name, dropped in (("old", True), ("mixed", False)):
            with ZipFile(self.root / "now.zip") as z: files = {n: z.read(n) for n in z.namelist()}
            manifest = json.loads(files.pop("manifest.json"))
            if dropped: files.pop("engine/people.py")
            digests = {n: portable.sha(b) for n, b in files.items()}
            manifest.update(build=portable.M85_BUILD, digests=digests, runtime=portable.fingerprint(digests))
            with ZipFile(self.root / f"{name}.zip", "x") as z:
                for n, b in files.items(): z.writestr(n, b)
                z.writestr("manifest.json", k.encode(manifest))
        self.assertEqual(portable.restore(self.root / "old.zip", self.root / "old")["build"], portable.M85_BUILD)
        with self.assertRaisesRegex(ValueError, "unexpected bundle layout"): portable.restore(self.root / "mixed.zip", self.root / "mixed")


class Start(test_beta_activation.Activation):
    for _name in [n for n in dir(test_beta_activation.Activation) if n.startswith("test_")]: locals()[_name] = None

    def setUp(self):
        super().setUp()
        self.activate()
        if not self.db.execute("select 1 from head where id='weapon.dagger'").fetchone():
            ci.import_equipment(self.db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        if not self.db.execute("select 1 from head where id='item.hooded_mantle'").fetchone():
            ci.import_population(self.db, ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip")

    def test_every_package_is_affordable_dressed_and_leaves_its_change(self):
        offers = people.packages(self.db)
        self.assertEqual(set(offers), set(people.PACKAGES))
        for n, (name, pack) in enumerate(offers.items()):
            with self.subTest(package=name):
                self.assertLessEqual(pack["copper"], 5000)
                actor = self.create(f"p{n}", dict(self.doc(), gear=pack["gear"]))
                self.assertEqual(actor["copper"], 5000 - pack["copper"])
                spots = [g.get("location") for g in actor["gear"]]
                self.assertTrue({"right", "both"} & set(spots))
                self.assertEqual("torso" in spots, any(x["entry"]["id"].startswith("armor.") for x in pack["gear"]))
        portable.validate(self.db)

    def test_a_named_npc_takes_a_persons_sheet_under_the_authored_name(self):
        from engine import world
        people.import_people(self.db) if not self.db.execute("select 1 from head where id='creature.knight'").fetchone() else None
        who = self.db.execute("select id from canon where kind='npc' order by id").fetchone()[0]
        name = world.item(self.db, who, "npc")["name"]
        spawn = dict(op="spawn_creature", actor=who, creature=ref("creature.town_guard"), place=dict(id="a", version=1), name=name)
        with self.assertRaisesRegex(ValueError, "under the authored name"): self.tx("wrong", [dict(spawn, name="Another")], dm=True)
        self.tx("right", [spawn], dm=True)
        self.assertEqual(self.db.execute("select sheet from persona where id=?", (who,)).fetchone()[0], who)
        portable.validate(self.db)

    def test_no_potions_materials_or_overspending(self):
        for gear, reason in (([dict(entry=ref("armor.full_plate"), count=1)], "budget of 5000"), ([dict(entry=ref("material.iron"), count=1)], "inaccessible starting gear")):
            self.tx("d" + reason, [dict(op="edit_draft", actor="pc", changes=dict(self.doc(), gear=gear))])
            view = c.draft_view(self.db, "pc")
            self.assertFalse(view["confirmable"])
            self.assertIn(reason, view["invalid"])


if __name__ == "__main__":
    unittest.main()
