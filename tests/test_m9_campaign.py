"""M9: what the simulated campaigns (review/m9/campaign.py) found, and a short campaign of its own."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import test_beta_activation
import test_m8_workings as workings
from engine import characters as c, encounter as e, host, kernel as k, portable, scope

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "review/m9"))
import campaign  # noqa: E402


class Found(workings.Works):
    def turn(self, *actions, **kw):
        n = k.state(self.db)["revision"]
        return host.turn(self.db, dict(id=f"turn-{n}-{len(kw)}", guard=scope.guard(self.db), actions=list(actions), adjudicate=True))

    def test_a_weak_spirit_leaves_a_valid_save(self):
        """Accelerate Recovery by a caster with negative Spirit stored a negative rest benefit that no validator accepted."""
        self.ready("verdance.accelerate_recovery", stats={"SPI": -2})
        prog = self.terms()
        self.dm("ritual", actor="pc", step="begin", attested=prog["ritual"]["attested"], seconds=prog["ritual"]["seconds"], public=True,
                cast=dict(target="foe", spell=workings.ref(self.key), distance_m=0, requirements=prog["requirements"], vitality=False))
        row = self.db.execute("select power,channel from effect").fetchone()
        self.assertEqual(tuple(row), (-2, "recovery:1d6"))
        portable.validate(self.db)
        with tempfile.TemporaryDirectory() as folder:
            receipt = portable.export(self.db, Path(folder) / "save.zip")
            portable.verified_restore(Path(folder) / "save.zip", Path(folder) / "back", receipt["sha256"])
        foe = self.worker("foe")
        foe["resources"]["hp"] = 1
        e.save(self.db, "foe", foe)
        whole = c.derived(self.db, foe)["maxima"]["hp"]
        self.dm("rest", (1,), actor="foe", seconds=28800, safe=True)           # 1 - 2 never subtracts from the rest itself
        self.assertEqual(self.worker("foe")["resources"]["hp"], min(whole, 1 + (whole + 1) // 2))
        portable.validate(self.db)

    def test_a_refusal_names_what_is_wrong(self):
        cases = [(dict(op="advance"), "missing seconds"), (dict(op="advance", seconds=1, until=2), "unexpected until"),
                 (dict(op="reputation", subject="pc", kind="professional", scope="guild", standing="known", fame="local", basis="Synthetic"), "no social record for this person"),
                 (dict(op="local_case", jurisdiction="port", id="one", subject="pc", details=dict(status="alleged", law="x", evidence="x", witnesses=[], enforcement="x", consequences="x")), "no social record|invalid case"),
                 (dict(op="remember", observer="nobody", event="e", memory={}), "no social record")]
        before = k.state(self.db)["revision"]
        for action, reason in cases:
            with self.subTest(op=action["op"]):
                out = self.turn(action)
                self.assertFalse(out["committed"])
                self.assertRegex(out["error"], reason)
        self.assertEqual(k.state(self.db)["revision"], before)

    def test_restocking_under_an_old_lot_name_says_so(self):
        self.person("pc"); self.person("foe", gear=[dict(entry=workings.ref("item.tongs"), count=1, lot="t", location="carried")])
        offer = dict(op="open_offer", id="bread", merchant="foe", entry=workings.ref("item.tongs"), quality="standard", side="ask", channel="retail", availability=100,
                     conditions=100, modifier=100, limit=dict(count=1), reason="Synthetic")
        self.assertTrue(self.turn(offer)["committed"])
        self.assertRegex(self.turn(offer)["error"], "used before: choose a new one")

    def test_a_value_of_the_wrong_type_is_a_refusal_not_a_crash(self):
        before = k.state(self.db)["revision"]
        for action in (dict(op="rest", actor={"a": 1}, seconds=28800, safe=True), dict(op="rest", actor=2 ** 70, seconds=28800, safe=True), dict(op="start_battle", actors=[["pc"], "foe"], public=True),
                       dict(op="move_item", actor="pc", lot="x", count=1, location=3, public=True), dict(op="character_check", actor="pc", attribute="STR", skill="Athletics", modifier=[], dc=10, stakes="x", public=True)):
            with self.subTest(op=action["op"]):
                out = self.turn(action)
                self.assertEqual((out["committed"], out["rejected"], bool(out["error"])), (False, "invalid", True))
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(k.state(self.db)["revision"], before)


class Play(test_beta_activation.Activation):
    def test_a_short_campaign_holds_every_check(self):
        for seed, wild in ((2, 0), (31, .3)):
            with self.subTest(seed=seed):
                run = campaign.Campaign(self.path, self.launch, self.launch["origins"][0]["id"], seed)
                self.addCleanup(campaign.shutil.rmtree, run.dir)
                report = run.play(4, wild)
                self.addCleanup(run.db.close)
                self.assertEqual(report["findings"], {}, json.dumps(report["findings"], indent=1))
                self.assertGreater(report["committed"], 40)
                self.assertTrue(report["transfers"])


# the borrowed classes' own tests run in their modules
for borrowed in (workings.Works, test_beta_activation.Activation):
    for name in dir(borrowed):
        if name.startswith("test_"):
            for mine in (Found, Play):
                if name not in vars(mine): setattr(mine, name, None)
del borrowed, mine   # or they would be collected again here

if __name__ == "__main__":
    unittest.main()
