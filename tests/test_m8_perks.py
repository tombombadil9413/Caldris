"""M8C tranche 1: the 150 pinned catalogue perks, their executable facets and the shared trait-scope resolver.

Every test uses a disposable synthetic save with the real review archive imported through the native importer."""
import copy
import json
import unittest
from pathlib import Path
from zipfile import ZipFile
import test_m3
from test_m3 import Faces, HARM
from engine import catalogue_map as cm, characters as c, encounter as e, kernel as k, portable, views
from engine.perk_review import import_review

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "review/Caldris-Perks-v0.1.zip"
ZERO = dict.fromkeys(c.ATTRIBUTES, 0)


def perk(key):
    return {"id": "perk." + key, "version": 1}


def rows():
    with ZipFile(ARCHIVE) as z:
        return json.loads(z.read("Caldris_6.0_Perk_Catalogue_v0.1.json"))["records"]


class Perks(test_m3.M3):
    for _name in [n for n in dir(test_m3.M3) if n.startswith("test_")]:
        locals()[_name] = None                       # this suite's own tests only

    def setUp(self):
        super().setUp()
        import_review(self.db, ARCHIVE)

    def dm(self, action, faces=()):
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"dm-{rev}", expected_revision=rev, actions=[action]), Faces(faces), dm=True)["outcomes"][0]

    def buy(self, who, key):
        return self.op(dict(op="buy_perk", actor=who, entry=perk(key)))

    def hero(self, who="pc", stats=None, level=1, **kw):
        """A Kindled character with no starting perk; stats are natural and within the creation budget."""
        self.make(who, perks=[], level=level, stats=stats or ZERO | {"INT": 2}, **kw)

    def grow(self, who, xp, **raise_):
        """Real advancement: award XP, then spend attribute points (never a fixture write)."""
        self.op(dict(op="award_xp", actor=who, amount=xp, source=f"{who}-xp-{xp}", reason="Synthetic advancement"))
        for attribute, points in raise_.items():
            self.op(dict(op="raise_attribute", actor=who, attribute=attribute, points=points))

    def check(self, who, skill, attribute, scopes, faces=(10,), dm=True, **kw):
        a = dict(op="character_check", actor=who, attribute=attribute, skill=skill, modifier=0, dc=10,
                 stakes="Synthetic stakes", public=True, trait_scopes=scopes, **kw)
        if dm:
            return self.dm(a, faces)
        return self.op(a, faces)


class Coverage(Perks):
    def test_every_catalogue_row_is_pinned_mapped_and_classified(self):
        source = rows()
        self.assertEqual(len(source), 150)
        self.assertEqual(set(cm.PERKS), {r["id"] for r in source})
        for r in source:
            data = c.record(self.db, perk(r["id"][5:]), {"perk"})
            self.assertEqual(data["review_source"], r)
            prog = cm.perk_program(perk(r["id"][5:]), data)
            self.assertIs(prog, cm.PERKS[r["id"]])
            self.assertTrue(prog["maxima"] or prog["checks"] or prog["effects"] or prog["pending"] or prog["blocked"], r["id"])
            self.assertTrue(set(prog["pending"].values()) <= set(cm.PERK_PENDING))
            self.assertTrue(set(prog["blocked"].values()) <= set(cm.PERK_BLOCKED))
            for scope in prog["checks"].values():
                self.assertTrue(scope["skills"] == ("any",) or set(scope["skills"]) <= set(c.SKILLS), r["id"])
                self.assertTrue(set(scope["contexts"]) <= {"active", "resistance"})
                self.assertTrue(set(scope["excludes"]) <= set(cm.PERKS))
        counts = {}
        for prog in cm.PERKS.values():
            counts[cm.perk_status(prog)] = counts.get(cm.perk_status(prog), 0) + 1
        self.assertEqual(counts, {"complete": 81, "partial": 14, "pending": 33, "blocked": 22})   # Stream A magic perks (M8.3: 77/11/38/24)

    def test_a_changed_catalogue_row_fails_closed(self):
        data = copy.deepcopy(c.record(self.db, perk("vit.hardy"), {"perk"}))
        data["review_source"]["effect_text"] = "Increase maximum HP by 60."
        with self.assertRaisesRegex(ValueError, "needs mapping review"):
            cm.perk_program(perk("vit.hardy"), data)
        with self.assertRaisesRegex(ValueError, "needs mapping review"):
            cm.perk_program({"id": "perk.vit.hardy", "version": 2}, c.record(self.db, perk("vit.hardy"), {"perk"}))
        other = copy.deepcopy(c.record(self.db, perk("vit.hardy"), {"perk"}))
        other["review_source"]["id"] = "perk.vit.deep_reserves"
        with self.assertRaisesRegex(ValueError, "needs mapping review"):
            cm.perk_program(perk("vit.deep_reserves"), other)                   # a row cannot borrow a program
        # Native fixture perks without a catalogue row keep their authored bonuses.
        self.assertIsNone(cm.perk_program(test_m3.ref("perk"), c.record(self.db, test_m3.ref("perk"), {"perk"})))


