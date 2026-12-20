"""End-to-end native M8.1 item consumers on reviewed synthetic-prebound lots."""
from contextlib import closing
import json
import unittest

from engine import author, bindings, catalogue_integration as ci, catalogue_map, characters as c
from engine import encounter as e, equipment as eq, kernel as k, portable
from engine.perk_review import import_review
from test_m3 import Faces, HARM
import test_m4 as legacy
import test_m8_enchantments as bindings_fixture


def ref(key):
    return dict(id=key, version=1)


HEART = ref("enchant.steady_heart")
BAND = ref("enchant.deflection_band")
WARD = ref("enchant.ward_of_the_last_breath")
VESSELS = {
    HEART["id"]: ("item.work_tunic", "torso"),
    BAND["id"]: ("item.work_gloves", "gloves"),
    WARD["id"]: ("item.travel_cloak", "shoulders"),
}
HOUR = 3600


class Consumers(unittest.TestCase):
    setUp = bindings_fixture.Enchantments.setUp
    make = legacy.M4.make
    tx = legacy.M4.tx
    spawn = bindings_fixture.Enchantments.spawn

    def request(self, action):
        rev = k.state(self.db)["revision"]
        return dict(id=f"event-{rev}", expected_revision=rev, actions=[action])

    def run_action(self, op, faces=(), dm=False, actor="pc", public=True, **action):
        document = dict(op=op, **action)
        if actor is not None:
            document["actor"] = actor
        if public is not None:
            document["public"] = public
        request = self.request(document)
        return k.transact(self.db, request, Faces(faces), dm=dm)["outcomes"][0]

    def bind(self, binding, key="bound", actor="pc", *, location=None):
        sheet = c.load(self.db, actor)
        vessel, slot = VESSELS[binding["id"]]
        line = dict(entry=ref(vessel), lot=key, location=location or slot, count=1, enchants=[binding])
        if binding != HEART:
            line["energy"] = {binding["id"]: bindings.new_state(self.db)}
        sheet["gear"].append(line)
        self.store(actor, sheet)
        return dict(lot=key, binding=binding)

    def store(self, actor, sheet):
        sheet["carried_g"] = eq.mass(self.db, sheet)
        eq.validate(self.db, sheet)
        e.save(self.db, actor, sheet)

    def charge(self, binding, actor="pc", key="bound"):
        return bindings.energy_at(self.db, eq.lot(c.load(self.db, actor), key), binding)

    def pass_time(self, seconds):
        self.tx("advance", actor=None, public=None, seconds=seconds)

    def strike(self, item=None, faces=(), **changes):
        terms = dict(target="npc", reason="Synthetic test strike", weapon=None, skill="Unarmed",
                     attribute="STR", modifier=0, advantage=False, disadvantage=False, harm=dict(HARM, lethal=False))
        if item is not None:
            terms["reaction_item"] = item
        return self.run_action("attack", faces, **(terms | changes))

    def fear(self, claims, face=14, **declarations):
        return self.run_action("creature_ability", [] if face is None else [face], actor="wight", target="pc", ability="fear",
                               distance_m=5, visible=True, reason="Synthetic fear",
                               resistance=dict(trait_scopes=claims, **declarations), dm=True)

    def heart_claim(self, lot="bound"):
        return dict(source=HEART, purpose="resist_supernatural_fear", lot=lot)

    def populate(self):
        ci.import_population(self.db, self.ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")

    ROOT = bindings_fixture.ROOT

    def test_steady_heart_native_fear_and_duplicate_lots(self):
        self.populate()
        self.spawn("wight", "wight", "Synthetic wight")
        self.run_action("encounter", active=True, public=None)
        serial = c.load(self.db, "wight")["resources"]["mp"]
        self.assertTrue(self.fear([])["applied"])
        self.bind(ref("enchant.steady_heart"))
        self.bind(HEART, key="second")
        self.assertEqual(c.derived(self.db, c.load(self.db, "pc"))["arcane_load"], 4)
        before = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.run_action("creature_ability", actor="wight", target="pc", ability="fear", distance_m=5,
                            visible=True, reason="Untrusted fear claim",
                            resistance=dict(trait_scopes=[self.heart_claim()]))
        self.assertEqual(k.state(self.db)["revision"], before)
        self.assertFalse(self.fear([self.heart_claim()])["applied"])
        both = [self.heart_claim(), self.heart_claim("second")]
        self.assertTrue(self.fear(both, face=13)["applied"])  # +2, rather than +4
        wight = c.load(self.db, "wight")
        wight["resources"]["mp"] = serial
        self.store("wight", wight)
        with self.assertRaisesRegex(ValueError, "duplicate trait scope"):
            self.fear([both[0], both[0]])
        self.assertEqual(c.load(self.db, "wight")["resources"]["mp"], serial)
        with self.assertRaisesRegex(ValueError, "native cause"):
            self.run_action("character_check", dm=True, attribute="SPI", skill="Spiritual Attunement",
                            modifier=0, dc=16, stakes="Generic fear", context="resistance", against="fear",
                            circumstances="Supernatural fear (prose only)", trait_scopes=both)
        self.assertEqual(c.derived(self.db, c.load(self.db, "pc"))["arcane_load"], 4)
        sheet = c.load(self.db, "pc")
        eq.lot(sheet,"bound")["disabled"] = {HEART["id"]: "overload"}
        self.store("pc", sheet)
        self.assertEqual(c.derived(self.db, sheet)["arcane_load"], 4)
        with self.assertRaisesRegex(ValueError, "suppressed"):
            self.fear([both[0]])
        portable.validate(self.db)

    def test_steady_heart_keeps_distinct_sources_and_maxes_identical_magical_fear(self):
        self.populate()
        ci.import_production(self.db, self.ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        import_review(self.db, self.ROOT/"review/Caldris-Perks-v0.1.zip")
        self.spawn("wight", "wight", "Synthetic wight")
        self.bind(HEART)
        actor = c.load(self.db, "pc")
        perk = ref("perk.spi.inner_resolve")
        actor["stats"].update(SPI=1, INT=1)
        actor["perks"] = [perk]
        self.store("pc", actor)
        choices = catalogue_map.PERKS[perk["id"]]["checks"]
        perk_claim = dict(source=perk, purpose=next(iter(choices)))
        from engine.professions import consumable_effect
        from engine.creatures import resistance_terms
        quiet = consumable_effect(self.db,"pc",ref("consumable.quiet_mind"),"check:magical_fear",2,600)
        blessing = consumable_effect(self.db,"pc",ref("radiance.bless"),"check:resistance",1,600)
        terms = resistance_terms(self.db,"pc","SPI",16,dict(
            trait_scopes=[self.heart_claim(),perk_claim], effects=[quiet,blessing]),"fixture","fear","supernatural_fear")
        self.assertEqual(terms["modifier"], 5)  # strongest identical +2, distinct original perk +2 and Bless +1
        self.assertTrue(self.db.execute("select 1 from effect where id=?", (quiet,)).fetchone())
        self.assertFalse(self.db.execute("select 1 from effect where id=?", (blessing,)).fetchone())

    def test_steady_heart_native_refusal_and_restore(self):
        self.populate()
        self.spawn("wight", "wight", "Synthetic wight")
        self.bind(HEART, key="stowed", location="pouch")
        self.bind(HEART, key="intact")
        sheet = c.load(self.db,"pc")
        eq.lot(sheet,"intact")["condition"] = 0
        self.store("pc", sheet)
        self.run_action("encounter", active=True, public=None)
        for lot, reason in (("foreign", "unknown inventory lot"), ("stowed", "incompatible worn vessel"),
                            ("intact", "inactive or suppressed")):
            with self.subTest(lot=lot), self.assertRaisesRegex(ValueError, reason):
                self.fear([self.heart_claim(lot)], face=None)
        self.bind(HEART, key="working")
        self.fear([self.heart_claim("working")])
        tried = self.db.execute("select request,result from transaction_log order by revision desc limit 1").fetchone()
        archive = self.root/"steady.zip"
        receipt = portable.export(self.db, archive)
        portable.verified_restore(archive, self.root/"steady", receipt)
        with closing(k.connect(self.root/"steady/state.sqlite")) as restored:
            self.assertEqual(k.transact(restored, json.loads(tried["request"]), Faces([]), dm=True),
                             json.loads(tried["result"]))
            self.assertEqual(c.derived(restored, c.load(restored,"pc"))["arcane_load"],2)

    def test_deflection_recharges_spends_on_miss_and_replays_exactly(self):
        self.make("npc")
        reaction = self.bind(ref("enchant.deflection_band"), actor="npc")
        for seconds in (0, 8*HOUR-1):
            if seconds:
                self.pass_time(seconds)
            before = k.state(self.db)["revision"]
            with self.assertRaisesRegex(ValueError, "insufficient charges"):
                self.strike(reaction, [])
            self.assertEqual(k.state(self.db)["revision"], before)
        self.pass_time(1)
        self.assertEqual(self.charge(BAND,"npc")["charges"], 1)
        self.pass_time(28*HOUR)
        capped = self.charge(BAND,"npc")
        self.assertEqual((capped["charges"],capped["elapsed"]),(3,0))
        with self.assertRaisesRegex(ValueError,"native event"):
            self.run_action("activate_binding",actor="npc",**reaction)
        with self.assertRaisesRegex(ValueError, "only one"):
            self.strike(reaction, [], reaction="dodge")
        out = self.strike(reaction, [1])
        self.assertEqual((out["hit"],out["reaction"]["defense"],out["rolls"][0]["dc"]),(False,2,12))
        self.assertEqual(self.charge(BAND,"npc")["charges"], 2)
        row = self.db.execute("select request,result from transaction_log order by revision desc limit 1").fetchone()
        path = self.root/"deflect.zip"
        receipt = portable.export(self.db, path)
        portable.verified_restore(path, self.root/"deflect", receipt)
        with closing(k.connect(self.root/"deflect/state.sqlite")) as restored:
            self.assertEqual(k.transact(restored, json.loads(row["request"]), Faces([])), json.loads(row["result"]))
            npc = c.load(restored, "npc")
            self.assertEqual(bindings.energy_at(restored, eq.lot(npc,"bound"), BAND)["charges"],2)

    def test_deflection_reaction_budget_and_weapon_validation(self):
        self.make("npc")
        self.make("other")
        reaction = self.bind(BAND, actor="npc")
        self.pass_time(24*HOUR)
        self.run_action("start_battle", [20,12,4], actor=None, actors=["pc","other","npc"], dm=True)
        attack = dict(target="npc", reason="Synthetic test", weapon=None, skill="Unarmed",
                      attribute="STR", modifier=0, advantage=False, disadvantage=False, harm=dict(HARM),
                      reaction_item=reaction)
        self.run_action("attack", [1], **attack)
        self.run_action("end_turn")
        snapshot = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError,"reaction spent"):
            self.run_action("attack", actor="other", **attack)
        self.assertEqual(k.state(self.db)["revision"],snapshot)
        self.assertEqual(self.charge(BAND,"npc")["charges"],2)

    def test_deflection_physical_spell_and_nonphysical_refusal(self):
        self.make("npc")
        reaction = self.bind(BAND, actor="npc")
        self.pass_time(8*HOUR)
        physical, magical = ref("flame.fire_lash"), ref("umbra.dread")
        sheet = c.load(self.db, "pc")
        sheet["spells"] = [physical, magical]
        self.store("pc", sheet)
        def cast(spell, faces):
            requirements = catalogue_map.SPELLS[spell["id"]]["program"]["requirements"]
            return self.run_action("cast", faces, target="npc", spell=spell, distance_m=2, requirements=requirements,
                                   vitality=False, harm=dict(HARM, lethal=False), reaction_item=reaction)
        if catalogue_map.SPELLS[magical["id"]]["program"]["resolve"] != "physical":
            with self.assertRaisesRegex(ValueError, "ineligible item reaction"):
                cast(magical, [])
            self.assertEqual(self.charge(BAND,"npc")["charges"],1)
        result = cast(physical, [1])
        self.assertFalse(result["applied"])
        self.assertEqual(result["reaction"]["defense"],2)
        self.assertEqual(self.charge(BAND,"npc")["charges"],0)

    def test_ward_uses_one_charge_on_lethal_transition_without_healing_or_reaction(self):
        self.make("npc")
        self.bind(ref("enchant.ward_of_the_last_breath"))
        self.pass_time(24*HOUR-1)
        self.assertEqual(self.charge(WARD)["charges"],0)
        self.pass_time(1)
        self.bind(WARD, key="unworn", location="carried")
        args = dict(target="pc", reason="Synthetic lethal fall", category="traumatic",
                    count=0, sides=6, flat=31, harm=dict(HARM))
        self.run_action("trauma", actor="npc", **args)
        actor = c.load(self.db,"pc")
        self.assertEqual((actor["life"],actor["resources"]["hp"],self.charge(WARD)["charges"]),("stable",0,0))
        self.assertFalse(self.db.execute("select 1 from survival where actor='pc'").fetchone())
        self.run_action("trauma", actor="npc", **args)
        self.assertEqual(c.load(self.db,"pc")["life"],"dying")
        self.assertTrue(self.db.execute("select 1 from survival where actor='pc'").fetchone())
        portable.validate(self.db)

    def test_ward_does_not_prevent_instant_death(self):
        self.make("npc")
        self.bind(WARD)
        self.pass_time(24*HOUR)
        self.run_action("trauma", actor="npc", target="pc", reason="Synthetic overkill", category="traumatic",
                        count=0, sides=6, flat=100, harm=dict(HARM,overkill=True))
        self.assertEqual((c.load(self.db,"pc")["life"], self.charge(WARD)["charges"]),("dead",1))

    def test_ward_declared_dying_and_equipping_while_dying(self):
        self.make("npc")
        self.bind(WARD, location="carried")
        self.pass_time(24*HOUR)
        decisive = dict(target="pc", reason="Synthetic decisive result", defenseless=True, feasible=True,
                        unprotected=True, uncertainty=False, outcome="dying")
        self.run_action("decisive", actor="npc", **decisive)
        self.assertEqual(c.load(self.db,"pc")["life"],"dying")
        actor = c.load(self.db,"pc")
        eq.lot(actor,"bound")["location"] = "shoulders"
        self.store("pc", actor)
        # A wardrobe mutation alone, or an already-dying status, is not an eligible trigger.
        self.assertFalse(bindings.on_dying(self.db, actor, "decisive_dying"))
        self.assertEqual(self.charge(WARD)["charges"],1)
        self.run_action("stabilize", [20], actor="npc", target="pc", dc=10, binary="threshold")
        result = self.run_action("decisive", actor="npc", **decisive)
        self.assertEqual((result["life"], self.charge(WARD)["charges"]),("stable",0))

    def test_charge_time_settles_at_break_and_does_not_catch_up_afterward(self):
        self.make("npc")
        self.bind(BAND, actor="npc")
        self.pass_time(7*HOUR)
        self.run_action("wear_item", actor="npc", lot="bound", points=15, event="impact")
        self.run_action("wear_item", actor="npc", lot="bound", points=15, event="impact")
        self.assertEqual(eq.lot(c.load(self.db,"npc"),"bound")["condition"],0)
        self.pass_time(24*HOUR)
        self.assertEqual((self.charge(BAND,"npc")["charges"],self.charge(BAND,"npc")["elapsed"]),(0,7*HOUR))
        with self.assertRaisesRegex(ValueError,"inactive"):
            self.strike(dict(lot="bound",binding=BAND))
        portable.validate(self.db)

    def test_legal_repair_preserves_partial_recharge(self):
        self.bind(BAND)
        self.pass_time(7*HOUR)
        self.run_action("wear_item", lot="bound", points=12, event="impact")
        data = next(row for row in legacy.records() if row["id"]=="fixture.repair")
        data["id"] = "fixture.repair_gloves"
        data["data"]["production"]["vessel_entry"] = ref("item.work_gloves")
        author.author_import(self.db, [data])
        recipe = ref(data["id"])
        self.run_action("learn_recipe", recipe=recipe, source="Synthetic repair instruction")
        self.run_action("start_project", recipe=recipe, project="repair", station="fixture.equipment",
                        quality="standard", batch=1, vessel="bound")
        self.run_action("work_project", project="repair", seconds=60)
        self.run_action("finish_project", [20], project="repair")
        self.assertEqual(eq.lot(c.load(self.db,"pc"),"bound")["condition"],3000)
        self.assertEqual((self.charge(BAND)["charges"], self.charge(BAND)["elapsed"]),(0,7*HOUR+60))
        self.pass_time(HOUR-60)
        self.assertEqual((self.charge(BAND)["charges"], self.charge(BAND)["elapsed"]),(1,0))
