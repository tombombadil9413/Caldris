"""Adversarial M8 personal-beta checks using disposable synthetic saves."""
from contextlib import closing
import json
import sys

from engine import atlas, characters as c, host, kernel as k, portable, scope, world
from independent_probe import Rolls
from test_m61 import ready
from test_m8_creatures import Creatures
from test_m8_round2_b import Round2
from test_stream_a_rituals import RECOVERY, Rituals
from test_stream_a_spells import WardsAndBurdens, ref


def txn(case, key, op, *, dice=(), dm=False, **fields):
    request = dict(id=key, expected_revision=k.state(case.db)["revision"], actions=[dict(op=op, **fields)])
    before = k.state(case.db)
    rng = Rolls(*dice)
    try:
        result = k.transact(case.db, request, rng, dm=dm)
    except ValueError as err:
        return dict(accepted=False, draws=rng.draws, error=str(err), state_unchanged=k.state(case.db) == before)
    return dict(accepted=True, draws=rng.draws, receipt=result["outcomes"][0], request=request, result=result)


def setup_events(case, kind, due, actors, effect=None):
    pack = ready()
    pack["milestone"][0].update(at=(due if kind == "private" else due + 86400), scope="a")
    if effect:
        pack["milestone"][0]["effect"] = effect
    pack["quest"][0]["deadline"]["at"] = due + 172800
    world.install(case.db, pack)
    for actor in actors:
        assert txn(case, f"locate-{actor}", "locate_fixture", actor=actor, place="a", dm=True)["accepted"]
    if kind == "decision":
        assert txn(case, "schedule", "schedule", id="public-gate", due=due, notice="Choose", decision=True,
                   public=True, dm=True)["accepted"]


def settle(case, kind):
    if kind == "decision":
        return txn(case, "answer", "answer", id="public-gate", choice="Continue")
    task = host.next_step(case.db)["pending"][0]["id"]
    return txn(case, "settle", "settle_pending", id=task, guard=scope.guard(case.db), basis="Synthetic",
               effect=dict(feature="access", value="open"), dm=True)


def snapshot(case, label):
    archive = case.root / f"{label}.zip"
    digest = portable.export(case.db, archive)["sha256"]
    dst = case.root / label
    portable.verified_restore(archive, dst, digest)
    return k.connect(dst / "state.sqlite")


def harvest(stop, due):
    case = Creatures()
    case.setUp()
    try:
        _, material, _, _ = case.harvest_world()
        case.kill("bear")
        setup_events(case, stop, due, ["pc", "bear"])
        terms = dict(actor="pc", creature="bear", material=material, quantity={"count": 1},
                     check=dict(attribute="INT", skill="Survival", dc=10), tools=[],
                     feasibility="Intact hide", risk="None", seconds=1800, safe=True, basis="Synthetic butchery", public=True)
        first = txn(case, "harvest-1", "harvest", dm=True, dice=(20,), **terms)
        state = k.state(case.db)
        end = host.next_step(case.db)
        remains = c.load(case.db, "bear")["creature"]
        frame = dict(first=first, clock=state["seconds"], next=end,
                     saved_work=remains["work"].get(material["id"]), attempts=len(remains["attempts"]))
        if first["accepted"] and end["required"]:
            with closing(snapshot(case, "harvest-stop")) as restored:
                frame["restored_next"] = host.next_step(restored)
                frame["exact_retry"] = k.transact(restored, first["request"], Rolls(), dm=True) == first["result"]
                assert frame["exact_retry"]
            frame["settlement"] = settle(case, stop)
            frame["resumed"] = txn(case, "harvest-2", "harvest", dm=True, dice=(20,), **terms)
            frame["final_clock"] = k.state(case.db)["seconds"]
            frame["final_attempts"] = len(c.load(case.db, "bear")["creature"]["attempts"])
        if not first["accepted"]:
            recovery = txn(case, "pause-earlier", "advance", seconds=due - 1, dm=True)
            assert recovery["accepted"], recovery
            delivery = txn(case, "reach-boundary", "advance", seconds=1, dm=True)
            assert delivery["accepted"] and host.next_step(case.db)["required"], delivery
            assert settle(case, stop)["accepted"]
            frame["workaround"] = txn(case, "retry-after-separate-advance", "harvest", dm=True, dice=(20,), **terms)
            frame["workaround_final_clock"] = k.state(case.db)["seconds"]
        portable.validate(case.db)
        return frame
    finally:
        case.doCleanups()