class Purchase(Perks):
    def test_purchase_checks_every_authored_requirement_before_any_change(self):
        self.hero(stats=ZERO | {"INT": 2})                                       # VIT 0, Kindled
        before = c.load(self.db, "pc")
        with self.assertRaisesRegex(ValueError, "natural prerequisite unmet"):
            self.buy("pc", "vit.hardy")
        # Effective VIT from a modifier does not satisfy a natural minimum (XIV).
        self.dm(dict(op="fixture_modifier", actor="pc", source="synthetic tonic", adjustment={"VIT": 3}))
        with self.assertRaisesRegex(ValueError, "natural prerequisite unmet"):
            self.buy("pc", "vit.hardy")
        self.dm(dict(op="fixture_modifier", actor="pc", source="synthetic tonic", adjustment={}))
        with self.assertRaisesRegex(ValueError, "missing or circular perk prerequisite"):
            self.buy("pc", "vit.iron_constitution")
        with self.assertRaisesRegex(ValueError, "not yet executable"):
            self.buy("pc", "int.well_read")                                       # pending: no consumer yet
        self.assertEqual(c.load(self.db, "pc"), before)
        self.buy("pc", "int.clinical_eye")
        self.buy("pc", "int.field_scholar")
        with self.assertRaisesRegex(ValueError, "not yet executable"):
            self.buy("pc", "int.archivist")                                       # partial: one facet pending
        self.make("brute", perks=[], aptitude="Unkindled", affinities=[], spells=[],
                  stats=ZERO | {"SPI": 1, "INT": 1}, skill_ranks={"Medicine": 1})
        with self.assertRaisesRegex(ValueError, "perk aptitude unmet"):
            self.buy("brute", "spi.mana_well")
        self.assertEqual(self.buy("brute", "spi.arcane_vessel")["perk_points"], 2)    # "available to Unkindled"

    def test_points_duplicates_retry_and_resource_maxima(self):
        self.hero(stats=ZERO | {"VIT": 1, "INT": 1})
        hp = c.load(self.db, "pc")["resources"]["hp"]
        out = self.buy("pc", "vit.hardy")
        self.assertEqual(out["perk_points"], 2)
        sheet = c.sheet(self.db, "pc")
        self.assertEqual(sheet["maxima"]["hp"], 28 + 6)
        self.assertEqual(sheet["resources"]["hp"], hp)                              # a maximum change, not healing
        with self.assertRaisesRegex(ValueError, "duplicate selection"):
            self.buy("pc", "vit.hardy")
        rev = k.state(self.db)["revision"]
        action = dict(op="buy_perk", actor="pc", entry=perk("vit.deep_reserves"))
        first = k.transact(self.db, dict(id="buy-1", expected_revision=rev, actions=[action]), Faces([]))
        again = k.transact(self.db, dict(id="buy-1", expected_revision=rev, actions=[action]), Faces([]))
        self.assertEqual(first, again)                                              # exact retry: one purchase
        self.assertEqual(c.load(self.db, "pc")["perks"].count(perk("vit.deep_reserves")), 1)
        self.assertEqual(c.sheet(self.db, "pc")["maxima"]["sp"], 15 + 4)
        self.buy("pc", "vit.resilient")
        with self.assertRaisesRegex(ValueError, "insufficient perk points"):
            self.buy("pc", "vit.weathered")
        self.assertEqual(c.derived(self.db, c.load(self.db, "pc"))["perk_points"], 0)

    def test_capacity_carry_mana_and_concentration_slots(self):
        self.hero(stats=ZERO | {"SPI": 1, "STR": 1})
        old = c.derived(self.db, c.load(self.db, "pc"))
        self.buy("pc", "spi.arcane_vessel"); self.buy("pc", "str.powerful_build"); self.buy("pc", "spi.mana_well")
        view = c.derived(self.db, c.load(self.db, "pc"))
        self.assertEqual((view["arcane_capacity"], view["carry_kg"], view["maxima"]["mp"]),
                         (old["arcane_capacity"] + 4, old["carry_kg"] + 20, old["maxima"]["mp"] + 6))
        self.assertEqual((old["arcane_capacity"], old["maxima"]["mp"]), (13, 16))
        self.grow("pc", 250 * 4 * 3, SPI=2)                                       # level 4, natural SPI 3
        for key in ("spi.deep_capacity", "spi.steady_mind", "spi.dual_focus"):
            self.buy("pc", key)
        actor = c.load(self.db, "pc")
        self.assertEqual(c.derived(self.db, actor)["arcane_capacity"], 19 + 4 + 6)
        self.assertEqual(c.perk_bonuses(self.db, actor["perks"])["extra_concentration"], 1)


