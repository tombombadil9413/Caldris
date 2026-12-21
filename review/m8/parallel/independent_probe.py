"""Phase 2 adversarial probes for synthetic gameplay and save validation.

PYTHONPATH=.:tests python -B review/m8/parallel/independent_probe.py
"""
from copy import deepcopy
import json

from engine import atlas, author, characters as c, encounter, equipment as eq, kernel as k, portable, professions
from test_m3 import DART, HARM, fixture_records
from test_stream_a_antimagic import AntiMagic, BARKSKIN, DETECT, DISPEL, req
from test_m8_round2_b import Round2, ref


class Rolls:
    def __init__(self, *faces):
        self.faces = iter(faces)
        self.draws = 0

    def randint(self, low, high):
        self.draws += 1
        face = next(self.faces)
        assert low <= face <= high
        return face


def execute(test, ident, actions, dice, *, dm=False):
    db = test.db
    before = k.state(db)
    ask = dict(id=ident, expected_revision=before["revision"], actions=actions)
    try:
        result = k.transact(db, ask, dice, dm=dm)
    except ValueError as error:
        return dict(accepted=False, error=str(error), draws=dice.draws,
                    revision_change=k.state(db)["revision"] - before["revision"])
    return dict(accepted=True, draws=dice.draws, revision_change=k.state(db)["revision"] - before["revision"],
                outcome=result["outcomes"][0])


def relocate(test, who):
    origin = deepcopy(next(row for row in fixture_records() if row["kind"] == "origin"))
    origin["version"] = test.db.execute("SELECT max(version)+1 FROM content WHERE id=?", (origin["id"],)).fetchone()[0]
    origin["data"]["places"] = [ref("fixture.place-b")]
    author.author_import(test.db, [origin])
    # Fixture setup only. The cast/dispel action and all its payment and checks use public transact.
    actor = c.load(test.db, who)
    actor.update(place=ref("fixture.place-b"), origin={"id": origin["id"], "version": origin["version"]})
    encounter.save(test.db, who, actor)


def remote_counter():
    test = AntiMagic()
    try:
        test.setUp()
        test.setup_counter()
        relocate(test, "arc")
        db = test.db
        before = [test.mp(who) for who in ("caster", "arc")]
        action = dict(op="cast", actor="caster", target="foe", spell=DART, distance_m=5,
                      requirements=req(DART) or c.record(db, DART, {"spell"})["program"]["requirements"],
                      vitality=False, public=True, harm=HARM, counter=test.counter(distance_m=1))
        out = execute(test, "remote-counter", [action], Rolls(20, 1))
        out["places"] = [atlas.presence(db, who) for who in ("caster", "arc")]
        out["mp_spent"] = [mp - test.mp(who) for mp, who in zip(before, ("caster", "arc"))]
        return out
    finally:
        test.doCleanups()


def remote_dispel():
    test = AntiMagic()
    try:
        test.setUp()
        test.mage("druid", [BARKSKIN], ("Verdance",))
        test.mage("arc", [DETECT, DISPEL])
        relocate(test, "arc")
        effect = test.bark("druid")
        test.op(dict(op="cast", actor="arc", target="arc", spell=DETECT, distance_m=0,
                     vitality=False, requirements=req(DETECT), public=True))
        mp = test.mp("arc")
        action = dict(op="cast", actor="arc", effect_id=effect, spell=DISPEL, distance_m=1, requirements=req(DISPEL),
                      vitality=False, observed="sense", public=True)
        out = execute(test, "remote-dispel", [action], Rolls(20, 1))
        out["places"] = [atlas.presence(test.db, who) for who in ("druid", "arc")]
        out["mp_spent"] = mp - test.mp("arc")
        out["effect_removed"] = test.db.execute("SELECT 1 FROM effect WHERE id=?", (effect,)).fetchone() is None
        return out
    finally:
        test.doCleanups()


def unpaid_capture():
    test = Round2()
    try:
        test.setUp()
        test.give("pc", "consumable.mana_crystal", "synthetic-audit-probe")
        actor = c.load(test.db, "pc")
        actor["resources"]["mp"] = 0
        # Deliberately invalid audit fixture: legal shape and potency, no paid manufacturing project.
        eq.lot(actor, "synthetic-audit-probe")["capture"] = {"mp": 12, "maker": "pc", "project": "missing"}
        test.db.execute("UPDATE actor SET document=? WHERE id='pc'", (k.encode(actor),))
        try:
            professions.audit_captured_doses(test.db)
        except ValueError as error:
            isolated_check = str(error)
        else:
            isolated_check = "accepted"
        try:
            portable.validate(test.db)
            archive = test.root / "audit.zip"
            receipt = portable.export(test.db, archive)
            portable.verified_restore(archive, test.root / "audit-restored", receipt)
        except ValueError as error:
            return dict(checkpoint_rejected=True, error=str(error), standalone_audit=isolated_check)
        with k.connect(test.root / "audit-restored/state.sqlite") as restored:
            test.addCleanup(restored.close)
            test.db = restored
            out = execute(test, "capture-audit-use", [dict(op="use_item", actor="pc", lot="synthetic-audit-probe",
                                                         public=True)], Rolls(6, 6))
        return dict(checkpoint_rejected=False, standalone_audit=isolated_check, verified_restore=True, use=out)
    finally:
        test.doCleanups()


if __name__ == "__main__":
    print(json.dumps(dict(remote_counterspell=remote_counter(), remote_dispel=remote_dispel(),
                          unpaid_capture=unpaid_capture()), indent=2))
