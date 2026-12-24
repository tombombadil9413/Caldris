"""The six rulings approved on 2026-12-24 (DECISIONS.md): L-01, S8-00, S8-01, S4-00, B-1 and B-4."""
from pathlib import Path
import unittest

import test_beta_activation
import test_m8_creatures as beasts
import test_m8_facets as facets
import test_m8_stream_b as helpers
from engine import catalogue_map as cm, characters as c, creatures as cr, encounter as e, equipment as eq, kernel as k, portable, quantities as q
from test_m3 import Faces, HARM

ref = helpers.ref
ROOT = Path(__file__).resolve().parents[1]


def quiet(cls):
    """The parent's own tests run in their own module."""
    for name in [n for n in dir(cls) if n.startswith("test_")]:
        if name not in vars(cls): setattr(cls, name, None)
    return cls


@quiet
class StartingSpells(test_beta_activation.Activation):   # L-01
    def setUp(self):
        super().setUp()
        self.activate()
        if not self.db.execute("select 1 from head where id='storm.spark'").fetchone():
            from engine.spells import import_spells
            import_spells(self.db, ROOT / "catalogues/spells-v0.2")

    def mage(self, **change):
        return dict(self.doc(), aptitude="Kindled", affinities=["Umbra", "Storm"], skill_ranks={}, **change)

    def test_every_origin_offers_the_tier_1_spells_of_the_own_affinities(self):
        rev = self.tx("draft", [dict(op="edit_draft", actor="pc", changes=self.mage())])["revision"]
        pool = [r["id"] for r in c.creator_choices(self.db, "pc")["background_spell_pool"]]
        own = {r[0] for r in self.db.execute("select id from head join content using(id,version) where kind='spell' and json_extract(body,'$.data.tier')=1 "
                                             "and json_extract(body,'$.data.int_gate')<=? and (id like 'umbra.%' or id like 'storm.%')", (self.mage()["stats"]["INT"],))}
        self.assertEqual((set(pool), len(pool) >= 20), (own, True))
        self.assertEqual({x.split(".")[0] for x in pool}, {"umbra", "storm"})
        self.assertTrue(all(k.lookup(self.db, x)["data"]["tier"] == 1 for x in pool))
        points = c.draft_view(self.db, "pc")["review"]["spell_points_available"]
        choice = [ref(x) for x in ("storm.spark", "umbra.veil", "umbra.blur", "storm.leap", "storm.gust")]
        for n, (spells, reason) in enumerate(((choice[:points], None), (choice[:points + 1], "budget exceeded"), ([ref("flame.ember")], "inaccessible spell"))):
            if reason and spells[0]["id"] == "flame.ember":
                spells = [ref(self.db.execute("select id from content where id like 'flame.%' and json_extract(body,'$.data.tier')=1 limit 1").fetchone()[0])]
            with self.subTest(n=n):
                rev = self.tx(f"draft-{n}", [dict(op="edit_draft", actor="pc", changes=dict(spells=spells))])["revision"]
                view = c.draft_view(self.db, "pc")
                self.assertEqual(view["confirmable"], reason is None)
                if reason: self.assertIn(reason, view["invalid"])
        self.tx("back", [dict(op="edit_draft", actor="pc", changes=dict(spells=choice[:points]))])
        self.tx("yes", [dict(op="confirm_draft", actor="pc", draft_revision=k.state(self.db)["revision"], confirm=True)])
        self.assertEqual(c.load(self.db, "pc")["spells"], choice[:points])
        portable.validate(self.db)

    def test_an_unkindled_character_is_offered_none(self):
        self.tx("draft", [dict(op="edit_draft", actor="pc", changes=dict(self.doc(), aptitude="Unkindled", affinities=[], skill_ranks={}))])
        self.assertEqual(c.creator_choices(self.db, "pc")["background_spell_pool"], [])