class Scopes(Perks):
    def test_claimed_scope_is_verified_and_dm_only(self):
        self.hero(stats=ZERO | {"CHA": 1, "INT": 1})
        self.buy("pc", "cha.silver_tongue")
        talk = [dict(source=perk("cha.silver_tongue"), purpose="genuine conversation")]
        out = self.check("pc", "Persuasion", "CHA", talk, [10])
        self.assertEqual(out["total"], 10 + 1 + 2)
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.check("pc", "Persuasion", "CHA", talk, [10], dm=False)
        with self.assertRaisesRegex(ValueError, "does not cover this skill"):
            self.check("pc", "Deception", "CHA", talk)
        with self.assertRaisesRegex(ValueError, "no such trait scope"):
            self.check("pc", "Persuasion", "CHA", [dict(source=perk("cha.silver_tongue"), purpose="anything")])
        with self.assertRaisesRegex(ValueError, "trait not held"):
            self.check("pc", "Deception", "CHA", [dict(source=perk("cha.liars_face"),
                                                       purpose="communicate a deliberate falsehood")])
        with self.assertRaisesRegex(ValueError, "duplicate trait scope"):
            self.check("pc", "Persuasion", "CHA", talk + talk)
        self.assertEqual(self.check("pc", "Persuasion", "CHA", [], [10])["total"], 11)    # no claim, no bonus

    def test_resistance_scopes_respect_attribute_and_stacking_rules(self):
        self.hero(stats=ZERO | {"VIT": 1, "INT": 1})
        self.grow("pc", 250 * 4 * 3, VIT=2)                                      # natural VIT 3, level 4: 6 points
        for key in ("vit.resilient", "vit.weathered", "vit.iron_constitution"):
            self.buy("pc", key)
        res = dict(context="resistance", circumstances="Synthetic exposure")
        hazard = dict(source=perk("vit.resilient"), purpose="environmental hazard")
        ambient = dict(source=perk("vit.weathered"), purpose="harmful ambient heat or cold")
        sick = dict(source=perk("vit.iron_constitution"), purpose="disease, infection or poison")
        base = self.check("pc", "Endurance", "VIT", [], [10], **res)["total"]
        self.assertEqual(self.check("pc", "Endurance", "VIT", [hazard], [10], **res)["total"], base + 2)
        self.assertEqual(self.check("pc", "Endurance", "VIT", [hazard, ambient], [10], **res)["total"], base + 3)  # capped
        self.assertEqual(self.check("pc", "Endurance", "VIT", [hazard, sick], [10], **res)["total"], base + 3)     # replaces
        with self.assertRaisesRegex(ValueError, "does not cover this attribute"):
            self.check("pc", "Athletics", "STR", [hazard], **res)
        with self.assertRaisesRegex(ValueError, "does not cover this kind of check"):
            self.check("pc", "Endurance", "VIT", [hazard], [10])                  # an active check, not resistance

    def test_highest_applies_between_excluding_perks_and_advantage_grants(self):
        self.hero(stats=ZERO | {"CHA": 3, "INT": -1}, level=4)
        for key in ("cha.merchants_eye", "cha.bargain_broker", "cha.silver_tongue", "cha.negotiator"):
            self.buy("pc", key)
        eye = dict(source=perk("cha.merchants_eye"), purpose="appraise goods, evaluate offers or spot an anomalous price")
        broker = dict(source=perk("cha.bargain_broker"), purpose="negotiate actual transaction terms")
        self.assertEqual(self.check("pc", "Commerce", "CHA", [eye, broker], [10])["total"], 10 + 3 + 2)  # not 4
        deal = dict(source=perk("cha.negotiator"), purpose="negotiated agreement with a declared real concession")
        out = self.check("pc", "Persuasion", "CHA", [deal], [4, 15])
        self.assertEqual(out["selected"], 15)                                     # advantage: the higher face


