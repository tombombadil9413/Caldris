"""QA-P2-12 to QA-P2-14: one stop signal for scheduling, interruption and activity completion (synthetic saves only).

Every timed consumer now reads `kernel.advance`'s `stop` reason ("decision", "pending", "continuation" or
"condition"). Earned time is kept; dependent completion (rolls, payment, the stage or spell gained) waits until the
stop is resolved, and then resumes from the boundary."""
from contextlib import closing

import test_m8_round2_b as r2
import test_stream_a_rituals as rt
from test_m61 import ready
from test_m8_production import Manufacturing
from test_qa_p2_consolidated import Counted, attempt, only_new
from engine import author, characters as c, host, kernel as k, portable, scope, world

ref = r2.ref


def private_milestone(case, at, effect=None, people=("pc",)):
    pack = ready()
    pack["milestone"][0].update(at=at, effect=effect or dict(kind="private"), scope="a")
    pack["quest"][0]["deadline"]["at"] = at + 172800
    world.install(case.db, pack)
    for who in people:
        assert attempt(case, "locate-" + who, [dict(op="locate_fixture", actor=who, place="a")], dm=True)["accepted"]


def settle(case):
    pending = case.db.execute("SELECT id FROM pending ORDER BY at,id LIMIT 1").fetchone()[0]
    guard = scope.guard(case.db)
    out = attempt(case, "settle-" + pending, [dict(op="settle_pending", id=pending, basis="reviewed", guard=guard,
                                                                 effect=dict(feature="access", value="open"))], dm=True)
    assert out["accepted"], out
    assert not case.db.execute("SELECT 1 FROM pending").fetchone()


@only_new
class ForegroundWorkshopClosure(r2.Round2):
    """QA-P2-12: foreground work stops earning at the second its workshop closes, like queued work."""

    def forge(self, closes_at):
        private_milestone(self, closes_at, dict(kind="feature", feature="access", value="closed"))
        for key, action in (
                ("forge", dict(op="introduce_facility", id="working-forge", type=ref("forge"), place=ref("a"),
                               operator="pc", grade="basic", batch_limit=3, slots=1, operational=True)),
                ("grant", dict(op="grant_facility", id="grant", facility="working-forge", principal="pc", grantor="pc",
                               begins=0))):
            self.assertTrue(attempt(self, key, [action], dm=True)["accepted"])
        recipe = ref("recipe.weapon.dagger")
        Manufacturing.stock(self, "pc", recipe)
        self.tx("learn_recipe", recipe=recipe, source="Synthetic")
        station = dict(kind="fixed", id="working-forge", type=ref("forge"), grant="grant")
        self.tx("start_project", project="dagger", recipe=recipe, station=station, batch=1, quality="standard")

    def work(self, seconds):
        return attempt(self, f"work-{seconds}", [dict(op="work_project", actor="pc", project="dagger", seconds=seconds,
                                                      public=True)])

    def worked(self, db=None):
        return c.load(db or self.db, "pc")["projects"]["dagger"]["worked"]

    def test_closure_inside_the_interval_credits_only_the_earned_seconds(self):
        self.forge(30)
        out = self.work(120)
        self.assertTrue(out["accepted"], out)
        self.assertEqual((out["result"]["outcomes"][0]["stop"], self.worked(), k.state(self.db)["seconds"]),
                         ("condition", 30, 30))
        self.assertEqual(k.transact(self.db, out["request"], Counted()), out["result"])      # exact retry
        portable.validate(self.db)
        receipt = portable.export(self.db, self.root / "closed.zip")
        portable.verified_restore(self.root / "closed.zip", self.root / "closed", receipt["sha256"])
        with closing(k.connect(self.root / "closed/state.sqlite")) as restored:
            self.assertEqual(self.worked(restored), 30)
        later = self.work(60)
        self.assertEqual((later["accepted"], later["unchanged"]), (False, True))         # access must be restored
        self.assertRegex(later["error"], "local access closed")

    def test_closure_at_the_last_second_credits_the_full_interval_once(self):
        self.forge(30)
        out = self.work(30)
        self.assertEqual((out["result"]["outcomes"][0].get("stop"), self.worked()), ("condition", 30))

    def test_closure_after_the_interval_does_not_touch_it(self):
        self.forge(30)
        out = self.work(20)
        self.assertNotIn("stop", out["result"]["outcomes"][0])
        self.assertEqual(self.worked(), 20)