@quiet
class Wall(facets.Shields):   # S8-00
    def setUp(self):
        super().setUp()
        self.fight("shield.round")

    def arm(self, who="foe"):
        actor = self.worker(who)
        actor["gear"].append(dict(self.held("shield.round"), lot="cover"))
        actor["carried_g"] = eq.mass(self.db, actor)
        e.save(self.db, who, actor)

    def defense(self, who):
        return e.protection(self.db, who, "defense")

    def wall(self, *allies):
        return self.tx("maneuver", name="shield_wall", allies=list(allies), adjacent=True)

    def test_the_wall_covers_the_bearer_and_shielded_allies_until_the_bearers_turn(self):
        self.refused("holds a shield", self.wall, "foe")
        self.refused("different combatant", self.wall, "pc")
        self.arm()
        sp = self.worker()["resources"]["sp"]
        out = self.wall("foe")
        self.assertEqual((out["wall"], out["physical_defense"], self.worker()["resources"]["sp"]), (["pc", "foe"], 1, sp - 3))
        self.refused("action", self.wall)
        self.assertEqual((self.defense("pc"), self.defense("foe")), (1, 1))
        self.round_trip()
        self.tx("end_turn", actor="pc")                                    # the ally's own turn does not end it
        self.assertEqual((self.defense("pc"), self.defense("foe")), (1, 1))
        plain = self.strike()
        self.tx("end_turn", actor="foe")
        self.assertEqual((self.defense("pc"), self.defense("foe"), self.rows()), (0, 0, []))
        self.tx("end_turn", actor="pc")
        self.assertEqual(plain - self.strike(), 1)

    def strike(self):
        return self.tx("attack", actor="foe", target="pc", reason="Synthetic strike", weapon=None, skill="Unarmed", attribute="STR", modifier=0, advantage=False,
                       disadvantage=False, harm=HARM, faces=[2] + [20] * 6)["rolls"][0]["dc"]

    def test_dropping_a_shield_leaves_the_wall(self):
        self.arm()
        self.wall("foe")
        ally = self.worker("foe"); eq.lot(ally, "cover")["location"] = "carried"; e.save(self.db, "foe", ally)
        self.assertEqual((self.defense("pc"), self.defense("foe")), (1, 0))
        ally = self.worker("foe"); eq.lot(ally, "cover")["location"] = "left"; e.save(self.db, "foe", ally)
        mine = self.worker(); eq.lot(mine, "shield")["location"] = "carried"; e.save(self.db, "pc", mine)
        self.assertEqual((self.defense("pc"), self.defense("foe")), (0, 0))   # without its bearer there is no wall


