"""Native fixed-workshop manufacture using the published Dagger recipe and a synthetic location.

Run with PYTHONPATH=.:tests python3.12 -B. Fixture administration uses the proposed shared entry point.
"""
import json

from engine import characters as c, kernel as k, professions, quantities as q
from test_m8_round2_b import Round2, ref
from test_m8_production import Manufacturing


def main():
    case = Round2()
    try:
        case.setUp()
        case.workshop()
        case.make("npc")
        case.admin(op="introduce_facility", id="fixed-forge", type=ref("forge"), place=ref("fixture.place"),
                   operator="pc", grade="basic", batch_limit=3, slots=1, operational=True)
        now = k.state(case.db)["seconds"]
        case.admin(op="grant_facility", id="smithing-permit", facility="fixed-forge",
                   grantor="pc", principal="pc", begins=now)
        station = dict(kind="fixed", id="fixed-forge", type=ref("forge"), grant="smithing-permit")
        recipe = ref("recipe.weapon.dagger")
        Manufacturing.stock(case, "pc", recipe)
        Manufacturing.stock(case, "npc", recipe)
        for who in ("pc", "npc"):
            case.tx("learn_recipe", actor=who, recipe=recipe, source="Synthetic instruction")
        planned = c.record(case.db, recipe, {"recipe"})
        original = {row["entry"]["id"]: case.held("pc", row["entry"]["id"]) for row in planned["inputs"]}
        args = dict(recipe=recipe, station=station, project="daggers", quality="standard", batch=2)
        revision = k.state(case.db)["revision"]
        try:
            case.tx("start_project", actor="npc", **args)
        except ValueError as denied:
            assert "grant" in str(denied)
        else:
            raise AssertionError("foreign grant accepted")
        assert k.state(case.db)["revision"] == revision
        started = case.tx("start_project", **args)
        case.tx("work_project", project="daggers", seconds=started["required_seconds"])
        finished = case.tx("finish_project", project="daggers", faces=[18])
        assert finished["status"] == "complete"
        assert "smithing-permit" not in json.dumps(finished)
        used = {key: value - case.held("pc", key) for key, value in original.items()}
        assert used == {row["entry"]["id"]: 2*q.amount(row) for row in planned["inputs"]}
        assert case.held("pc", "weapon.dagger") == 2*q.SCALE
        professions.audit_facilities(case.db)
        print(json.dumps(dict(recipe=recipe, batch=2, work_seconds=started["required_seconds"],
                              materials_in_sale_subunits=used, foreign_grant_refused=True, products=2,
                              private_grant_excluded=True), indent=2))
    finally:
        case.doCleanups()


if __name__ == "__main__":
    main()
