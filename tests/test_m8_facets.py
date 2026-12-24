"""M8 section 8: the last partial facets, each through a real save."""
import test_m8_workings as wk
from engine import adjudication as adj, catalogue_integration as ci, characters as c, encounter as e, kernel as k, professions as p

ref, HARM = wk.ref, wk.HARM
SIDE = dict(attribute="STR", skill="Athletics", modifier=0)


class Doses(wk.m8.Base):
    def setUp(self):
        super().setUp()
        ci.import_production(self.db, wk.m8.ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip")

    def dose(self, key, faces=(), dm=True, **kw):
        self.cast_of(dict(entry=ref(key), count=1, lot="dose", location="carried", quality="standard"))
        for who, change in self.before.items():
            actor = self.worker(who); change(actor); e.save(self.db, who, actor)
        return lambda **more: (self.dm if dm else self.tx)("use_item", actor="pc", faces=faces, lot="dose", public=True, **{**kw, **more})

    before = {}

    def hurt(self, *kinds, hp=1):
        def change(actor):
            actor["resources"].update(hp=hp, sp=0)
            actor["injuries"] = [adj.injury(kind, {}) for kind in kinds]
            actor["wounds"] = list(kinds)
        return change

    def wounds(self, who="foe"):
        return [i["type"] for i in self.worker(who)["injuries"]]

    def test_a_dose_given_to_someone_else(self):
        self.before = {"foe": self.hurt()}
        give = self.dose("consumable.healing_major", [2] * 4)
        self.refused("adjudication", self.tx, "use_item", actor="pc", lot="dose", patient="foe")
        self.assertEqual(give(patient="foe")["patient"], "foe")
        self.assertGreater(self.worker("foe")["resources"]["hp"], 1)
        self.assertFalse(any(g.get("lot") == "dose" for g in self.worker()["gear"]))
        self.dose("consumable.storm_dash")(patient="foe")
        self.assertEqual({r["target"] for r in self.rows()}, {"foe"})
        vit = c.derived(self.db, self.worker("foe"))["effective"]["VIT"]
        self.dose(p.ENDURANCE_KEY)(patient="foe")
        self.assertGreater(c.derived(self.db, self.worker("foe"))["effective"]["VIT"], vit)
        self.round_trip()

    def test_potions_that_also_treat_an_injury(self):
        for key, cure, other in (("consumable.healing_major", "hemorrhage", "structural"), ("consumable.restoration_elixir", "structural", "hemorrhage")):
            for who in ("pc", "foe"):
                with self.subTest(key=key, who=who):
                    self.before = {who: self.hurt(cure, other)}
                    give = self.dose(key, [2] * 8)
                    named = {i["type"]: i["id"] for i in self.worker(who)["injuries"]}
                    extra = {} if who == "pc" else dict(patient=who)
                    self.refused("does not suit", give, injury_id=named[other], **extra)
                    give(injury_id=named[cure], **extra)
                    self.assertEqual(self.wounds(who), [other])
                    self.round_trip()
        for who in ("pc", "foe"):
            self.before = {who: self.hurt("acute", "hemorrhage", "structural")}
            give = self.dose("consumable.healing_elixir", [2] * 6)
            give(**({} if who == "pc" else dict(patient=who)))
            self.assertEqual(self.wounds(who), ["structural"])

    def test_a_dying_friend_is_brought_back(self):
        give = self.dose("consumable.healing_major", [3] * 4)
        foe = self.worker("foe"); foe["resources"]["hp"] = 0
        e.set_life(self.db, "foe", foe, "dying"); e.save(self.db, "foe", foe)
        give(patient="foe")
        self.assertEqual(self.worker("foe").get("life"), "alive")
        self.assertEqual(self.db.execute("select count(*) from survival").fetchone()[0], 0)
        self.round_trip()


class Shields(wk.m8.Base):
    def held(self, key):
        return dict(entry=ref(key), count=1, lot="shield", location="left", quality="standard")

    def fight(self, key, **kw):
        self.cast_of(self.held(key), dict(entry=ref("weapon.dagger"), count=1, lot="knife", location="right", quality="standard"))
        self.tx("start_battle", actor=None, actors=["pc", "foe"], faces=[18, 2])

    def over(self):
        self.tx("end_battle", resolution="truce", reason="Synthetic")

    def shove(self, outcome):
        return e.contest_terms(self.db, "shove", "foe", self.worker("foe"), dict(target="pc", outcome=outcome, opposition=dict(binary="threshold", attacker=SIDE, defender=SIDE)))[0][1][2]

    def test_brace_steadies_against_a_shove_until_the_next_turn(self):
        self.fight("shield.round")
        self.refused("tower shield", self.tx, "maneuver", name="take_cover")
        sp = self.worker()["resources"]["sp"]
        self.assertFalse(self.shove("prone"))
        self.tx("maneuver", name="brace")
        self.assertEqual(self.worker()["resources"]["sp"], sp - 2)
        self.refused("action", self.tx, "maneuver", name="brace")
        self.assertTrue(self.shove("prone") and self.shove("displaced"))
        self.round_trip()
        self.tx("end_turn", actor="pc")
        self.assertTrue(self.shove("prone"))
        self.tx("end_turn", actor="foe")
        self.assertFalse(self.shove("prone"))
        self.assertEqual(self.rows(), [])

    def test_take_cover_adds_substantial_cover_on_the_side_it_faces(self):
        def dc(**kw):
            self.tx("end_turn", actor="pc")
            out = self.tx("attack", actor="foe", target="pc", reason="Synthetic strike", weapon=None, skill="Unarmed", attribute="STR", modifier=0, advantage=False,
                          disadvantage=False, harm=HARM, faces=[2] + [20] * 6, **kw)["rolls"][0]["dc"]
            self.tx("end_turn", actor="foe")
            return out
        for key in ("shield.tower", "shield.pavise"):
            self.fight(key)
            plain = dc(interceptable=True), dc(interceptable=False)
            for n, face in enumerate((True, False)):
                self.tx("maneuver", name="take_cover")
                self.assertEqual(dc(interceptable=face) - plain[n], 5 if face else 0)
            self.over()

    def test_reach_limits_a_melee_attack(self):
        for key, metres in (("weapon.longsword", 2), ("weapon.boar_spear", 3), ("weapon.pike", 5)):
            both = c.record(self.db, ref(key), {"weapon"}).get("profile", {}).get("hands", 1) == 2
            self.cast_of(dict(entry=ref(key), count=1, lot="arm", location="both" if both else "right", quality="standard"))
            skill = "Bladed Weapons" if key == "weapon.longsword" else "Polearms"
            strike = lambda far: self.tx("attack", target="foe", reason="Synthetic strike", weapon=ref(key), skill=skill, attribute="STR", modifier=0, advantage=False,
                                         disadvantage=False, harm=HARM, distance_m=far, faces=[2] + [20] * 8)
            self.refused("beyond this weapon's reach", strike, metres + 1)
            strike(metres)


class Magic(wk.Works):
    def test_detection_and_ritual_foci_help_the_matching_check(self):
        for key, purpose in (("focus.clear_quartz_sphere", "magical_detection"), ("focus.yew_ritual_staff", "ritual_control")):
            line = lambda q, at="right": dict(entry=ref(key), count=1, lot="tool", location=at, quality=q)
            claim = dict(trait_scopes=[dict(source=ref(key), purpose=purpose, lot="tool")])
            look = lambda **kw: self.check(attribute="INT", skill="Spellcraft", **kw)
            self.cast_of(line("masterwork"))
            self.assertEqual(look(**claim) - look(), 3)
            self.cast_of(line("standard"))
            self.refused("gives no bonus", look, **claim)
            self.cast_of(line("masterwork", "carried"))
            self.refused("hold that focus", look, **claim)

    def also(self, faces, first="pc", **kw):
        return self.dm("cast", faces, actor="pc", target=first, spell=ref(self.key), distance_m=0, requirements=self.terms()["requirements"], vitality=False, public=True, **kw)

    def test_courage_for_two(self):
        self.ready("radiance.courage", 1)
        self.refused("no second creature", self.also, [], also=dict(target="foe", distance_m=5))
        self.ready("radiance.courage", 2)
        mana = self.worker()["resources"]["mp"]
        for _ in range(2):
            out = self.also([], also=dict(target="foe", distance_m=20))
            self.assertEqual(sorted(r["target"] for r in self.rows()), ["foe", "pc"])
        self.assertEqual(mana - self.worker()["resources"]["mp"], 2 * out["payment"]["mp"])
        self.round_trip()

    def test_misdirection_of_two_is_resolved_apart(self):
        held = lambda: sorted(r[0] for r in self.db.execute("select target from condition_instance where kind='misdirected'"))
        def escape(who):
            return self.dm("release_condition", [20, 1], actor=who, target=who, source="pc", condition="misdirected", route="escape", reason="Shaking it off", public=True,
                           ability=dict(attribute="SPI", skill="Spiritual Attunement"))
        for order in (("foe", "third"), ("third", "foe")):
            for (key,) in self.db.execute("select id from effect where instr(id,':')=0").fetchall(): e.stop_effect(self.db, key)
            self.ready("umbra.misdirection", 2)
            self.person("third")
            self.also([19, 19], first="foe", also=dict(target="third", distance_m=60))
            self.assertEqual((held(), len(e.maintained(self.db, "pc"))), (["foe", "third"], 1))
            self.round_trip()
            self.assertTrue(escape(order[0])["released"])
            self.assertEqual((held(), len(e.maintained(self.db, "pc"))), ([order[1]], 1))
            self.round_trip()
            escape(order[1])
            self.assertEqual((held(), self.rows()), ([], []))
        for faces, who in (([2, 19], ["third"]), ([19, 2], ["foe"])):
            self.fill("pc")
            self.also(faces, first="foe", also=dict(target="third", distance_m=60))
            self.assertEqual((held(), len(e.maintained(self.db, "pc"))), (who, 1))
            self.round_trip()
            e.stop_concentration(self.db, "pc")
            self.assertEqual(held(), [])

    def test_counterspell_stops_an_area_and_a_group_cast(self):
        counter = ref("arcane.counterspell")
        group = next(key for key, row in wk.cm.SPELLS.items() if row["program"].get("group"))
        for key, terms in (("flame.fireball", dict(shape="radius", exposed=[dict(target="foe", basis="Standing in it", harm=HARM)])),
                           (group, dict(targets=[dict(target="foe", distance_m=0, willing=True)]))):
            with self.subTest(key=key):
                self.ready(key, foe=dict(spells=[counter], affinities=["Arcane"], stats={"INT": 5}))
                req = lambda r: wk.cm.spell_program(r, c.record(self.db, r, {"spell"}))["requirements"]
                mana = self.worker("foe")["resources"]["mp"]
                spec = dict(spell=ref(key), requirements=self.terms()["requirements"], vitality=False, public=True, **terms,
                            counter=dict(caster="foe", spell=counter, distance_m=5, requirements=req(counter), vitality=False, observed="manifest"))
                if "exposed" in terms: spec["distance_m"] = 5
                out = self.dm("cast", [20, 1], actor="pc", **spec)
                self.assertEqual((out["applied"], out["countered"]["succeeded"]), (False, True))
                self.assertLess(self.worker("foe")["resources"]["mp"], mana)

    def test_a_master_moves_a_zone(self):
        for key, metres in (("flame.solar_furnace", 5), ("hybrid.fire_vortex", 3), ("hybrid.northern_gale", 5), ("storm.cyclone", 3)):
            for level in (1, 2):
                self.ready(key, level)
                prog = self.terms()
                zone = self.dm("cast", [], actor="pc", spell=ref(key), distance_m=0, requirements=prog["requirements"], vitality=False, public=True,
                               shape=prog["area"]["shapes"][0], exposed=[])["zone"]
                move = lambda m: self.dm("zone_shift", zone=zone, meters=m, to="The gate", public=True)
                if level == 1: self.refused("only a master", move, 1)
                else:
                    self.refused("integer|range|number", move, metres + 1)
                    self.assertEqual(move(metres)["moved_m"], metres)
