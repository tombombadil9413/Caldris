"""Personal-beta live-play blockers (independent report fc3aa00), synthetic saves only.

- QA-P2-12 (portable): foreground work at a portable station stops at a local closure, like a fixed station.
- QA-P2-15: a harvest stopped at its final second commits as completed work awaiting settlement, then rolls once.
- BB-03: a private stop inside a battle round's time transition holds the round, like a public decision."""
from contextlib import closing

import test_m8_round2_b as r2
import test_m8_creatures as cr
from test_qa_p2_beta import private_milestone, settle
from test_qa_p2_consolidated import Counted, attempt, only_new
from engine import atlas, characters as c, host, kernel as k, portable

ref = r2.ref


def restored(case, label):
    receipt = portable.export(case.db, case.root / (label + ".zip"))
    portable.verified_restore(case.root / (label + ".zip"), case.root / label, receipt["sha256"])
    return closing(k.connect(case.root / label / "state.sqlite"))


@only_new
class PortableWorkshopClosure(r2.Round2):
    """QA-P2-12, portable case: the common local-access gate applies during foreground work."""

    def start(self):
        private_milestone(self, 30, dict(kind="feature", feature="access", value="closed"))
        recipe = ref("fixture.recipe")
        self.tx("learn_recipe", recipe=recipe, source="Synthetic")
        self.tx("start_project", project="portable", recipe=recipe, station="fixture.equipment", batch=1,
                quality="standard")

    def worked(self, db=None):
        return c.load(db or self.db, "pc")["projects"]["portable"]["worked"]

    def test_foreground_portable_work_stops_at_the_closure(self):
        self.start()
        work = [dict(op="work_project", actor="pc", project="portable", seconds=60, public=True)]
        out = attempt(self, "work", work)
        self.assertTrue(out["accepted"], out)
        receipt = out["result"]["outcomes"][0]
        self.assertEqual((receipt["stop"], receipt["worked"], self.worked(), k.state(self.db)["seconds"]),
                         ("condition", 30, 30, 30))
        self.assertFalse(atlas.accessible(self.db, "a"))
        portable.validate(self.db)
        with restored(self, "closed") as db:
            self.assertEqual(self.worked(db), 30)
            self.assertEqual(k.transact(db, out["request"], Counted()), out["result"])          # exact retry
        later = attempt(self, "work-again", work)
        self.assertEqual((later["accepted"], later["unchanged"], later["draws"]), (False, True, 0))
        self.assertRegex(later["error"], "local access closed")

    def test_queued_portable_work_is_unchanged(self):
        self.start()
        self.tx("queue_project", project="portable", seconds=60)
        self.tx("advance", actor=None, public=None, seconds=60)
        self.assertEqual(self.worked(), 30)


@only_new
class ExactStopHarvest(cr.Creatures):
    """QA-P2-15: completed-awaiting-settlement is a valid stored harvest state."""

    def prepare(self, kind):
        _, material, _, _ = self.harvest_world()
        self.kill("bear")
        private_milestone(self, 1800 if kind == "private" else 1800 + 86400, people=("pc", "bear"))
        if kind == "decision":
            self.assertTrue(attempt(self, "gate", [dict(op="schedule", id="gate", due=1800, notice="Choose",
                                                        decision=True, public=True)], dm=True)["accepted"])
        return [dict(op="harvest", actor="pc", creature="bear", material=material, quantity={"count": 1},
                     check=dict(attribute="INT", skill="Survival", dc=10), tools=[], feasibility="Intact hide",
                     risk="None", seconds=1800, safe=True, basis="Synthetic butchery", public=True)], material["id"]

    def remains(self, db=None):
        return c.load(db or self.db, "bear")["creature"]

    def check(self, kind):
        action, material = self.prepare(kind)
        first = attempt(self, "harvest-1", action, Counted(20), dm=True)
        self.assertTrue(first["accepted"], first)
        receipt = first["result"]["outcomes"][0]
        self.assertEqual((first["draws"], receipt["harvested"], receipt["remaining_seconds"], receipt["stop"]),
                         (0, None, 0, "pending" if kind == "private" else "decision"))
        self.assertEqual(k.state(self.db)["seconds"], 1800)
        self.assertEqual(self.remains()["work"][material]["done"], 1800)
        self.assertEqual(self.remains()["attempts"], [])
        portable.validate(self.db)
        with restored(self, "harvest-stop") as db:
            self.assertEqual(self.remains(db)["work"][material]["done"], 1800)
            self.assertEqual(k.transact(db, first["request"], Counted(), dm=True), first["result"])
        blocked = attempt(self, "too-soon", action, Counted(20), dm=True)
        self.assertEqual((blocked["accepted"], blocked["draws"], blocked["unchanged"]), (False, 0, True))
        if kind == "private":
            settle(self)
        else:
            self.assertTrue(attempt(self, "answer", [dict(op="answer", id="gate", choice="Continue")])["accepted"])
        done = attempt(self, "harvest-2", action, Counted(20), dm=True)
        self.assertTrue(done["accepted"], done)
        receipt = done["result"]["outcomes"][0]
        self.assertEqual((done["draws"], receipt["elapsed_seconds"], receipt["harvested"]), (1, 0, True))
        self.assertEqual(k.state(self.db)["seconds"], 1800)                     # no second advance of time
        self.assertEqual((len(self.remains()["attempts"]), self.remains()["work"]), (1, {}))
        again = attempt(self, "harvest-3", action, Counted(20), dm=True)          # settled once
        self.assertEqual((again["accepted"], again["draws"]), (False, 0))
        portable.validate(self.db)

    def test_private_stop_at_the_final_second(self):
        self.check("private")

    def test_public_decision_at_the_final_second(self):
        self.check("decision")

    def test_work_beyond_its_duration_is_rejected_at_validation(self):
        action, material = self.prepare("private")
        self.assertTrue(attempt(self, "harvest-1", action, Counted(20), dm=True)["accepted"])
        beast = c.load(self.db, "bear")
        beast["creature"]["work"][material]["done"] = 1801
        self.db.execute("UPDATE actor SET document=? WHERE id=?", (k.encode(beast), "bear"))
        with self.assertRaisesRegex(ValueError, "invalid harvest work"):
            portable.validate(self.db)


