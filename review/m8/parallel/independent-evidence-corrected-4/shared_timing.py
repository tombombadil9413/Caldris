"""Independent scheduler checks on disposable synthetic saves.

Run with PYTHONPATH=review/m8/parallel:.:tests from the QA checkout.
"""
from contextlib import closing
import json
import sys

from engine import atlas, author, characters as c, equipment as eq, host, kernel as k, portable, world
from independent_probe import Rolls, execute
from test_m61 import ready
from test_m8_production import Manufacturing
from test_m8_round2_b import Round2, ref
from test_stream_a_rituals import RECOVERY, Rituals


def dm(case, key, **action):
    result = execute(case, key, [action], Rolls(), dm=True)
    assert result["accepted"], result
    return result


def install(case, at=172800, effect=None):
    pack = ready()
    pack["milestone"][0].update(at=at, effect=effect or dict(kind="private"), scope="a")
    pack["quest"][0]["deadline"]["at"] = 172800
    world.install(case.db, pack)
    dm(case, "place-worker", op="locate_fixture", actor="pc", place="a")


def ordinary_reservoir(decision):
    case = Round2()
    case.setUp()
    try:
        focus = k.lookup(case.db, "fixture.focus")
        focus["version"] = 2
        focus["data"].update(reservoir_mp=10, charge_seconds_per_mp=60)
        author.author_import(case.db, [focus])
        pin = dict(id=focus["id"], version=2)
        case.document("pc", lambda actor: actor["gear"].append(dict(entry=pin, lot="test-focus", count=1)))
        install(case)
        dm(case, "walk", op="travel", actor="pc", route="ab", mode="walk", background=True)
        remaining = atlas.presence(case.db, "pc")["remaining"]
        case.tx("advance", actor=None, public=None, seconds=remaining - 120)
        if decision:
            case.tx("schedule", actor=None, id="interruption", due=86400 - 59,
                    notice="Stop before arriving", decision=True)
        before = c.load(case.db, "pc")["resources"]["mp"]
        action = dict(op="charge_reservoir", actor="pc", focus=pin, lot="test-focus", amount=2, seconds=120, public=True)
        request = dict(id="ordinary-charge", expected_revision=k.state(case.db)["revision"], actions=[action])
        result = k.transact(case.db, request, Rolls())
        after = c.load(case.db, "pc")
        presence = atlas.presence(case.db, "pc")
        assert result["outcomes"][0]["transferred"] == after["charges"]["test-focus"] == before - after["resources"]["mp"]
        receipt = portable.export(case.db, case.root / "ordinary.zip")
        portable.verified_restore(case.root / "ordinary.zip", case.root / "ordinary", receipt["sha256"])
        with closing(k.connect(case.root / "ordinary/state.sqlite")) as restored:
            restored_presence = atlas.presence(restored, "pc")
            assert k.transact(restored, request, Rolls()) == result
        before_answer = host.next_step(case.db)
        if decision:
            case.tx("answer", actor=None, public=None, id="interruption", choice="Proceed")
            case.tx("advance", actor=None, public=None, seconds=59)
        return dict(before_answer=before_answer, receipt=result["outcomes"][0], presence=presence,
                    restored_presence=restored_presence, final=atlas.presence(case.db, "pc"), exact_retry=True)
    finally:
        case.doCleanups()


