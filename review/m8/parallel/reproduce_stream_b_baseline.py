"""Run on baseline or candidate with PYTHONPATH=.:tests python -B <this file>."""
import json

from engine import characters as c, kernel as k
from test_m3 import Faces
from test_m83_features import LV2, VIGOR, Modifiers
from test_m4 import M4


class CountingDie:
    def __init__(self):
        self.draws = 0

    def randint(self, low, high):
        self.draws += 1
        return 10


def vigor_nonanimal():
    fixture = Modifiers()
    try:
        fixture.setUp()
        fixture.learn("caster", [VIGOR], **LV2)
        fixture.make("pc")
        fixture.spawn("tree", "creature.elder_treant")
        before = c.load(fixture.db, "caster")["resources"]["mp"]
        try:
            effect = fixture.put("caster", VIGOR, "tree")
        except ValueError as error:
            return dict(accepted=False, error=str(error))
        after = c.load(fixture.db, "caster")["resources"]["mp"]
        return dict(accepted=True, effect_exists=bool(fixture.db.execute(
            "select 1 from effect where id=? and target='tree'", (effect,)).fetchone()), spent_mp=before - after)
    finally:
        fixture.doCleanups()


def malformed_defender():
    fixture = M4()
    try:
        fixture.setUp()
        fixture.make("foe")
        db = fixture.db
        rev = k.state(db)["revision"]
        k.transact(db, dict(id="battle", expected_revision=rev,
                            actions=[dict(op="start_battle", actors=["pc", "foe"], public=True)]), Faces([18, 2]))
        before = k.state(db)
        resources = c.load(db, "pc")["resources"]
        dice = CountingDie()
        terms = dict(attribute="STR", skill="Athletics", modifier=0)
        action = dict(op="maneuver", actor="pc", name="shove", target="foe", outcome="displaced", public=True,
                      opposition=dict(attacker=terms, defender=terms | {"extra": True}, binary="threshold"))
        try:
            k.transact(db, dict(id="invalid-opposition", expected_revision=before["revision"], actions=[action]), dice, dm=True)
        except ValueError as refused:
            return dict(error=str(refused), draws=dice.draws, state_unchanged=k.state(db) == before,
                        resources_unchanged=c.load(db, "pc")["resources"] == resources,
                        dice_row_exists=bool(db.execute("select 1 from dice where action='invalid-opposition'").fetchone()))
        raise AssertionError("malformed defender accepted")
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    print(json.dumps(dict(animal_vigor_nonanimal=vigor_nonanimal(), malformed_opposition=malformed_defender()), indent=2))