@only_new
class PrivateStopInsideRound(r2.Round2):
    """BB-03: a private stop holds the round's remaining seconds; the next round opens after every due event."""

    def round(self, db=None):
        return tuple((db or self.db).execute("SELECT round,turn,boundary_pending,remaining FROM battle").fetchone())

    def test_private_stop_then_public_decision_then_next_round(self):
        self.make("npc")
        private_milestone(self, 2, people=("pc", "npc"))
        self.assertTrue(attempt(self, "at-four", [dict(op="schedule", id="at-four", due=4, notice="Second",
                                                       decision=True, public=True)], dm=True)["accepted"])
        self.assertTrue(attempt(self, "battle", [dict(op="start_battle", actors=["pc", "npc"], public=True)],
                                Counted(19, 2))["accepted"])
        self.assertTrue(attempt(self, "pc-end", [dict(op="end_turn", actor="pc", public=True)])["accepted"])
        stop = attempt(self, "npc-end", [dict(op="end_turn", actor="npc", public=True)])
        self.assertTrue(stop["accepted"], stop)
        self.assertEqual(stop["result"]["outcomes"][0]["stop"], "pending")
        self.assertEqual((k.state(self.db)["seconds"], self.round()), (2, (1, 1, 1, 4)))
        with restored(self, "round-stop") as db:
            self.assertEqual(self.round(db), (1, 1, 1, 4))
            self.assertEqual(k.transact(db, stop["request"], Counted()), stop["result"])
        settle(self)
        self.assertEqual(host.next_step(self.db)["required"], "finish_round")
        early = attempt(self, "early-move", [dict(op="move", actor="pc", meters=1, public=True)])
        self.assertEqual((early["accepted"], early["unchanged"]), (False, True))
        self.assertRegex(early["error"], "finish interrupted round first")
        gate = attempt(self, "finish-1", [dict(op="end_turn", actor="npc", public=True)])
        self.assertTrue(gate["accepted"], gate)
        self.assertEqual(gate["result"]["outcomes"][0]["stop"], "decision")
        self.assertEqual((k.state(self.db)["seconds"], self.round()), (4, (1, 1, 1, 2)))
        self.assertTrue(attempt(self, "answer", [dict(op="answer", id="at-four", choice="Continue")])["accepted"])
        done = attempt(self, "finish-2", [dict(op="end_turn", actor="npc", public=True)])
        self.assertTrue(done["accepted"], done)
        self.assertEqual((k.state(self.db)["seconds"], self.round()), (6, (2, 0, 0, 6)))
        self.assertTrue(attempt(self, "move", [dict(op="move", actor="pc", meters=1, public=True)])["accepted"])
        portable.validate(self.db)


if __name__ == "__main__":
    import unittest
    unittest.main()
