"""Stream A perk cohort on the existing magic study, research and modification consumers.

Round two A10: Experimental Mind and Master Researcher are acquirable through their tested magical facet (their
mundane facet stays blocked), which unlocks Spell Architect, Arcane Innovator and Archmage. The pinned program's own effect values are injected exactly as for Siegebreaker in M8.3.
"""
import json
import unittest
from unittest import mock

import test_m8_spells as ts
from test_m3 import DART, HYBRID, HARM, Faces
from engine import catalogue_map as cm, characters as c, kernel as k, spells


def effects_of(*perks):
    out = {}
    for p in perks:
        for key, value in cm.PERKS[p]["effects"].items():
            out.setdefault(key, []).append(value)
    return out


class MagicPerks(ts.M3):
    def holding(self, *perks):
        return mock.patch.object(c, "perk_effects", lambda db, actor: effects_of(*perks))

    def last_total(self):
        row = self.db.execute("SELECT result FROM dice ORDER BY rowid DESC LIMIT 1").fetchone()
        return json.loads(row[0])[-1]["result"]["total"]

    def research(self, stage, faces, dc=10, **kw):
        a = dict(op="research", actor="pc", project="p", stage=stage, seconds=kw.pop("seconds", 0), reason="Synthetic", public=True, **kw)
        if stage in ("theory", "experiment"):
            a.update(dc=dc, binary="threshold")
        return self.op(a, faces)

    def test_programs_are_exact_and_statuses_honest(self):
        self.assertEqual(cm.PERKS["perk.int.experimental_mind"]["effects"], {"research_theory_check": 2})
        self.assertEqual(cm.PERKS["perk.int.master_researcher"]["effects"], {"research_progress_pct": 150})
        self.assertEqual(cm.PERKS["perk.int.spell_architect"]["effects"], {"modification_dc_reduction": 2})
        self.assertEqual(cm.PERKS["perk.int.arcane_innovator"]["effects"], {"modification_surcharge_reduction": 1})
        self.assertEqual(cm.PERKS["perk.int_spi.archmage"]["effects"], {"hybrid_learning_check": 2})
        self.assertEqual(cm.PERKS["perk.int.perfect_understanding"]["effects"], {"learning_failure_work_pct": 50})
        status = {p: cm.perk_status(cm.PERKS[p]) for p in ("perk.int.experimental_mind", "perk.int.master_researcher",
                                                             "perk.int.spell_architect", "perk.int.arcane_innovator",
                                                             "perk.int_spi.archmage", "perk.int.perfect_understanding")}
        self.assertEqual(status, {"perk.int.experimental_mind": "partial", "perk.int.master_researcher": "partial",
                                  "perk.int.spell_architect": "complete", "perk.int.arcane_innovator": "complete",
                                  "perk.int_spi.archmage": "complete", "perk.int.perfect_understanding": "partial"})

    def test_experimental_mind_theory_and_archmage_hybrid_experiment(self):
        self.make(spells=[])
        self.research("concept", [], spell=HYBRID)
        with self.holding():
            self.research("theory", [9], dc=30)
        plain = self.last_total()
        with self.holding("perk.int.experimental_mind", "perk.int_spi.archmage"):
            self.research("theory", [9], dc=1)
            self.assertEqual(self.last_total(), plain + 2)                  # theory: Experimental Mind only
            self.research("experiment", [9], dc=30)
        boosted = self.last_total()
        self.make("q", spells=[])
        self.op(dict(op="research", actor="q", project="p", stage="concept", seconds=0, reason="S", public=True, spell=HYBRID))
        self.op(dict(op="research", actor="q", project="p", stage="theory", seconds=0, reason="S", public=True, dc=1, binary="threshold"), [20])
        self.op(dict(op="research", actor="q", project="p", stage="experiment", seconds=0, reason="S", public=True, dc=30, binary="threshold"), [9])
        self.assertEqual(boosted, self.last_total() + 2)                     # experiment: Archmage on a hybrid

    def test_master_researcher_credits_research_time(self):
        self.make(spells=[])
        self.research("concept", [], spell=HYBRID)
        with self.holding("perk.int.master_researcher"):
            self.research("theory", [20], seconds=600)
        self.assertEqual(c.load(self.db, "pc")["research"]["p"]["elapsed"], 900)

    def test_architect_and_innovator_change_only_creative_modifications(self):
        self.make()
        self.make("npc")

        def quote(degree, **kw):
            change = {"degree": degree, "effect": spells.program_effect("damage", 1, 4, spi=True, channel="altered"), "failure_mp": "quoted"}
            change.update(kw)
            plan = __import__("engine.encounter", fromlist=["x"]).spell_plan(
                self.db, dict(requirements=[], distance_m=1, proposal={"scope": ["Arcane", "Frost"], "justification": "S", "change": change}),
                c.load(self.db, "pc"), HYBRID, c.record(self.db, HYBRID, {"spell"}))
            return plan["control_dc"], plan["cost"]

        base = {d: quote(d) for d in ("minor", "moderate", "major")}
        with self.holding("perk.int.spell_architect", "perk.int.arcane_innovator"):
            held = {d: quote(d) for d in ("minor", "moderate", "major")}
        self.assertEqual({d: held[d][0] for d in held}, {d: base[d][0] - 2 for d in base})
        mp = c.record(self.db, HYBRID, {"spell"})["mp"]
        unmodified = quote("minor")[1] - 1                                    # the minor surcharge is 1
        self.assertEqual({d: held[d][1] - unmodified for d in held}, {"minor": 1, "moderate": 1, "major": 3})

    def test_archmage_learning_and_perfect_understanding_failure_work(self):
        self.make(spells=[])
        self.make("pu", spells=[])
        study = dict(op="study_spell", method="independent", source="Synthetic document", seconds=10 ** 7, public=True)
        self.op(dict(study, actor="pc", spell=HYBRID), [4])
        plain = self.last_total()
        with self.holding("perk.int_spi.archmage"):
            self.op(dict(study, actor="pu", spell=HYBRID), [4])
        self.assertEqual(self.last_total(), plain + 2)                         # hybrid learning check
        self.make("mono", spells=[])
        self.make("pm", spells=[])
        self.op(dict(study, actor="mono", spell=DART), [4])
        plain = self.last_total()
        degree = json.loads(self.db.execute("SELECT result FROM dice ORDER BY rowid DESC LIMIT 1").fetchone()[0])[-1]["result"]["degree"]
        self.assertIn(degree, ("failure", "near success"))
        hours = c.record(self.db, DART, {"spell"})["authored"].get("learning_hours", (1, 2, 6, 16, 40, 100)[c.record(self.db, DART, {"spell"})["tier"]])
        base = hours * 3600 * 20
        full = c.load(self.db, "mono")["study"][DART["id"]]["required"] - base
        with self.holding("perk.int_spi.archmage", "perk.int.perfect_understanding"):
            self.op(dict(study, actor="pm", spell=DART), [4])
        self.assertEqual(self.last_total(), plain)                             # no hybrid bonus on a mono-current spell
        half = c.load(self.db, "pm")["study"][DART["id"]]["required"] - base
        self.assertEqual(half, -(-(full // 20) * 50 // 6000) * 60 * 20)        # half the work, rounded up to whole minutes
        self.assertLess(half, full)
    def test_a10_only_the_two_named_partial_perks_are_acquirable(self):
        acquirable = {key for key, prog in cm.PERKS.items() if cm.perk_status(prog) == "partial" and cm.perk_acquirable(key, prog)}
        self.assertEqual(acquirable, {"perk.int.experimental_mind", "perk.int.master_researcher"})
        self.assertFalse(cm.perk_acquirable("perk.int.well_read", cm.PERKS["perk.int.well_read"]))
        self.assertEqual(cm.PERKS["perk.int.well_read"]["effects"], {"spell_study_pct": 125})
        self.assertIn("C-RESEARCH", cm.PERKS["perk.int.experimental_mind"]["blocked"].values())   # mundane facet stays out

    def test_a10_well_read_speeds_independent_and_incomplete_spell_study_only(self):
        study = dict(op="study_spell", source="Synthetic document", seconds=101, public=True, spell=DART)
        credit = {}
        for who, method, perks in (("a", "independent", ()), ("b", "independent", ("perk.int.well_read",)),
                                   ("c", "incomplete", ()), ("d", "incomplete", ("perk.int.well_read",)),
                                   ("e", "qualified", ()), ("f", "qualified", ("perk.int.well_read",))):
            self.make(who, spells=[])
            with self.holding(*perks):
                self.op(dict(study, actor=who, method=method))
            credit[who] = c.load(self.db, who)["study"][DART["id"]]["credit"]
        self.assertGreater(credit["a"], 0)
        self.assertEqual(credit["b"], credit["a"] * 125 // 100)            # after the method and INT multipliers
        self.assertEqual(credit["d"], credit["c"] * 125 // 100)
        self.assertEqual(credit["f"], credit["e"])                         # qualified instruction is not independent study

    def test_reservoir_keeper_transfer_rate_conserves_mana(self):
        import copy
        from test_m3 import content, fixture_records
        from engine import author
        pack = content()
        focus = next(r for r in pack if r["kind"] == "focus")
        focus["version"] = 2
        focus["data"].update(price_c=20, reservoir_mp=4, charge_seconds_per_mp=10)
        fref = {"id": focus["id"], "version": 2}
        origin = copy.deepcopy(next(r for r in fixture_records() if r["kind"] == "origin"))
        origin["version"] = 2
        origin["data"]["gear"].append(fref)
        author.author_import(self.db, [focus, origin])
        self.make(gear=[{"entry": fref, "count": 1}], origin={"id": origin["id"], "version": 2})
        charge = dict(op="charge_reservoir", actor="pc", focus=fref, amount=4, public=True)
        with self.holding("perk.spi.reservoir_keeper"):
            with self.assertRaisesRegex(ValueError, "invalid transfer interval"):
                self.op(dict(charge, seconds=40))
            start = k.state(self.db)["seconds"]
            out = self.op(dict(charge, seconds=27))                          # ceil(4 MP * 10 s / 1.5)
        actor = c.load(self.db, "pc")
        self.assertEqual((out["transferred"], actor["charges"][fref["id"]], actor["resources"]["mp"]), (4, 4, 8))
        self.assertEqual(k.state(self.db)["seconds"] - start, 27)


if __name__ == "__main__":
    unittest.main()
