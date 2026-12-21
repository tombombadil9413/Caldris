"""Independent gameplay probes against synthetic saves only.

From the repository root:
PYTHONPATH=review/m8/parallel:.:tests python3.12 -B review/m8/parallel/independent-evidence-final/recheck.py
"""
import json
import sys

from engine import atlas, characters, equipment, host, kernel, portable, world
from independent_probe import Rolls, execute
from test_m61 import ready
from test_m8_round2_b import Round2, ref
from test_m8_production import Manufacturing
from test_integration import AreaDoses, CapturedDoseCheckpoint
from test_m8_qa import QA


def with_arrival(operation):
    case = Round2()
    case.setUp()
    try:
        pack = ready()
        for event in (pack["milestone"][0], pack["quest"][0]["deadline"]):
            event["at"] = 172800
        world.install(case.db, pack)
        if operation == "charge":
            case.reservoir()
            action = dict(op="charge_bound_reservoir", actor="pc", lot="store", amount=1, public=True)
            duration = 60
        elif operation == "wax":
            case.give("pc", "item.leather_boots", "boots")
            case.give("pc", "consumable.leather_wax", "wax")
            action = dict(op="use_item", actor="pc", lot="wax", target_lot="boots", safe=True, public=True)
            duration = 600
        else:
            duration = 600
            action = dict(op="advance", seconds=duration)
        for ident, actions in (
            ("locate", [dict(op="locate_fixture", actor="pc", place="a")]),
            ("depart", [dict(op="travel", actor="pc", route="ab", mode="walk", background=True)]),
        ):
            result = execute(case, ident, actions, Rolls(), dm=True)
            assert result["accepted"], result
        remaining = atlas.presence(case.db, "pc")["remaining"]
        case.tx("advance", actor=None, public=None, seconds=remaining - duration)
        before = atlas.presence(case.db, "pc")
        assert before["remaining"] == duration, before
        mp_before = characters.load(case.db, "pc")["resources"]["mp"]
        outcome = execute(case, operation + "-at-arrival", [action], Rolls(), dm=operation == "advance")
        after = atlas.presence(case.db, "pc")
        final = characters.load(case.db, "pc")
        discovery = case.db.execute("SELECT 1 FROM discovery WHERE viewer='pc' AND item='b'").fetchone()
        pending_journey = case.db.execute("SELECT 1 FROM journey WHERE actor='pc'").fetchone()
        portable.validate(case.db)
        archive = case.root / "boundary.zip"
        receipt = portable.export(case.db, archive)
        destination = case.root / "boundary-restored"
        portable.verified_restore(archive, destination, receipt["sha256"])
        restored = kernel.connect(destination / "state.sqlite")
        try:
            restored_presence = atlas.presence(restored, "pc")
        finally:
            restored.close()
        return dict(before=before, after=after, restored_presence=restored_presence, destination_recorded=bool(discovery),
                    active_journey=bool(pending_journey), elapsed=kernel.state(case.db)["seconds"],
                    donor_mp_delta=final["resources"]["mp"]-mp_before,
                    validated_save=True, outcome=outcome)
    finally:
        case.doCleanups()


def time_boundary():
    case = Round2()
    case.setUp()
    try:
        case.make("npc")
        case.give("pc", "item.leather_boots", "boots")
        case.give("pc", "consumable.leather_wax", "wax")
        case.tx("schedule", actor=None, id="decision", due=600, notice="Choose first", decision=True)
        wax = dict(op="use_item", actor="pc", lot="wax", target_lot="boots", safe=True, public=True)
        move = dict(op="transfer_item", actor="pc", lot="boots", count=1, new_lot="gift", target="npc", public=True)
        request = dict(id="wax", expected_revision=kernel.state(case.db)["revision"], actions=[wax])
        used = kernel.transact(case.db, request, Rolls())
        waiting = kernel.state(case.db)["waiting"]
        owner_at_boundary = characters.load(case.db, "pc")
        assert waiting == "decision" and equipment.lot(owner_at_boundary, "boots")["leather_wax_until"] > 600
        assert kernel.transact(case.db, request, Rolls()) == used
        refused = execute(case, "blocked-move", [move], Rolls())
        assert not refused["accepted"] and refused["revision_change"] == refused["draws"] == 0, refused
        answered = execute(case, "answer-then-move", [dict(op="answer", id="decision", choice="Proceed"), move], Rolls())
        assert answered["accepted"], answered
        receipt = equipment.lot(characters.load(case.db, "npc"), "gift")
        return dict(waiting=waiting, replay_exact=True, refused=refused, answer_then_transfer=answered,
                    treatment_preserved=receipt["leather_wax_until"] > 600)
    finally:
        case.doCleanups()