def workshop_close(mode):
    case = Round2()
    case.setUp()
    try:
        if mode == "permit":
            install(case)
        else:
            install(case, 30, dict(kind="feature", feature="access", value="closed"))
        dm(case, "forge", op="introduce_facility", id="working-forge", type=ref("forge"), place=ref("a"),
           operator="pc", grade="basic", batch_limit=3, slots=1, operational=True)
        expires = {"ends": 30} if mode == "permit" else {}
        dm(case, "grant", op="grant_facility", id="grant", facility="working-forge", principal="pc", grantor="pc",
           begins=0, **expires)
        recipe = ref("recipe.weapon.dagger")
        Manufacturing.stock(case, "pc", recipe)
        case.tx("learn_recipe", recipe=recipe, source="Synthetic")
        station = dict(kind="fixed", id="working-forge", type=ref("forge"), grant="grant")
        case.tx("start_project", project="dagger", recipe=recipe, station=station, batch=1, quality="standard")
        if mode == "background":
            case.tx("queue_project", project="dagger", seconds=120)
            result = case.tx("advance", actor=None, public=None, seconds=120)
        else:
            result = case.tx("work_project", project="dagger", seconds=120)
        continued = execute(case, "resume-closed", [dict(op="work_project", actor="pc", project="dagger",
                            seconds=120, public=True)], Rolls())
        portable.validate(case.db)
        actor = c.load(case.db, "pc")
        return dict(worked=actor["projects"]["dagger"]["worked"], access=atlas.accessible(case.db, "a"),
                    receipt=result, continued=continued, active_claim=bool(case.db.execute(
                        "SELECT 1 FROM facility_claim").fetchone()), valid_save=True)
    finally:
        case.doCleanups()


def exact_boundary(operation, private):
    case = Round2()
    case.setUp()
    try:
        install(case, 600 if private else 172800)
        if not private:
            case.tx("schedule", actor=None, id="hold", due=600, notice="Choose before proceeding", decision=True)
        source = k.lookup(case.db, "fixture.spell")
        source["id"] = "fixture.study-spell"
        author.author_import(case.db, [source])
        spell = ref(source["id"])
        if operation == "research":
            initial = dict(op=operation, project="review", stage="concept", seconds=600, spell=spell, reason="Design", public=True)
        else:
            # Start exactly one six-hundred-second interval below the required credit.
            entry = source["data"]
            hours = entry.get("authored", {}).get("learning_hours", (1, 2, 6, 16, 40, 100)[entry["tier"]])
            credit_required = hours * 3600 * 20
            intelligence = c.derived(case.db, c.load(case.db, "pc"))["effective"]["INT"]
            case.document("pc", lambda actor: actor.setdefault("study", {}).update({
                spell["id"]: dict(version=spell["version"], credit=credit_required - 1200 * (10 + intelligence),
                                  required=credit_required)}))
            initial = dict(op=operation, spell=spell, method="independent", seconds=600, source="Manual", public=True)
        candidate = dict(initial, actor="pc")
        out = execute(case, operation + "-exact", [candidate], Rolls(19))
        final = c.load(case.db, "pc")
        return dict(transaction=out, boundary=host.next_step(case.db), seconds=k.state(case.db)["seconds"],
                    learned=spell in final["spells"], research=final.get("research", {}).get("review"),
                    study=final.get("study", {}).get(spell["id"]))
    finally:
        case.doCleanups()


def ritual_boundary(private):
    case = Rituals()
    case.setUp()
    try:
        case.druid()
        case.make("ally")
        now = k.state(case.db)["seconds"]
        pack = ready()
        pack["milestone"][0].update(at=now + (1800 if private else 86400), scope="a")
        pack["quest"][0]["deadline"]["at"] = now + 172800
        world.install(case.db, pack)
        for actor in ("druid", "ally"):
            dm(case, "locate-" + actor, op="locate_fixture", actor=actor, place="a")
        if not private:
            dm(case, "decision-at-ritual-end", op="schedule", id="stop", due=now + 1800,
               notice="Choose before proceeding", decision=True, public=True)
        first = case.begin("druid", RECOVERY, "ally")
        assert first["due_in"] == 1800, first
        result = case.go("druid", 1800)
        caster = c.load(case.db, "druid")
        portable.validate(case.db)
        return dict(receipt=result, effects=case.effects("ally"), boundary=host.next_step(case.db),
                    open_ritual="ritual" in caster)
    finally:
        case.doCleanups()


