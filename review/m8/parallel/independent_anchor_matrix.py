"""Synthetic native Dispel transactions across every basis-pinned persistent effect shape."""
import json

from engine import atlas, characters as c, encounter, kernel as k
from independent_probe import Rolls, execute, relocate
from test_integration import SealAnchor
from test_stream_a_antimagic import AntiMagic, DISPEL, req
from test_stream_a_rituals import RECOVERY, Rituals
from test_stream_a_zones import VORTEX, Zones


def prepare(kind):
    if kind == "zone":
        case = Zones()
        case.setUp()
        case.caster(VORTEX)
        AntiMagic.mage(case, "arc", [DISPEL])
        effect = case.cast(VORTEX, [], [])["zone"]
        return case, effect, "arc", "ev", None
    if kind == "recovery":
        case = Rituals()
        case.setUp()
        case.druid()
        case.make("ally")
        AntiMagic.mage(case, "arc", [DISPEL])
        case.begin("druid", RECOVERY, "ally")
        effect = case.go("druid", 5000)["cast"]["effect_id"]
        return case, effect, "arc", "druid", "ally"
    if kind == "creature":
        case = AntiMagic()
        case.setUp()
        effect = case.setup_dispel()
        return case, effect, "arc", "druid", "ally"
    case = SealAnchor()
    case.setUp()
    _, effect = case.sealed()
    return case, effect, "dispeller", "sealer", None


def check(kind):
    case, effect, actor, caster, recipient = prepare(kind)
    try:
        db = case.db
        starting = c.load(db, actor)
        relocate(case, caster)
        relocate(case, actor)
        remote = atlas.presence(db, actor)
        request = dict(op="cast", actor=actor, effect_id=effect, spell=DISPEL, distance_m=1, requirements=req(DISPEL),
                       vitality=False, observed="attested", public=True)
        before = c.load(db, actor)["resources"]["mp"]
        out = execute(case, "anchor-refusal", [request], Rolls(), dm=True)
        assert not out["accepted"] and (out["draws"], out["revision_change"]) == (0, 0), out
        assert c.load(db, actor)["resources"]["mp"] == before
        assert db.execute("SELECT 1 FROM effect WHERE id=?", (effect,)).fetchone()
        assert not db.execute("SELECT 1 FROM dispel_attempt WHERE effect=?", (effect,)).fetchone()
        if recipient:
            # The spell follows its recipient, even across a place boundary from its original location.
            relocate(case, recipient)
        else:
            # Fixed location case: keep the originating caster away.
            encounter.save(db, actor, starting)
        location = atlas.presence(db, actor)
        batch = dict(id="legal-anchor", expected_revision=k.state(db)["revision"], actions=[request])
        dice = Rolls(20, 1)
        applied = k.transact(db, batch, dice, dm=True)
        assert applied["outcomes"][0]["applied"] and dice.draws == 2
        assert not db.execute("SELECT 1 FROM effect WHERE id=?", (effect,)).fetchone()
        assert k.transact(db, batch, Rolls(), dm=True) == applied
        try:
            k.transact(db, batch, Rolls())
        except ValueError as err:
            assert "DM adjudication required" in str(err)
        else:
            raise AssertionError("unauthorized receipt replay")
        return dict(kind=kind, initial_negative_place=remote, refused=out, accepted_place=location,
                    paid_mp=applied["outcomes"][0]["payment"]["mp"], exact_retry=True, no_unauthorized_replay=True)
    finally:
        case.doCleanups()


if __name__ == "__main__":
    print(json.dumps([check(kind) for kind in ("seal", "creature", "recovery", "zone")], indent=2))