def instantaneous_dose():
    case = Round2()
    case.setUp()
    try:
        case.make("npc")
        case.give("pc", "item.leather_boots", "boots")
        case.give("pc", "consumable.endurance_elixir", "endurance")
        request = dict(id="dose-and-gift", expected_revision=kernel.state(case.db)["revision"], actions=[
            dict(op="use_item", actor="pc", lot="endurance", public=True),
            dict(op="transfer_item", actor="pc", lot="boots", count=1, new_lot="gift", target="npc", public=True),
        ])
        result = kernel.transact(case.db, request, Rolls())
        assert len(result["outcomes"]) == 2 and result["outcomes"][0]["duration_seconds"] > 0
        assert equipment.lot(characters.load(case.db, "npc"), "gift")
        assert kernel.transact(case.db, request, Rolls()) == result
        return dict(elapsed=kernel.state(case.db)["seconds"], lot_transferred=True, exact_retry=True,
                    dose_effect_seconds=result["outcomes"][0]["duration_seconds"])
    finally:
        case.doCleanups()


def area_doses():
    checks = {}
    for name, dice_count, radius, low_face in (
        ("fire_burst", 2, 2, 1),
        ("freeze_burst", 2, 2, 1),
        ("starfire_ampoule", 5, 4, 1),
    ):
        case = AreaDoses()
        case.setUp()
        try:
            case.make("npc")
            case.make("third")
            key = f"consumable.{name}"
            case.give("pc", key, "burst")
            action = dict(op="use_item", actor="pc", public=True, lot="burst", area=case.declaration())
            denied = execute(case, name, [action], Rolls())
            assert not denied["accepted"] and denied["draws"] == 0, denied
            dice = Rolls(*([low_face] * (2 * (dice_count + 1))))
            out = execute(case, name, [action], dice, dm=True)
            assert out["accepted"] and out["outcome"]["radius_m"] == radius, out
            assert set(out["outcome"]["targets"]) == {"npc", "third"}
            assert out["draws"] == 2 * (dice_count + 1) and case.held("pc", key) == 0, out
            checks[name] = out
        finally:
            case.doCleanups()
    return checks


def mana_elixir():
    case = CapturedDoseCheckpoint()
    case.setUp()
    try:
        case.document("pc", lambda sheet: sheet["modifiers"].update({"fixture": {"INT": 1, "SPI": 4}}))
        case.document("pc", lambda sheet: sheet.update(xp=6000))
        case.tx("raise_attribute", attribute="SPI", points=1, public=None)
        max_mp = characters.derived(case.db, characters.load(case.db, "pc"))["maxima"]["mp"]
        case.document("pc", lambda sheet: sheet["resources"].update(mp=max_mp))
        case.reservoir()
        case.tx("charge_bound_reservoir", lot="store", amount=10)
        case.tx("rest", seconds=28800, safe=True, public=None)
        formula = ref("alchemy.mana_elixir")
        station = Manufacturing.stock(case, "pc", formula)
        case.tx("learn_recipe", recipe=formula, source="Synthetic")
        start = case.tx("start_project", recipe=formula, project="elixir", quality="standard", batch=1, station=station,
                        reservoirs=[dict(focus="store", compartment="bound", limit=10)])
        case.tx("work_project", project="elixir", seconds=start["required_seconds"])
        finished = case.tx("finish_project", project="elixir", faces=[16])
        paid = finished["capture_paid"]
        lot = "output/elixir/0"
        carried = equipment.lot(characters.load(case.db, "pc"), lot)
        assert carried["capture"]["mp"] == paid == 24, finished
        portable.validate(case.db)
        case.tx("spend_resource", pool="mp", amount=characters.load(case.db, "pc")["resources"]["mp"], reason="Test empty mana capacity", public=None)
        used = case.tx("use_item", lot=lot, faces=[6, 6, 6, 6])
        assert used["restored"] == 24, used
        assert case.held("pc", "consumable.mana_elixir") == 0
        portable.validate(case.db)
        return dict(max_mp=max_mp, reserved=start["capture_reserved"], paid=paid, used=used)
    finally:
        case.doCleanups()