def endurance_at_rest_end():
    case = Round2()
    case.setUp()
    try:
        actor = c.load(case.db, "pc")
        normal_maximum = c.derived(case.db, actor)["maxima"]["sp"]
        case.give("pc", "consumable.endurance_elixir", "dose")
        dose = case.tx("use_item", lot="dose")
        active = c.load(case.db, "pc")
        active_maximum = c.derived(case.db, active)["maxima"]["sp"]
        assert active_maximum > normal_maximum
        case.tx("spend_resource", pool="sp", amount=active["resources"]["sp"], reason="Clear stamina", public=None)
        case.tx("advance", actor=None, public=None, seconds=dose["duration_seconds"] - 600)
        state = k.state(case.db)
        request = dict(id="rest-at-endurance-expiry", expected_revision=state["revision"],
                       actions=[dict(op="rest", actor="pc", seconds=600, safe=True)])
        result = k.transact(case.db, request, Rolls())
        stored = c.load(case.db, "pc")
        portable.validate(case.db)
        return dict(normal_maximum=normal_maximum, active_maximum=active_maximum, stored=stored["resources"]["sp"],
                    expired="consumable.endurance_elixir" not in stored["modifiers"],
                    reported=result["outcomes"][0]["resources"]["sp"],
                    exact_retry=k.transact(case.db, request, Rolls()) == result)
    finally:
        case.doCleanups()


def prompt_restore():
    case = Round2()
    case.setUp()
    try:
        case.give("pc", "item.leather_boots", "boots")
        case.give("pc", "consumable.leather_wax", "wax")
        secret = "Private synthetic notice"
        public = "Choose a route through the pass"
        case.tx("schedule", actor=None, id="hidden", due=550, decision=False, public=False, notice=secret)
        case.tx("schedule", actor=None, id="choice", due=600, decision=True, notice=public)
        start = host.look(case.db, {"viewer": "pc"})
        action = dict(op="use_item", actor="pc", lot="wax", target_lot="boots", safe=True, public=True)
        request = dict(id="wax-at-prompt", viewer="pc", guard=start["context"]["guard"], actions=[action])
        outcome = host.turn(case.db, request, Rolls())
        receipt = portable.export(case.db, case.root / "prompt.zip")
        portable.verified_restore(case.root / "prompt.zip", case.root / "prompt", receipt["sha256"])
        with closing(k.connect(case.root / "prompt/state.sqlite")) as restored:
            look = host.look(restored, {"viewer": "pc"})
            replay = host.turn(restored, request, Rolls())
        assert outcome["committed"] and replay["committed"] and replay["retry"], (outcome, replay)
        assert outcome["receipt"] == replay["receipt"]
        visible = [record["next"] for record in (outcome, look, replay)]
        assert all(record.get("prompt") == public for record in visible)
        assert all(secret not in json.dumps(record) for record in (outcome, look, replay))
        return dict(boundaries=visible, exact_retry_after_restore=True, unrelated_notice_visible=False)
    finally:
        case.doCleanups()


def main():
    checks = {
        "ordinary_at_arrival": (ordinary_reservoir, (False,)),
        "ordinary_partial_decision": (ordinary_reservoir, (True,)),
        "workshop_foreground": (workshop_close, ("foreground",)),
        "workshop_background": (workshop_close, ("background",)),
        "workshop_permit_expiry": (workshop_close, ("permit",)),
        "research_private_boundary": (exact_boundary, ("research", True)),
        "research_public_boundary": (exact_boundary, ("research", False)),
        "study_private_boundary": (exact_boundary, ("study_spell", True)),
        "study_public_boundary": (exact_boundary, ("study_spell", False)),
        "rest_at_endurance_expiry": (endurance_at_rest_end, ()),
        "ritual_private_boundary": (ritual_boundary, (True,)),
        "ritual_public_boundary": (ritual_boundary, (False,)),
        "prompt_restore": (prompt_restore, ()),
    }
    selected = sys.argv[1:] or list(checks)
    failed = False
    for name in selected:
        probe, args = checks[name]
        try:
            print(json.dumps(dict(check=name, output=probe(*args)), sort_keys=True), flush=True)
        except Exception as error:
            failed = True
            print(json.dumps(dict(check=name, harness_error=repr(error)), sort_keys=True), flush=True)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
