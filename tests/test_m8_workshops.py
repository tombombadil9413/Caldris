"""M8 section 1: alchemy entries without their own evidence, every workshop type as a DM-introduced fixed facility, and
shops, stock and the same facility route in an activated real-mode save."""
from contextlib import closing
import json
import unittest

import test_beta_activation
import test_m8_stream_b as helpers
from engine import catalogue_map as cm, characters as c, commerce, equipment as eq, host, kernel as k, portable
from engine import professions, quantities as q, scope, views
from test_m3 import Faces, HARM

ref = helpers.ref


class Workshops(helpers.StreamB):
    for _name in [n for n in dir(helpers.StreamB) if n.startswith("test_")]:   # they run in their own module
        locals()[_name] = None
    del _name

    def workshop(self, kind, principal, **change):
        """A DM-introduced workshop run by "pc", with a permit for the worker."""
        rev = k.state(self.db)["revision"]
        place = c.load(self.db, principal)["place"]
        terms = dict(op="introduce_facility", id=f"shop-{kind}-{rev}", type=ref(kind), place=place, operator="pc",
                     grade="basic", batch_limit=2, slots=1, operational=True)
        self.request(terms | change, f"shop-{rev}", dm=True)
        self.request(dict(op="grant_facility", id=f"permit-{rev}", facility=terms["id"], principal=principal,
                          grantor="pc", begins=k.state(self.db)["seconds"]), f"permit-{rev}", dm=True)
        return dict(kind="fixed", id=terms["id"], type=ref(kind), grant=f"permit-{rev}")

    def test_every_workshop_type_runs_a_pinned_recipe(self):
        by_type = {}
        for key in [*sorted(cm.CRAFT), *sorted(cm.ALCHEMY)]:
            by_type.setdefault(k.lookup(self.db, key)["data"]["facility"], key)
        self.assertEqual(set(by_type), professions.FACILITY_TYPES - {"bench"})   # the bench is the synthetic fixture's
        for n, (kind, key) in enumerate(sorted(by_type.items())):
            with self.subTest(facility=kind, recipe=key):
                who, recipe = f"maker{n}", ref(key)
                self.make(who)
                helpers.prod_tests.Manufacturing.stock(self, who, recipe)
                self.document(who, lambda a: a["gear"].pop(next(
                    i for i, g in enumerate(a["gear"]) if g["entry"]["id"] == "fixture.workshop." + kind)))
                self.tx("learn_recipe", actor=who, recipe=recipe, source="Synthetic")
                start = dict(actor=who, project="p", recipe=recipe, quality="standard", batch=1,
                             **({"imprint": "river adder"} if key == "alchemy.antivenom_basic" else {}))
                wrong = self.workshop("kiln" if kind != "kiln" else "forge", who)
                with self.assertRaisesRegex(ValueError, "facility or batch capacity mismatch"):
                    self.tx("start_project", station=wrong, **start)
                begun = self.tx("start_project", station=self.workshop(kind, who), **start)
                self.tx("work_project", actor=who, project="p", seconds=begun["required_seconds"])
                self.tx("finish_project", actor=who, project="p", faces=[20])
                output = professions.recipe(self.db, recipe)["outputs"][0]
                self.assertEqual(self.held(who, output["entry"]["id"]), q.amount(output))
        professions.audit_facilities(self.db)
        portable.validate(self.db)

    def test_mana_elixir_is_paid_captured_and_restores_only_what_was_paid(self):
        recipe = ref("alchemy.mana_elixir")
        self.document("pc", lambda a: a["modifiers"].update({"fixture": {"INT": 6, "SPI": 12}}))
        self.document("pc", lambda a: a["resources"].update(mp=c.derived(self.db, a)["maxima"]["mp"]))
        helpers.prod_tests.Manufacturing.stock(self, "pc", recipe)
        self.tx("learn_recipe", recipe=recipe, source="Synthetic")
        before = c.load(self.db, "pc")["resources"]["mp"]
        begun = self.tx("start_project", project="elixir", recipe=recipe, quality="standard", batch=1,
                        station=self.workshop("alchemy_lab", "pc"))
        plan = professions.recipe(self.db, recipe)["production"]
        self.assertEqual((plan["mp"], plan["capture"], plan["base_dc"]), (11, 4, 22))
        self.assertEqual(begun["spent_mp"], 11)
        self.assertEqual(c.load(self.db, "pc")["resources"]["mp"], before - 11 - begun["capture_reserved"])
        self.tx("work_project", project="elixir", seconds=begun["required_seconds"])
        done = self.tx("finish_project", project="elixir", faces=[13])
        self.assertEqual((done["quality"], done["capture_paid"]), ("standard", 24))    # 4d6 at its ceiling
        self.assertEqual(professions.reserved_capture(c.load(self.db, "pc")), 0)
        portable.validate(self.db)
        self.document("pc", lambda a: a["resources"].update(mp=0))
        used = self.tx("use_item", lot="output/elixir/0", faces=[6, 5, 4, 3])
        self.assertEqual((used["restored"], c.load(self.db, "pc")["resources"]["mp"]), (18, 18))
        self.assertEqual(self.held("pc", "consumable.mana_elixir"), 0)

    def throw(self, key, distance, separation, faces):
        self.give("pc", key, "flask")
        area = dict(point="Stone slab", distance_m=distance,
                    exposed=[dict(target="npc", basis="Near slab", separation_m=separation, harm=dict(HARM, lethal=False))])
        rev = k.state(self.db)["revision"]
        return self.request(dict(op="use_item", actor="pc", public=True, lot="flask", area=area), f"throw-{rev}",
                            faces=faces, dm=True)[1]["outcomes"][0]["targets"]["npc"]

    def thrown(self, key, distance, separation, dice):
        self.make("npc")
        self.document("npc", lambda a: a["modifiers"].update({"fixture": {"VIT": 10}}))
        self.document("npc", lambda a: a["resources"].update(hp=c.derived(self.db, a)["maxima"]["hp"]))
        for terms in ((distance + 1, separation), (distance, separation + 1)):
            with self.assertRaisesRegex(ValueError, "allowed range"):
                self.throw(key, *terms, [])
            self.assertEqual(self.held("pc", key), q.SCALE)              # refused before the first roll, nothing spent
            self.document("pc", lambda a: a["gear"].remove(eq.lot(a, "flask")))
        before = c.load(self.db, "npc")["resources"]["hp"]
        out = self.throw(key, distance, separation, [1, *dice])
        self.assertEqual(out, {"resisted": False, "damage": sum(dice)})
        self.assertEqual(c.load(self.db, "npc")["resources"]["hp"], before - sum(dice))
        self.assertEqual(self.held("pc", key), 0)

    def test_freeze_burst_uses_its_own_range_radius_and_dice(self):
        self.thrown("consumable.freeze_burst", 10, 2, [6, 5])

    def test_starfire_ampoule_uses_its_own_range_radius_and_dice(self):
        self.thrown("consumable.starfire_ampoule", 15, 4, [1, 2, 3, 4, 5])