def battle(stop):
    case = Round2()
    case.setUp()
    try:
        case.make("npc")
        setup_events(case, stop, 2, ["pc", "npc"])
        assert txn(case, "second-event", "schedule", id="at-four", due=4, notice="A second decision", decision=True,
                   public=True, dm=True)["accepted"]
        assert txn(case, "battle", "start_battle", actors=["pc", "npc"], public=True, dice=(19, 2))["accepted"]
        assert txn(case, "pc-turn", "end_turn", actor="pc", public=True)["accepted"]
        last = txn(case, "npc-turn", "end_turn", actor="npc", public=True)
        assert last["accepted"], last
        def round_state(db):
            return dict(db.execute("SELECT round,turn,boundary_pending,remaining FROM battle").fetchone())
        with closing(snapshot(case, "battle-stop")) as restored:
            assert k.transact(restored, last["request"], Rolls()) == last["result"]
            saved = round_state(restored)
        assert settle(case, stop)["accepted"]
        clock = k.state(case.db)["seconds"]
        motion = txn(case, "pc-early-move", "move", actor="pc", meters=1, public=True)
        return dict(receipt=last["receipt"], restored_battle=saved, next=host.next_step(case.db),
                    after_settlement_clock=clock, pc_move=motion, second_event=case.db.execute(
                    "SELECT resolved FROM scheduled WHERE id='at-four'").fetchone()[0])
    finally:
        case.doCleanups()


def rest(stop):
    case = Rituals()
    case.setUp()
    try:
        case.druid()
        case.make("ally")
        case.begin("druid", RECOVERY, "ally")
        case.go("druid", 1800)
        now = k.state(case.db)["seconds"]
        setup_events(case, stop, now + 28800, ["druid", "ally"])
        assert txn(case, "hurt", "spend_resource", actor="ally", pool="hp", amount=15, reason="Synthetic")["accepted"]
        out = txn(case, "rest", "rest", actor="ally", seconds=28800, safe=True, dice=(5,))
        assert out["accepted"]
        waiting = host.next_step(case.db)
        with closing(snapshot(case, "rest-stop")) as restored:
            assert k.transact(restored, out["request"], Rolls()) == out["result"]
            hp = c.load(restored, "ally")["resources"]["hp"]
        return dict(dice=out["draws"], receipt=out["receipt"], boundary=waiting, restored_hp=hp,
                    recovered_effects=case.effects("ally"), exact_retry=True)
    finally:
        case.doCleanups()


def portable_workshop_close(background):
    case = Round2()
    case.setUp()
    try:
        setup_events(case, "private", 30, ["pc"], dict(kind="feature", feature="access", value="closed"))
        recipe = ref("fixture.recipe")
        case.tx("learn_recipe", recipe=recipe, source="Synthetic")
        case.tx("start_project", project="portable", recipe=recipe, station="fixture.equipment",
                batch=1, quality="standard")
        if background:
            case.tx("queue_project", project="portable", seconds=60)
            result = case.tx("advance", actor=None, public=None, seconds=60)
        else:
            result = case.tx("work_project", project="portable", seconds=60)
        next_work = txn(case, "closed-work", "work_project", actor="pc", project="portable", seconds=60, public=True)
        portable.validate(case.db)
        return dict(closed=not atlas.accessible(case.db, "a"), receipt=result, next_work=next_work,
                    worked=c.load(case.db, "pc")["projects"]["portable"]["worked"])
    finally:
        case.doCleanups()