class Automatic(Perks):
    def test_triple_focus_slots_and_steady_mind_on_each_d05_roll(self):
        self.hero(stats=ZERO | {"SPI": 3, "INT": -1}, level=4)
        self.grow("pc", 250 * 4 * 3 + 2, SPI=2)                                   # natural SPI 5
        for key in ("spi.steady_mind", "spi.dual_focus", "spi.triple_focus"):
            self.buy("pc", key)
        for who in ("a", "b", "x"):
            self.make(who, perks=[])
        for who in ("a", "b", "x"):
            self.cast(test_m3.WARD, who)
        self.assertEqual(len(e.maintained(self.db, "pc")), 3)
        with self.assertRaisesRegex(ValueError, "choose concentration to dismiss"):
            self.cast(test_m3.WARD, "pc")                                         # three slots, never a fourth
        rolls = e.Rolls(Faces([20, 20, 20, 20]))
        e.damage(self.db, "pc", c.load(self.db, "pc"), 4, "slashing", HARM, rolls)
        held = [r for r in rolls.records if r["terms"]["stakes"] == "Maintain concentration"]
        self.assertEqual([r["terms"]["modifier"] for r in held], [2, 2, 2])      # one roll each, Steady Mind +2

    def test_injury_and_concentration_bonuses_apply_to_the_shared_rolls(self):
        self.hero(stats=ZERO | {"VIT": 1, "INT": 1})
        self.buy("pc", "vit.resilient")
        actor = c.load(self.db, "pc")
        rolls = e.Rolls(Faces([12]))
        e.damage(self.db, "pc", actor, 20, "slashing", HARM, rolls)             # half of max HP: injury check
        test = rolls.records[-1]
        self.assertEqual((test["result"]["faces"], test["terms"]["modifier"], test["result"]["total"]), ([12], 2, 15))
        self.assertNotIn("injuries", actor)                                        # 12+1+2 meets DC 15

    def test_rest_recovery_rounds_each_perk_and_mana_regeneration(self):
        self.hero(stats=ZERO | {"VIT": 3, "INT": -1}, level=4)
        self.grow("pc", 250 * 6 * 5, VIT=4)                                       # level 6, natural VIT 7
        for key in ("vit.hardy", "vit.rapid_recovery", "vit.seasoned_body"):
            self.buy("pc", key)
        maximum = c.sheet(self.db, "pc")["maxima"]["hp"]
        self.assertEqual(maximum, 24 + 28 + 6)
        current = c.load(self.db, "pc")["resources"]["hp"]
        self.assertEqual(current, 24 + 4 * 3)                                     # creation HP; later perks do not heal
        self.op(dict(op="spend_resource", actor="pc", pool="hp", amount=current - 1, reason="Synthetic exhaustion"))
        self.op(dict(op="rest", actor="pc", seconds=28800, safe=True))
        # 29 ordinary + floor(58 x 15%) 8 + floor(58 x 10%) 5; a pooled 25% would give 14, not 13.
        self.assertEqual(c.load(self.db, "pc")["resources"]["hp"], 1 + 29 + 8 + 5)

    def test_mana_recovery_and_font_add_to_hourly_regeneration(self):
        self.hero(stats=ZERO | {"SPI": 3, "INT": -1}, level=4)
        self.grow("pc", 250 * 4 * 3 + 1, SPI=2)                                   # natural SPI 5
        for key in ("spi.mana_well", "spi.mana_recovery", "spi.font_of_power"):
            self.buy("pc", key)
        self.assertEqual(c.sheet(self.db, "pc")["maxima"]["mp"], 32 + 6 + 8)
        current = c.load(self.db, "pc")["resources"]["mp"]
        self.op(dict(op="spend_resource", actor="pc", pool="mp", amount=current - 1, reason="Synthetic casting"))
        self.op(dict(op="rest", actor="pc", seconds=3600, safe=True))
        self.assertEqual(c.load(self.db, "pc")["resources"]["mp"], 1 + (2 + 2 * 2) + 2 + 1)   # SPI 5: 6, +2, +1

    def test_fleetfoot_raises_the_base_battle_allowance(self):
        self.hero(stats=ZERO | {"AGI": 1, "INT": 1})
        self.make("other", perks=[])
        self.buy("pc", "agi.fleetfoot")
        self.op(dict(op="start_battle", actors=["pc", "other"], tie_order=["pc", "other"], public=True), [19, 1])
        with self.assertRaises(ValueError):
            self.op(dict(op="move", actor="pc", meters=14, public=True))
        self.assertEqual(self.op(dict(op="move", actor="pc", meters=13, public=True))["moved_m"], 13)