@quiet
class Shade(beasts.Riders):   # S4-00
    def struck(self, kind, raw=10, **terms):
        body = c.load(self.db, "sh")
        out = e.damage(self.db, "sh", body, [dict(type=kind, raw=raw, armor=True, traits=[])], kind, dict(HARM, lethal=False, **terms), e.Rolls(Faces([20] * 8)))
        body["resources"]["hp"] = 32
        e.save(self.db, "sh", body)
        return out

    def test_it_resists_physical_harm_except_in_bright_light_or_after_radiant_damage(self):
        self.make("pc")
        self.spawn("sh", "creature.shade_elemental")
        for kind in ("bludgeoning", "piercing", "slashing"):
            self.assertEqual((self.struck(kind), self.struck(kind, bright_light=True)), (5, 10))
        self.assertEqual(self.struck("fire"), 10)
        self.assertEqual((self.struck("radiant", 4), self.struck("slashing")), (4, 10))
        portable.validate(self.db)
        self.op(dict(op="advance", seconds=6))
        self.assertEqual(self.struck("slashing"), 5)
        self.assertTrue(cr.dm_view(self.db, "sh")["incorporeal"])

    def test_in_battle_it_stays_solid_for_one_full_round(self):
        self.make("pc"); self.make("two")
        self.spawn("sh", "creature.shade_elemental")
        self.battle("two", "pc", "sh")
        self.end("two")
        self.struck("radiant", 4)                                           # on pc's turn
        for who in ("pc", "sh", "two"):
            self.assertEqual(self.struck("slashing"), 10)
            portable.validate(self.db)
            self.end(who)
        self.assertEqual(self.struck("slashing"), 5)                         # pc's turn has come round again

    def test_light_is_declared_only_against_such_a_creature(self):
        self.make("pc"); self.make("two")
        with self.assertRaisesRegex(ValueError, "incorporeal creature"):
            self.hit("pc", "two", [20], harm=dict(HARM, bright_light=True))
        self.spawn("sh", "creature.shade_elemental")
        body = c.load(self.db, "pc"); body["modifiers"]["fixture"] = dict(STR=10); e.save(self.db, "pc", body)
        dim, unstated, bright = (self.hit("pc", "sh", [15, 1], harm=dict(HARM, **x))["damage"] for x in (dict(bright_light=False), {}, dict(bright_light=True)))
        self.assertEqual((dim, unstated), (bright // 2,) * 2)


@quiet
class Bows(beasts.Creatures):   # B-1
    def test_drawn_bows_add_half_of_agility_and_crossbows_nothing(self):
        import test_m8_qa as qa
        self.make("dummy")
        for key, agi, extra in (("weapon.shortbow", 5, 2), ("weapon.longbow", 4, 2), ("weapon.composite_bow", 1, 0), ("weapon.shortbow", -1, 0),
                                ("weapon.shortbow", -3, -1), ("weapon.light_crossbow", 5, 0), ("weapon.sling", 5, 0)):
            with self.subTest(weapon=key, agi=agi):
                who = f"a{k.state(self.db)['revision']}"
                self.learn(who, [], perks=[], stats=dict(STR=0, AGI=0, VIT=0, INT=0, SPI=0, CHA=0))
                profile = k.lookup(self.db, key)["data"]["profile"]
                bow = qa.QA.held_weapon(self, who, key, hand="both" if profile["hands"] == 2 else "right")
                actor = c.load(self.db, who)
                if profile["ammunition_id"]: actor["gear"].append(dict(entry=ref(profile["ammunition_id"]), location="pouch", count=2))
                actor["modifiers"]["fixture"] = dict(AGI=agi, STR=2)
                actor["carried_g"] = eq.mass(self.db, actor)
                e.save(self.db, who, actor)
                out = self.op(dict(op="attack", actor=who, target="dummy", reason="Synthetic contest", weapon=bow, skill="Archery", attribute="AGI", modifier=10,
                                   advantage=False, disadvantage=False, harm=HARM, public=True, distance_m=10), [15, 4] + beasts.TRAIL)
                self.assertEqual(out["damage"], 4 + extra)


@quiet
class Crafts(helpers.StreamB):   # S8-01 and B-4
    def begin(self, key, quality="standard", material=None, who="pc", project="p", **kw):
        data = k.lookup(self.db, key)["data"]
        self.tx("learn_recipe", actor=who, recipe=ref(key), source="Synthetic") if ref(key) not in c.load(self.db, who).get("recipes", []) else None
        return self.tx("start_project", actor=who, project=project, recipe=ref(key), quality=quality, batch=1, station="fixture.workshop." + data["facility"],
                       **({"material": ref(material)} if material else {}), **kw)

    def ready(self, key, *materials):
        helpers.prod_tests.Manufacturing.stock(self, "pc", ref(key))
        self.document("pc", lambda a: a["gear"].extend(q.put(dict(entry=ref(m), lot="extra-" + m), 9 * q.SCALE) for m in materials))

    def test_a_mithril_sword_takes_every_number_from_its_material(self):
        key = "recipe.weapon.longsword"
        self.ready(key, "material.mithril")
        steel = self.held("pc", "material.steel")
        begun = self.begin(key, material="material.mithril")
        self.assertEqual((self.held("pc", "material.steel"), self.held("pc", "material.mithril")), (steel, 9 * q.SCALE - 880_000))   # 1.6 kg x 0.55
        self.tx("work_project", project="p", seconds=begun["required_seconds"])
        portable.validate(self.db)
        self.tx("finish_project", project="p", faces=[12])
        line = eq.lot(c.load(self.db, "pc"), "output/p/0")
        plain = dict(entry=line["entry"], count=1)
        mine, usual = eq.item_info(self.db, line), eq.item_info(self.db, plain)
        self.assertEqual((line["material"], eq.title(self.db, line)), (ref("material.mithril"), "Mithril Longsword"))
        self.assertEqual((mine["maximum"], mine["capacity"] - usual["capacity"]), (usual["maximum"] * 13 // 10, 2))
        made = eq.substitution(self.db, line["entry"], line["material"])
        self.assertEqual((made["mass_g"], made["copper"]), (837, 5280 - 104))          # only the steel's share of 1,400 g is lighter
        self.assertEqual(eq.unit_mass(self.db, line), 837)
        self.assertEqual(eq.inventory(self.db, c.load(self.db, "pc"))["lots"][-1]["name"], "Mithril Longsword")
        self.document("pc", lambda a: eq.lot(a, "output/p/0").update(location="right"))
        self.tx("wear_item", lot="output/p/0", event="impact", points=5)
        self.assertEqual(self.condition("pc", "output/p/0"), mine["maximum"] - 500)
        receipt = portable.export(self.db, self.root / "sword.zip")
        portable.verified_restore(self.root / "sword.zip", self.root / "sword", receipt["sha256"])

    def test_only_a_material_of_the_same_family_replaces_the_usual_one(self):
        key = "recipe.weapon.longsword"
        self.ready(key, "material.ironwood")
        for material, reason in (("material.ironwood", "metal replaces metal"), ("material.arcane_crystal", "metal replaces metal"), ("material.steel", "another material")):
            with self.subTest(material=material), self.assertRaisesRegex(ValueError, reason):
                self.begin(key, material=material)
        for item, material, reason in (("item.linen_bandage_roll", "material.silk", None), ("armor.leather", "material.silk", "cloth cloth"), ("item.arrow", "material.yew", None)):
            with self.subTest(item=item):
                if reason:
                    with self.assertRaisesRegex(ValueError, reason): eq.substitution(self.db, ref(item), ref(material))
                else: self.assertGreater(eq.substitution(self.db, ref(item), ref(material))["amount"], 0)

    def test_every_lawful_pairing_has_whole_positive_numbers(self):
        materials = [r[0] for r in self.db.execute("select id from content where kind='material' and id like 'material.%'")]
        kinds, pairs = {}, 0
        for key in sorted(cm.CRAFT):
            entry = k.lookup(self.db, key)["data"]["outputs"][0]["entry"]
            usual = k.lookup(self.db, entry["id"])["data"]["profile"]["default_material_id"]
            family = lambda m: eq.family(k.lookup(self.db, m)["data"]["profile"])
            for other in materials:
                if other != usual and family(usual) and family(other) == family(usual):
                    made = eq.substitution(self.db, entry, ref(other))
                    self.assertTrue(made["amount"] > 0 and made["mass_g"] > 0 and made["durability"] > 0, (key, other))
                    pairs += 1; kinds[made["family"]] = kinds.get(made["family"], 0) + 1
        self.assertEqual(set(kinds), {"metal", "wood", "cloth"})
        self.assertGreater(pairs, 500)

    def test_finer_work_takes_longer(self):
        for key in ("recipe.weapon.dagger", "alchemy.storm_dash"):
            self.ready(key)
            self.document("pc", lambda a: a["modifiers"].update({"fixture": {"SPI": 12}}))
            self.document("pc", lambda a: a["resources"].update(mp=c.derived(self.db, a)["maxima"]["mp"]))
            times = {}
            for n, quality in enumerate(("standard", "fine", "superior")):
                times[quality] = self.begin(key, quality, project=f"{key[:4]}-{n}")["required_seconds"]
            self.assertEqual((times["fine"], times["superior"]), (times["standard"], 2 * times["standard"]))
        portable.validate(self.db)

    def test_masterwork_takes_four_times_and_a_lucky_improvement_none(self):
        key = "recipe.weapon.dagger"
        self.ready(key)
        plain = k.lookup(self.db, key)["data"]["work_seconds"]
        self.assertEqual(self.begin(key, "masterwork")["required_seconds"], 4 * plain)
        portable.validate(self.db)
        begun = self.begin(key, "fine", project="q")
        self.assertEqual(begun["required_seconds"], plain)
        self.document("pc", lambda a: a["modifiers"].update({"fixture": {"STR": 20, "AGI": 20, "INT": 20}}))
        self.tx("work_project", project="q", seconds=plain)
        self.assertEqual(self.tx("finish_project", project="q", faces=[20])["quality"], "superior")
        portable.validate(self.db)                                         # an improved result still needs only the time that was planned


@quiet
class Shop(__import__("test_m8_workshops").RealModeShops):   # S8-01 on a shelf
    def test_a_mithril_dagger_is_named_and_priced_by_its_material(self):
        self.dm(dict(op="npc_sheet", npc=dict(id=self.who, version=self.npc["version"]), place=self.pc["place"], copper=500, basis="Synthetic"))
        line = lambda lot, **kw: dict(entry=ref("weapon.dagger"), lot=lot, count=1, **kw)
        self.dm(dict(op="npc_stock", actor=self.who, retail=100, basis="Synthetic", lines=[line("plain"), line("bright", material=ref("material.mithril"))]))
        from engine import commerce, views
        offers = {o["lot"]: o for o in views.view(self.db, dict(view="market", viewer="pc"))["data"]["offers"]}
        extra = eq.substitution(self.db, ref("weapon.dagger"), ref("material.mithril"))["copper"]
        self.assertEqual(offers["bright"]["name"], "Mithril " + offers["plain"]["name"])
        self.assertEqual(float(offers["bright"]["unit_copper"]) - float(offers["plain"]["unit_copper"]), extra)
        rich = c.load(self.db, "pc"); rich["copper"] = 10 ** 6; e.save(self.db, "pc", rich)
        terms = dict(buyer="pc", seller=self.who, lines=[dict(lot="bright", new_lot="mine", count=1, offer=offers["bright"]["offer"])])
        cost = commerce.market_quote(self.db, dict(actor="pc", **terms))["settled_copper"]
        self.act("trade", accepted_copper=cost, **terms)
        self.assertEqual(eq.lot(c.load(self.db, "pc"), "mine")["material"], ref("material.mithril"))
        portable.validate(self.db)


if __name__ == "__main__":
    unittest.main()