class RealModeShops(test_beta_activation.Activation):
    """Shops and workshops in an activated real-mode save: canon NPCs with simple sheets, stock, trade and a smithy."""
    for _name in [n for n in dir(test_beta_activation.Activation) if n.startswith("test_")]:
        locals()[_name] = None
    del _name

    def setUp(self):
        super().setUp()
        self.activate()
        self.pc = self.create("pc", self.doc())
        self.npc = json.loads(self.db.execute("SELECT body FROM canon WHERE kind='npc' ORDER BY id").fetchone()[0])
        self.who = self.npc["id"]

    def dm(self, *actions):
        return self.tx(f"dm-{k.state(self.db)['revision']}", list(actions), dm=True)

    def act(self, op, faces=(), **values):
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"act-{rev}", expected_revision=rev,
                          actions=[dict(op=op, actor="pc", public=True, **values)]), Faces(faces))["outcomes"][0]

    def sheet(self, **change):
        return dict(op="npc_sheet", npc=dict(id=self.who, version=self.npc["version"]), place=self.pc["place"],
                    copper=500, basis="Runs the local smithy") | change

    def stock(self, *lines, **change):
        return dict(op="npc_stock", actor=self.who, lines=list(lines), basis="Opening stock") | change

    def test_an_npc_gets_one_simple_sheet_linked_to_the_canon_person(self):
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.tx("player", [self.sheet()])
        for change in (dict(npc=dict(id="npc.nobody", version=1)), dict(npc=self.pc["place"]), dict(copper=-1),
                       dict(place=dict(id="nowhere", version=1)), dict(stats={})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.dm(self.sheet(**change))
        self.dm(self.sheet())
        npc = c.load(self.db, self.who)
        self.assertEqual((npc["profile"], npc["copper"], set(npc["stats"].values()), npc["skills"], npc["gear"]),
                         ({"name": self.npc["name"]}, 500, {0}, {}, []))
        self.assertEqual(self.db.execute("SELECT sheet FROM persona WHERE id=?", (self.who,)).fetchone()[0], self.who)
        with self.assertRaisesRegex(ValueError, "already has a sheet"):
            self.dm(self.sheet())
        with self.assertRaisesRegex(ValueError, "do not progress"):
            self.dm(dict(op="award_xp", actor=self.who, amount=5, source="x", reason="x"))
        portable.validate(self.db)
        for change in (lambda a: a["stats"].update(STR=3), lambda a: a["profile"].update(name="Someone else"),
                       lambda a: a.update(npc=ref("npc.other"))):
            forged = c.load(self.db, self.who)
            change(forged)
            with self.assertRaises(ValueError):
                c.validate_actor(self.db, self.who, forged)

    def test_stock_is_dm_only_finite_catalogue_goods_for_an_npc(self):
        line = dict(entry=ref("weapon.dagger"), lot="daggers", count=3)
        self.dm(self.sheet())
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.tx("player", [self.stock(line)])
        cases = ((dict(actor="pc"), line, "belongs to an NPC"),
                 ({}, dict(line, count=0), ""), ({}, dict(line, quality="legendary"), "current catalogue item"),
                 ({}, dict(line, entry=ref("enchant.keen_edge")), ""),
                 ({}, dict(line, entry=ref("consumable.scroll_light")), ""),
                 ({}, dict(line, entry=ref("consumable.mana_crystal")), "must be manufactured"),
                 (dict(retail=130), line, ""))
        for change, bad, reason in cases:
            with self.subTest(change=change, line=bad), self.assertRaisesRegex(ValueError, reason):
                self.dm(self.stock(bad, **change))
            self.assertEqual(c.load(self.db, self.who)["gear"], [])
        with self.assertRaisesRegex(ValueError, "stock lines required"):
            self.dm(self.stock())
        usable = ("consumable.fire_burst", "consumable.endurance_elixir", "consumable.repair_resin", "consumable.healing_potion")
        self.dm(self.stock(*[dict(entry=ref(key), lot=key, count=1) for key in usable
                             if self.db.execute("SELECT 1 FROM head WHERE id=?", (key,)).fetchone()], retail=100))
        self.assertLessEqual(3, len(c.load(self.db, self.who)["gear"]))
        self.dm(self.stock(line, copper=25))
        self.assertEqual(c.load(self.db, self.who)["copper"], 525)
        with self.assertRaisesRegex(ValueError, "duplicate inventory lot"):
            self.dm(self.stock(line))

    def test_a_player_browses_buys_sells_and_the_shop_survives_a_restore(self):
        self.dm(self.sheet())
        self.dm(self.stock(dict(entry=ref("weapon.dagger"), lot="daggers", count=3), retail=110))
        view = views.view(self.db, dict(view="market", viewer="pc"))
        [offer] = view["data"]["offers"]
        price = k.lookup(self.db, "weapon.dagger", 1)["data"]["price_c"]
        self.assertEqual((offer["seller"], offer["lot"], offer["available"]), (self.who, "daggers", {"count": 3}))
        self.assertEqual(float(offer["unit_copper"]) * 100, price * 110)
        self.assertIn("3 available", view["text"])
        purse = c.load(self.db, "pc")["copper"]
        terms = dict(lines=[dict(lot="daggers", new_lot="mine", count=1, offer=offer["offer"])], buyer="pc", seller=self.who)
        quote = commerce.market_quote(self.db, dict(actor="pc", **terms))
        self.act("trade", accepted_copper=quote["settled_copper"], **terms)
        self.assertEqual(c.load(self.db, "pc")["copper"], purse - quote["settled_copper"])
        self.assertEqual(c.load(self.db, self.who)["copper"], 500 + quote["settled_copper"])
        self.assertEqual(views.view(self.db, dict(view="market", viewer="pc"))["data"]["offers"][0]["available"], {"count": 2})
        self.dm(dict(op="open_offer", id="buyback", merchant=self.who, entry=ref("weapon.dagger"), quality="standard",
                     side="bid", channel="merchant", availability=100, conditions=100, modifier=50, limit=dict(count=1),
                     reason="Buys used blades"))
        terms = dict(lines=[dict(lot="mine", new_lot="back", count=1, offer="buyback")], buyer=self.who, seller="pc")
        quote = commerce.market_quote(self.db, dict(actor="pc", **terms))
        self.act("trade", accepted_copper=quote["settled_copper"], **terms)
        self.assertEqual(c.load(self.db, "pc")["gear"], [])
        receipt = portable.export(self.db, self.dir / "shop.zip")
        portable.verified_restore(self.dir / "shop.zip", self.dir / "shop", receipt["sha256"])
        with closing(k.connect(self.dir / "shop/state.sqlite")) as again:
            self.assertEqual(c.load(again, self.who), c.load(self.db, self.who))

    def test_ingredients_bought_from_the_smith_become_a_dagger_at_the_smithy(self):
        self.dm(self.sheet())
        recipe = ref("recipe.weapon.dagger")
        inputs = professions.recipe(self.db, recipe)["inputs"]
        self.dm(self.stock(*[dict(line, lot=f"stock{n}") for n, line in enumerate(inputs)], retail=100))
        self.dm(dict(op="introduce_facility", id="smithy", type=ref("forge"), place=self.pc["place"], operator=self.who,
                     grade="basic", batch_limit=1, slots=1, operational=True))
        self.dm(dict(op="grant_facility", id="permit", facility="smithy", principal="pc", grantor=self.who, begins=0))
        self.act("learn_recipe", recipe=recipe, source="The smith")
        start = dict(project="p", recipe=recipe, quality="standard", batch=1,
                     station=dict(kind="fixed", id="smithy", type=ref("forge"), grant="permit"))
        with self.assertRaisesRegex(ValueError, "insufficient usable ingredients"):
            self.act("start_project", **start)
        offers = {o["lot"]: o["offer"] for o in views.view(self.db, dict(view="market", viewer="pc"))["data"]["offers"]}
        terms = dict(buyer="pc", seller=self.who, lines=[
            {**{x: line[x] for x in ("count", "micros") if x in line}, "lot": f"stock{n}", "new_lot": f"mine{n}",
             "offer": offers[f"stock{n}"]} for n, line in enumerate(inputs)])
        self.act("trade", accepted_copper=commerce.market_quote(self.db, dict(actor="pc", **terms))["settled_copper"], **terms)
        begun = self.act("start_project", **start)
        while (left := begun["required_seconds"] - c.load(self.db, "pc")["projects"]["p"]["worked"]) > 0:
            if host.next_step(self.db)["required"] == "settle_pending":      # the fixture's own milestone interrupts work
                self.dm(dict(op="settle_pending", id=self.db.execute("SELECT id FROM pending").fetchone()[0],
                             guard=scope.guard(self.db), basis="Fixture event", effect=dict(feature="notice", value="seen")))
                continue
            self.act("work_project", project="p", seconds=left)
        self.act("finish_project", project="p", faces=[20])
        self.assertIn("weapon.dagger", [g["entry"]["id"] for g in c.load(self.db, "pc")["gear"]])
        portable.validate(self.db)


if __name__ == "__main__":
    unittest.main()