class Respec(Perks):
    def test_dependency_cascade_refund_and_tree_projection(self):
        self.hero(stats=ZERO | {"VIT": 3, "INT": -1}, level=4)
        self.buy("pc", "vit.resilient"); self.buy("pc", "vit.iron_constitution")
        tree = {p["entry"]["id"]: p for p in views.view(self.db, dict(view="perk_tree", viewer="pc"))["data"]["perks"]}
        self.assertEqual(len(tree), 150 + 1)                                       # the native fixture perk too
        self.assertEqual(tree["perk.vit.resilient"]["state"], "learned")
        self.assertEqual(tree["perk.vit.hardy"]["state"], "available")
        self.assertEqual(tree["perk.int.well_read"]["state"], "locked")
        self.assertIn("not yet executable", tree["perk.int.well_read"]["reasons"])
        self.assertIn("natural attribute below minimum", tree["perk.str.armor_breaker"]["reasons"])
        text = views.view(self.db, dict(view="perk_tree", viewer="pc", args=dict(tree="VIT")))["text"]
        self.assertIn("Iron Constitution [VIT tier 2] · learned · cost 1", text)
        self.assertIn("Requires: Resilient (learned)", text)
        self.assertNotIn("Hardy [STR", text)
        self.dm(dict(op="award_xp", actor="pc", amount=1, source="pc-coin", reason="Synthetic"))
        actor = c.load(self.db, "pc")
        actor["copper"] = 10 ** 6
        self.db.execute("update actor set document=? where id='pc'", (k.encode(actor),))  # synthetic funds only
        plan = c.respec_plan(self.db, actor, dict(mode="individual", remove=[perk("vit.resilient")]), "pc")
        self.assertEqual((plan["removed"], plan["refunded_points"]), ([perk("vit.resilient"), perk("vit.iron_constitution")], 2))
        with self.assertRaisesRegex(ValueError, "complete cascade quote"):
            self.op(dict(op="respec", actor="pc", plan=dict(mode="individual", remove=[perk("vit.resilient")]),
                         accept_price_c=plan["price_c"]))
        self.op(dict(op="respec", actor="pc", plan=dict(mode="individual", remove=[perk("vit.resilient")]),
                     accept_price_c=plan["price_c"], confirmed_quote=plan))
        self.assertEqual(c.load(self.db, "pc")["perks"], [])
        self.assertEqual(c.derived(self.db, c.load(self.db, "pc"))["perk_points"], 6)

    def test_creation_and_restore_keep_the_same_perks_and_maxima(self):
        self.op(dict(op="edit_draft", actor="x", changes={**test_m3.draft(), "gear": [], "spells": [],
                                                          "perks": [perk("int.well_read")],
                                                          "stats": ZERO | {"VIT": 1, "INT": 1}}))
        self.assertEqual(c.draft_view(self.db, "x")["invalid"], "perk not yet executable")
        self.make("pc", perks=[perk("vit.hardy"), perk("int.analyze")], stats=ZERO | {"VIT": 1, "INT": 1})
        self.assertEqual(c.sheet(self.db, "pc")["maxima"]["hp"], 34)
        self.assertEqual(c.sheet(self.db, "pc")["resources"]["hp"], 34)            # starts at its maxima
        portable.export(self.db, self.root / "p.zip")
        portable.restore(self.root / "p.zip", self.root / "r")
        other = k.connect(self.root / "r" / "state.sqlite")
        self.addCleanup(other.close)
        self.assertEqual(c.sheet(other, "pc")["maxima"], c.sheet(self.db, "pc")["maxima"])