def linked_travel():
    case = WardsAndBurdens()
    case.setUp()
    try:
        splint = ref("verdance.natural_splint")
        case.adept("dru", splint)
        for who in ("pc", "doc", "outsider"):
            case.make(who)
        setup_events(case, "private", k.state(case.db)["seconds"] + 172800, ["dru", "pc", "doc", "outsider"])
        effect = case.put("dru", splint, "pc")["effect_id"]
        for who in ("pc", "doc"):
            departed = txn(case, f"walk-{who}", "travel", actor=who, route="ab", mode="walk",
                           background=True, party="pair", dm=True)
            assert departed["accepted"], departed
        for who in ("pc", "doc"):
            assert atlas.presence(case.db, who)["kind"] == "travel"
        base = dict(attribute="INT", skill="Medicine", modifier=0, dc=10, stakes="Splint", public=True, dm=True)
        remote = txn(case, "remote-splint", "character_check", actor="outsider", subject="pc", linked=[effect], dice=(12,), **base)
        regular = txn(case, "plain-splint", "character_check", actor="doc", dice=(12,), **base)
        linked = txn(case, "travel-splint", "character_check", actor="doc", subject="pc", linked=[effect], dice=(12,), **base)
        assert not remote["accepted"] and remote["draws"] == 0
        assert regular["accepted"] and linked["accepted"]
        assert linked["receipt"]["total"] == regular["receipt"]["total"] + 2
        return dict(remote=remote, legal_bonus=2, one_draw=linked["draws"], effect_preserved=bool(
            case.db.execute("SELECT 1 FROM effect WHERE id=?", (effect,)).fetchone()))
    finally:
        case.doCleanups()


def travel_assistance():
    case = Round2()
    case.setUp()
    try:
        for who in ("target", "helper", "outsider"):
            case.make(who)
        setup_events(case, "private", 172800, ["pc", "target", "helper", "outsider"])
        for who in ("pc", "target", "helper"):
            departed = txn(case, f"travel-{who}", "travel", actor=who, route="ab", mode="walk",
                           background=True, party="group", dm=True)
            assert departed["accepted"], departed
        battle = txn(case, "battle", "start_battle", actors=["pc", "helper", "target"], public=True, dice=(20, 10, 1))
        assert battle["accepted"], battle
        opposition = dict(attribute="STR", skill="Athletics", modifier=0)
        shoved = txn(case, "shove", "maneuver", name="shove", actor="pc", target="target", outcome="prone", public=True,
                    opposition=dict(attacker=opposition, defender=opposition, binary="threshold"), dice=(19, 2))
        assert shoved["accepted"] and shoved["receipt"]["applied"], shoved
        assert txn(case, "pc-end", "end_turn", actor="pc", public=True)["accepted"]
        terms = dict(target="target", source="pc", condition="prone", reason="Helps up", route="assist",
                     adjacent=True, public=True)
        remote = txn(case, "remote-assist", "release_condition", actor="outsider", **terms)
        helper = txn(case, "helper-assist", "release_condition", actor="helper", **terms)
        assert not remote["accepted"] and remote["draws"] == 0
        assert helper["accepted"] and helper["receipt"]["released"], helper
        assert not case.db.execute("SELECT 1 FROM condition_instance WHERE target='target'").fetchone()
        portable.validate(case.db)
        return dict(remote=remote, helper_released=True, condition_removed=True)
    finally:
        case.doCleanups()


def main():
    cases = {
        "harvest_private_before": (harvest, "private", 1799),
        "harvest_private_exact": (harvest, "private", 1800),
        "harvest_public_exact": (harvest, "decision", 1800),
        "harvest_private_after": (harvest, "private", 1801),
        "battle_private": (battle, "private"),
        "battle_public": (battle, "decision"),
        "rest_private": (rest, "private"),
        "rest_public": (rest, "decision"),
        "linked_travel": (linked_travel,),
        "travel_assistance": (travel_assistance,),
        "portable_foreground_close": (portable_workshop_close, False),
        "portable_background_close": (portable_workshop_close, True),
    }
    failed = False
    for key in sys.argv[1:] or cases:
        probe, *args = cases[key]
        try:
            print(json.dumps(dict(check=key, output=probe(*args)), sort_keys=True), flush=True)
        except Exception as err:
            print(json.dumps(dict(check=key, harness_error=repr(err))), flush=True)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