@only_new
class DeferredStudyAndResearch(r2.Round2):
    """QA-P2-13: a private consequence due when study or research completes defers the roll, then resumes."""

    def spell(self):
        source = k.lookup(self.db, "fixture.spell")
        source["id"] = "fixture.study-spell"
        author.author_import(self.db, [source])
        return source, ref(source["id"])

    def study_ready(self, short_by):
        source, spell = self.spell()
        entry = source["data"]
        hours = entry.get("authored", {}).get("learning_hours", (1, 2, 6, 16, 40, 100)[entry["tier"]])
        need = hours * 3600 * 20
        speed = 2 * (10 + c.derived(self.db, c.load(self.db, "pc"))["effective"]["INT"])
        self.document("pc", lambda a: a.setdefault("study", {}).update(
            {spell["id"]: dict(version=1, credit=need - short_by * speed, required=need)}))
        return spell

    def study(self, spell, seconds, faces=()):
        return attempt(self, f"study-{k.state(self.db)['revision']}", [dict(
            op="study_spell", actor="pc", spell=spell, method="independent", seconds=seconds, source="Manual",
            public=True)], Counted(*faces))

    def test_study_defers_the_learning_roll_at_the_boundary_and_resumes_after_settlement(self):
        private_milestone(self, 600)
        spell = self.study_ready(600)
        out = self.study(spell, 600)
        self.assertEqual((out["accepted"], out["draws"], out["result"]["outcomes"][0]["stop"]), (True, 0, "pending"))
        self.assertEqual(host.next_step(self.db)["required"], "settle_pending")
        progress = c.load(self.db, "pc")["study"][spell["id"]]
        self.assertEqual(progress["credit"], progress["required"])                       # earned progress kept
        self.assertNotIn(spell, c.load(self.db, "pc")["spells"])
        held = self.study(spell, 1)
        self.assertEqual((held["accepted"], held["unchanged"]), (False, True))          # settlement comes first
        settle(self)
        resumed = self.study(spell, 1, faces=(20,))
        self.assertEqual((resumed["accepted"], resumed["draws"]), (True, 1))
        self.assertIn(spell, c.load(self.db, "pc")["spells"])

    def test_an_earlier_private_stop_keeps_only_the_earned_credit(self):
        private_milestone(self, 300)
        spell = self.study_ready(600)
        before = c.load(self.db, "pc")["study"][spell["id"]]["credit"]
        out = self.study(spell, 600)
        self.assertEqual((out["draws"], k.state(self.db)["seconds"]), (0, 300))
        speed = 2 * (10 + c.derived(self.db, c.load(self.db, "pc"))["effective"]["INT"])
        self.assertEqual(c.load(self.db, "pc")["study"][spell["id"]]["credit"] - before, 300 * speed)

    def test_research_defers_the_stage_at_the_boundary_and_resumes_after_settlement(self):
        private_milestone(self, 600)
        _, spell = self.spell()
        stage = dict(op="research", actor="pc", project="review", stage="concept", spell=spell, reason="Design",
                     public=True)
        out = attempt(self, "research", [dict(stage, seconds=600)])
        self.assertEqual(out["result"]["outcomes"][0]["stop"], "pending")
        self.assertEqual(c.load(self.db, "pc")["research"]["review"]["next"], 0)
        self.assertEqual(c.load(self.db, "pc")["research"]["review"]["elapsed"], 600)
        settle(self)
        resumed = attempt(self, "research-resume", [dict(stage, seconds=0)])
        self.assertTrue(resumed["accepted"], resumed)
        self.assertEqual(c.load(self.db, "pc")["research"]["review"]["next"], 1)


@only_new
class DeferredRitual(rt.Rituals):
    """QA-P2-13: a ritual reaching its due second at a private boundary pays and casts only after settlement."""

    def test_payment_and_cast_wait_for_settlement_then_happen_once(self):
        self.druid()
        self.make("ally")
        now = self.now()
        private_milestone(self, now + 1800, people=("druid", "ally"))
        cost = self.begin("druid", rt.RECOVERY, "ally")["reserved_mp"]
        mp = self.mp("druid")
        out = self.go("druid", 1800)
        self.assertEqual((out["ritual"], out["remaining"]), ("continued", 0))
        self.assertEqual((self.effects("ally"), self.mp("druid")), ([], mp))            # nothing paid or cast
        self.assertIn("ritual", c.load(self.db, "druid"))
        settle(self)
        done = self.go("druid", 1)
        self.assertEqual(done["ritual"], "completed")
        self.assertEqual(self.mp("druid"), mp - cost)                                   # paid exactly once
        self.assertEqual(len(self.effects("ally")), 1)


@only_new
class RestReceiptAtExpiry(r2.Round2):
    """QA-P2-14: the rest receipt reports the committed, post-clamp resources."""

    def test_receipt_sheet_and_retry_agree_when_a_temporary_maximum_expires(self):
        self.give("pc", "consumable.endurance_elixir", "dose")
        dose = self.tx("use_item", lot="dose")
        active = c.load(self.db, "pc")
        self.tx("spend_resource", pool="sp", amount=active["resources"]["sp"], reason="Clear stamina", public=None)
        self.tx("advance", actor=None, public=None, seconds=dose["duration_seconds"] - 600)
        out = attempt(self, "rest", [dict(op="rest", actor="pc", seconds=600, safe=True)])
        stored = c.load(self.db, "pc")
        self.assertNotIn("consumable.endurance_elixir", stored["modifiers"])
        self.assertEqual(out["result"]["outcomes"][0]["resources"], stored["resources"])
        self.assertEqual(stored["resources"]["sp"], c.derived(self.db, stored)["maxima"]["sp"])
        self.assertEqual(k.transact(self.db, out["request"], Counted()), out["result"])