MAXIMA = {"hp": ("maxima", "hp"), "sp": ("maxima", "sp"), "mp": ("maxima", "mp"), "carry_kg": ("carry_kg",),
          "capacity": ("arcane_capacity",)}


class Entries(Perks):
    """Per entry: qualify a fresh character through real advancement, buy the prerequisite closure, then
    exercise every executable facet with a positive and a negative control."""

    def qualify(self, who, key):
        data = c.record(self.db, {"id": key, "version": 1}, {"perk"})
        closure, todo = [], [{"id": key, "version": 1}]
        while todo:
            ref = todo.pop()
            if ref not in closure:
                closure.append(ref)
                todo += c.record(self.db, ref, {"perk"})["prerequisites"]
        need = {}
        for ref in closure:
            for attr, v in c.record(self.db, ref, {"perk"})["natural_minima"].items():
                need[attr] = max(need.get(attr, -3), v)
        kindled = any(c.record(self.db, r, {"perk"}).get("aptitude") == "Kindled" for r in closure)
        level = max(1, sum(need.values()) - 1, len(closure) - 2)
        self.make(who, perks=[], stats=dict(ZERO), spells=[], skill_ranks={},
                  **({} if kindled else dict(aptitude="Unkindled", affinities=[])))
        if level > 1:
            self.op(dict(op="award_xp", actor=who, amount=250 * level * (level - 1), source=who + "-xp", reason="Synthetic"))
        for attr, v in need.items():
            self.op(dict(op="raise_attribute", actor=who, attribute=attr, points=v))
        for ref in sorted(closure, key=lambda r: c.record(self.db, r, {"perk"})["review_source"]["tier"]):
            self.op(dict(op="buy_perk", actor=who, entry=ref))
        return cm.PERKS[key]

    def test_every_purchasable_entry_and_its_facets(self):
        PURCHASABLE = (
            "perk.str.powerful_build", "perk.agi.fleetfoot", "perk.agi.light_fingers", "perk.agi.surefooted",
            "perk.agi.silent_step", "perk.vit.hardy", "perk.vit.deep_reserves", "perk.vit.resilient", "perk.vit.weathered",
            "perk.vit.rapid_recovery", "perk.vit.iron_constitution", "perk.vit.seasoned_body", "perk.vit.survivors_instinct",
            "perk.int.analyze", "perk.int.clinical_eye", "perk.int.field_scholar", "perk.spi.mana_well", "perk.spi.steady_mind",
            "perk.spi.arcane_vessel", "perk.spi.inner_resolve", "perk.spi.attuned_sense", "perk.spi.mana_recovery",
            "perk.spi.dual_focus", "perk.spi.deep_capacity", "perk.spi.font_of_power", "perk.spi.triple_focus",
            "perk.cha.silver_tongue", "perk.cha.liars_face", "perk.cha.merchants_eye", "perk.cha.inspiring_presence",
            "perk.cha.stagecraft", "perk.cha.intimidating_bearing", "perk.cha.negotiator", "perk.cha.bargain_broker",
            "perk.cha.measured_threat", "perk.agi_int.surgical_precision", "perk.agi_cha.infiltrator",
            "perk.vit_int.master_physician", "perk.vit_spi.templar", "perk.int_cha.statesman", "perk.spi_cha.hierophant",
            # M8.1 perk tranche: native effect consumers (tests/test_m81_perk_tranche.py)
            "perk.str.heavy_hitter", "perk.str.iron_grip", "perk.str.forceful_blow", "perk.str.armor_breaker",
            "perk.str.sweeping_strike", "perk.str.wrestling_expert", "perk.str.brutal_critical", "perk.agi.marksmans_eye",
            "perk.agi.deadeye", "perk.agi.escape_artist", "perk.agi.longshot", "perk.vit.long_haul",
            "perk.vit.efficient_exertion", "perk.int.methodical_craftsman", "perk.int.steady_hands", "perk.int.clinical_authority",
            "perk.spi.blood_channel", "perk.spi.blood_mastery", "perk.str_vit.juggernaut",
            # M8.2 limited-use lifecycle (tests/test_m82_limited_use.py) and the chain Quick Draw unlocks
            "perk.vit.second_wind", "perk.vit.hold_the_line", "perk.vit.immovable", "perk.vit.refuse_death",
            "perk.vit.indomitable", "perk.vit.unflagging", "perk.str.relentless_assault", "perk.agi.quick_draw",
            "perk.agi.precision_strike", "perk.agi.dual_weapon_expert", "perk.agi.opportunist", "perk.spi.mana_nexus",
            "perk.spi.reservoir_keeper")   # Stream A
        LOCKED_BY_PREREQUISITE = ("perk.int.living_index", "perk.cha.master_manipulator",
                                  "perk.agi_vit.trailblazer", "perk.int.master_artisan",
                                  "perk.str.siegebreaker",   # M8.3: its prerequisite Laborer's Strength is pending
                                  # Stream A: Experimental Mind keeps a blocked mundane-research facet
                                  "perk.int.spell_architect", "perk.int.arcane_innovator", "perk.int_spi.archmage")
        self.assertEqual({k for k, p in cm.PERKS.items() if cm.perk_status(p) == "complete"},
                         set(PURCHASABLE) | set(LOCKED_BY_PREREQUISITE))
        for i, key in enumerate(PURCHASABLE):
            with self.subTest(key):
                who = f"e{i}"
                prog = self.qualify(who, key)
                actor = c.load(self.db, who)
                self.assertIn({"id": key, "version": 1}, actor["perks"])
                bonus = c.perk_bonuses(self.db, actor["perks"])
                for facet, amount in prog["maxima"].items():
                    self.assertGreaterEqual(bonus[facet], amount)
                for facet, value in prog["effects"].items():
                    self.assertIn(value, c.perk_effects(self.db, actor)[facet])
                for purpose, scope in prog["checks"].items():
                    skill = scope["skills"][0] if scope["skills"] != ("any",) else "Athletics"
                    attribute = (scope["attributes"] or ("INT",))[0]
                    extra = {} if scope["contexts"][0] == "active" else dict(context="resistance", circumstances="Synthetic")
                    claim = [dict(source={"id": key, "version": 1}, purpose=purpose)]
                    plain = self.check(who, skill, attribute, [], [7, 13], **extra)
                    out = self.check(who, skill, attribute, claim, [7, 13], **extra)
                    if scope["grant"] == "advantage":
                        self.assertEqual((plain["selected"], out["selected"]), (7, 13))
                    else:
                        self.assertEqual(out["total"] - plain["total"], scope["amount"])
                    if scope["skills"] != ("any",):
                        wrong = next(s for s in c.SKILLS if s not in scope["skills"] and s != "Armor Handling")
                        with self.assertRaisesRegex(ValueError, "does not cover"):
                            self.check(who, wrong, attribute, claim, **extra)
                    if scope["attributes"]:
                        wrong = next(a for a in c.ATTRIBUTES if a not in scope["attributes"])
                        with self.assertRaisesRegex(ValueError, "does not cover"):
                            self.check(who, skill, wrong, claim, **extra)

    def test_complete_entries_behind_a_pending_prerequisite_stay_locked(self):
        LOCKED_BY_PREREQUISITE = ("perk.int.living_index", "perk.cha.master_manipulator",
                                  "perk.agi_vit.trailblazer", "perk.int.master_artisan",
                                  "perk.str.siegebreaker",   # M8.3: its prerequisite Laborer's Strength is pending
                                  # Stream A: Experimental Mind keeps a blocked mundane-research facet
                                  "perk.int.spell_architect", "perk.int.arcane_innovator", "perk.int_spi.archmage")
        for key in LOCKED_BY_PREREQUISITE:
            with self.subTest(key):
                prereq = c.record(self.db, {"id": key, "version": 1}, {"perk"})["prerequisites"][0]
                self.assertFalse(c.perk_reachable(self.db, prereq))   # Stream A: transitively (Arcane Innovator)
        self.make("pc", perks=[], stats=dict(ZERO))
        tree = {p["entry"]["id"]: p for p in c.perk_tree(self.db, c.load(self.db, "pc"))["perks"]}
        for key in LOCKED_BY_PREREQUISITE:
            self.assertIn("prerequisite not yet executable", tree[key]["reasons"])
            self.assertEqual(tree[key]["implementation"], "complete")


if __name__ == "__main__":
    unittest.main()
