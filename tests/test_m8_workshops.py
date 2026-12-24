"""M8 section 1: alchemy entries without their own evidence, every workshop type as a DM-introduced fixed facility, and
the same facility route in an activated real-mode save."""
import unittest

import test_beta_activation
import test_m8_stream_b as helpers
from engine import catalogue_map as cm, characters as c, equipment as eq, kernel as k, portable, professions
from engine import quantities as q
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
                start = dict(actor=who, project="p", recipe=recipe, quality="standard", batch=1)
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


class RealModeWorkshop(test_beta_activation.Activation):
    """The route in an activated real-mode save. The operator needs a sheet, and nothing supplies the ingredients."""
    for _name in [n for n in dir(test_beta_activation.Activation) if n.startswith("test_")]:
        locals()[_name] = None
    del _name

    def test_a_workshop_opens_and_only_the_ingredients_are_missing(self):
        self.activate()
        place = self.create("pc", self.doc())["place"]
        shop = dict(op="introduce_facility", id="smithy", type=ref("forge"), place=place, operator="smith",
                    grade="basic", batch_limit=1, slots=1, operational=True)
        with self.assertRaises(ValueError):
            self.tx("no-operator", [shop], dm=True)                      # a canon NPC or a name is not a sheet
        self.create("smith", self.doc())
        with self.assertRaisesRegex(ValueError, "DM"):
            self.tx("player-shop", [shop])
        self.tx("shop", [shop], dm=True)
        self.tx("permit", [dict(op="grant_facility", id="permit", facility="smithy", principal="pc", grantor="smith",
                                begins=0)], dm=True)
        recipe = ref("recipe.weapon.dagger")
        self.tx("learn", [dict(op="learn_recipe", actor="pc", recipe=recipe, source="The smith", public=True)])
        with self.assertRaisesRegex(ValueError, "insufficient usable ingredients"):
            self.tx("start", [dict(op="start_project", actor="pc", project="p", recipe=recipe, quality="standard",
                                   batch=1, station=dict(kind="fixed", id="smithy", type=ref("forge"), grant="permit"),
                                   public=True)])
        portable.validate(self.db)


if __name__ == "__main__":
    unittest.main()