def decision_prompt():
    observed = {}
    prompt = "Choose whether to allow the visitor"
    for kind in ("advance", "wax"):
        case = Round2()
        case.setUp()
        try:
            case.give("pc", "item.leather_boots", "boots")
            case.give("pc", "consumable.leather_wax", "wax")
            case.tx("schedule", actor=None, id="visitor", due=600, notice=prompt, decision=True)
            if kind == "advance":
                action = dict(op="advance", seconds=600)
            else:
                action = dict(op="use_item", actor="pc", lot="wax", target_lot="boots", safe=True, public=True)
            look = host.look(case.db, {"viewer": "pc"})
            result = host.turn(case.db, dict(id="host-" + kind, viewer="pc", guard=look["context"]["guard"],
                                             actions=[action], adjudicate=True), Rolls())
            assert result["committed"] and result["next"]["decision"] == "visitor", result
            rebuilt = host.look(case.db, {"viewer": "pc"})
            observed[kind] = dict(next_step=result["next"], receipt=result["receipt"]["outcomes"][0],
                                  turn_contains_prompt=prompt in json.dumps(result),
                                  cold_look_contains_prompt=prompt in json.dumps(rebuilt))
        finally:
            case.doCleanups()
    return observed


def solo_escape():
    case = QA()
    case.setUp()
    try:
        case.learn("sn", [ref("verdance.root_grip")])
        case.make("foe")
        case.world("sn", "foe")
        assert case.grip()["restraint"] == {"condition": "hampered"}
        case.walk("foe")
        case.tick(10)
        before = atlas.presence(case.db, "foe")
        assert before["kind"] == "travel" and before["terms"]["pace_divisor"] == 2
        assert "party" not in before["terms"]
        escape = dict(op="release_condition", actor="foe", target="foe", source="sn",
                      condition="hampered", route="escape", reason="Tears free", public=True,
                      ability=dict(attribute="STR", skill="Athletics"))
        outcome = execute(case, "solo-self-escape", [escape], Rolls(20, 1))
        after = atlas.presence(case.db, "foe")
        return dict(before=before, after=after, outcome=outcome)
    finally:
        case.doCleanups()


if __name__ == "__main__":
    requested = set(sys.argv[1:])
    failed = False
    for name, probe, args in (
        ("time_boundary", time_boundary, ()),
        ("ordinary_advance_at_arrival", with_arrival, ("advance",)),
        ("wax_at_arrival", with_arrival, ("wax",)),
        ("bound_charge_at_arrival", with_arrival, ("charge",)),
        ("solo_escape", solo_escape, ()),
        ("decision_prompt", decision_prompt, ()),
        ("instantaneous_dose", instantaneous_dose, ()),
        ("area_doses", area_doses, ()),
        ("mana_elixir", mana_elixir, ()),
    ):
        if requested and name not in requested:
            continue
        try:
            print(json.dumps(dict(check=name, output=probe(*args)), sort_keys=True), flush=True)
        except Exception as err:
            failed = True
            print(json.dumps(dict(check=name, harness_error=repr(err)), sort_keys=True), flush=True)
    sys.exit(int(failed))
