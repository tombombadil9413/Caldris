"""Synthetic Arcane Seal effective-presence probe, via native cast requests."""
import json

from engine import atlas, characters, features
from independent_probe import Rolls, execute, relocate
from test_m83_features import LV2, Objects, SEAL, req
from test_stream_a_antimagic import DISPEL


def scenario(leave):
    case = Objects()
    try:
        case.setUp()
        case.make("pc")
        case.learn("sealer", [SEAL], **LV2)
        case.learn("dispeller", [DISPEL], **LV2)
        box = case.box(hp=10)
        effect = case.op(dict(op="cast", actor="sealer", spell=SEAL, feature=box, distance_m=0,
                              requirements=req(SEAL), vitality=False, public=True))["effect_id"]
        if leave:
            # Set the two valid fixture places; all spell resolution uses the game transaction.
            relocate(case, "sealer")
            relocate(case, "dispeller")
        db = case.db
        place = features.row(db, box)["place"]
        effect_target = db.execute("SELECT target FROM effect WHERE id=?", (effect,)).fetchone()[0]
        before = characters.load(db, "dispeller")["resources"]["mp"]
        action = dict(op="cast", actor="dispeller", effect_id=effect, spell=DISPEL, distance_m=1,
                      requirements=req(DISPEL), vitality=False, observed="attested", public=True)
        result = execute(case, "seal-dispel", [action], Rolls(20, 1), dm=True)
        return dict(case="remote_container" if leave else "same_place_control", container_place=place,
                    dispeller_presence=atlas.presence(db, "dispeller"), effect_target=effect_target,
                    effect_target_presence=atlas.presence(db, effect_target),
                    mp_spent=before - characters.load(db, "dispeller")["resources"]["mp"],
                    seal_bonus_after=features.seal_bonus(db, box), **result)
    finally:
        case.doCleanups()


if __name__ == "__main__":
    print(json.dumps([scenario(False), scenario(True)], indent=2))
