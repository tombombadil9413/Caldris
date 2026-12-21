"""Independent Phase 2 cross-system checks. Only disposable game fixtures are used."""
import json

from engine import atlas, characters as c, encounter, equipment as eq, kernel as k, portable, professions, world
from independent_probe import Rolls, execute
from test_integration import CapturedDoseCheckpoint
from test_m61 import ready
from test_m8_round2_b import Round2, ref
from test_stream_a_rituals import RECOVERY, Rituals
from test_stream_a_zones import VORTEX, Zones


def require(test, condition, **evidence):
    if not condition:
        raise AssertionError((test, evidence))


def keeper():
    case = Round2()
    try:
        case.setUp()
        case.reservoir()
        from pathlib import Path
        from engine.perk_review import import_review
        import_review(case.db, Path("review/Caldris-Perks-v0.1.zip"))
        key = ref("perk.spi.reservoir_keeper")
        row = c.record(case.db, key, {"perk"})
        stats = {name: max(value, row["natural_minima"].get(name, value))
                 for name, value in c.load(case.db, "pc")["stats"].items()}
        # Set the synthetic donor's qualifying XP and minimum stats before buying the real perk.
        case.document("pc", lambda a: a.update(xp=6000, stats=stats))
        baseline = k.state(case.db)["seconds"]
        action = dict(op="charge_bound_reservoir", actor="pc", lot="store", amount=1)
        plain = case.tx(**action)
        plain_seconds = k.state(case.db)["seconds"] - baseline
        case.tx("buy_perk", public=None, entry=key)
        before = c.load(case.db, "pc")["resources"]["mp"]
        start = k.state(case.db)["seconds"]
        trained = case.tx(**action)
        elapsed = k.state(case.db)["seconds"] - start
        actor = c.load(case.db, "pc")
        return dict(base_seconds=plain_seconds, perk_seconds=elapsed, expected_perk_seconds=40,
                    applied_catalogue_effect=c.perk_effects(case.db, actor), plain_transfer=plain["transferred"],
                    trained_transfer=trained["transferred"], donor_debit=before-actor["resources"]["mp"],
                    stored=eq.lot(actor, "store")["bound_mp"]["stored"])
    finally:
        case.doCleanups()


def prepare_recovery(case, who, target):
    return dict(op="ritual", actor=who, step="begin", cast=Rituals.spec(case, RECOVERY, target),
                attested=["prepared site", "appropriate materials"], public=True)


def reserved_spend():
    case = Rituals()
    try:
        case.setUp()
        case.druid()
        case.make("ally")
        initial = case.mp("druid")
        begin = case.begin("druid", RECOVERY, "ally")
        reserved = begin["reserved_mp"]
        available = c.spendable_mp(c.load(case.db, "druid"))
        action = dict(op="spend_resource", actor="druid", pool="mp", reason="Synthetic voluntary expenditure",
                      amount=available+1)
        result = execute(case, "spend-into-reservation", [action], Rolls())
        current = c.load(case.db, "druid")
        return dict(held_ritual_mp=reserved, prior_personal_mp=initial, prior_spendable_mp=available,
                    requested_voluntary_mp=action["amount"], current_personal_mp=current["resources"]["mp"],
                    reservation_remains=current.get("ritual", {}).get("cost"), **result)
    finally:
        case.doCleanups()


class CrossMana(CapturedDoseCheckpoint):
    spec = Rituals.spec


def cross_mana():
    case = CrossMana()
    try:
        case.setUp()
        case.make("ally")
        case.reservoir()
        case.tx("charge_bound_reservoir", lot="store", amount=1)
        case.tx("award_xp", public=None, amount=3000, source="role", reason="Synthetic")
        case.tx("raise_attribute", public=None, attribute="INT", points=1)
        case.tx("study_spell", spell=RECOVERY, method="master", source="Synthetic", seconds=10**7, faces=[20])
        manufacture, _ = case.make_dose()
        # Start the synthetic benchmark from a known fractional regeneration clock.
        case.document("pc", lambda sheet: sheet.update(mana_seconds=0))
        pri = c.load(case.db, "pc")
        declaration = prepare_recovery(case, "pc", "ally")
        declaration["cast"]["reservoirs"] = [dict(focus="store", limit=1, compartment="bound")]
        started = execute(case, "overlap-begin", [declaration], Rolls(), dm=True)
        require("start overlapping pauses", started["accepted"], result=started)
        both = c.load(case.db, "pc")
        printless = portable.export(case.db, case.root/"overlap.zip")
        portable.verified_restore(case.root/"overlap.zip", case.root/"overlap", printless)
        restored = k.connect(case.root/"overlap/state.sqlite")
        case.addCleanup(restored.close)
        case.db = restored
        one = c.load(restored, "pc")
        require("overlap state persists", both == one)
        result = case.tx("ritual", step="continue", seconds=6000)
        require("normal ritual completion", result["ritual"] == "completed", result=result)
        ended = c.load(restored, "pc")
        receipt = result["cast"]["payment"]
        paid = receipt["mp"] + sum(x["mp"] for x in receipt.get("compartments", []))
        require("same quote and actual payment", paid == both["ritual"]["cost"], receipt=receipt)
        bound = eq.lot(ended, "store")["bound_mp"]["stored"]
        require("no refill or duplicate debit", bound == 0 and ended["resources"]["mp"] == pri["resources"]["mp"]-receipt["mp"])
        require("same withheld capture", professions.reserved_capture(ended)==manufacture["capture_reserved"])
        case.tx("work_project", project="capture", seconds=manufacture["required_seconds"])
        made = case.tx("finish_project", project="capture", faces=[9])
        portable.validate(restored)
        return dict(withheld_while_ritual_open=manufacture["capture_reserved"], ritual_paid=receipt,
                    remaining_bound_mp=bound, captured_mp_paid=made["capture_paid"], trusted_restore=True)
    finally:
        case.doCleanups()


def traveling_zone():
    case = Zones()
    try:
        case.setUp()
        case.caster(VORTEX)
        pack = ready()
        pack["milestone"][0]["at"] = k.state(case.db)["seconds"] + 86400
        pack["quest"][0]["deadline"]["at"] = k.state(case.db)["seconds"] + 86400
        world.install(case.db, pack)
        for who in ("ev", "a", "b"):
            locate = execute(case, "locate-"+who, [dict(op="locate_fixture", actor=who, place="a")], Rolls(), dm=True)
            require("fixture placement", locate["accepted"], result=locate)
        travel = execute(case, "depart", [dict(op="travel", actor="b", route="ab", mode="walk", background=True)],
                         Rolls(), dm=True)
        require("native departure", travel["accepted"], result=travel)
        case.op(dict(op="advance", seconds=10))
        case.op(dict(op="start_battle", actors=["ev", "a"], public=True), [20, 5])
        zone = case.cast(VORTEX, [case.at("a")], [19, 1, 1])["zone"]
        before = case.hp("b")
        result = execute(case, "remote-zone-exposure", [dict(op="zone_exposure", zone=zone, exposed=[case.at("b")],
                         public=True)], Rolls(19, 1, 1), dm=True)
        return dict(effective_presence=atlas.presence(case.db, "b"), stored_origin=c.load(case.db, "b")["place"],
                    hp_lost=before-case.hp("b"), **result)
    finally:
        case.doCleanups()


def projected_capture():
    from engine import views
    case = CapturedDoseCheckpoint()
    try:
        case.setUp()
        lot = case.finished()
        case.make("npc")
        case.make("collector")
        case.tx("transfer_item", lot=lot, count=1, new_lot="resale", target="npc")
        case.tx("transfer_item", actor="npc", lot="resale", count=1, new_lot="gift", target="collector")
        result = views.view(case.db, dict(view="inventory", viewer="collector", args={}))
        row = next(row for row in result["data"]["lots"] if row["lot"] == "gift")
        return dict(recipient="collector", direct_sender="npc", projected_production_provenance=row.get("capture"))
    finally:
        case.doCleanups()


def native_workshop_closure():
    from test_m8_production import Manufacturing
    case = Round2()
    try:
        case.setUp()
        world.install(case.db, ready())
        def dm(ident, **action):
            result = execute(case, ident, [action], Rolls(), dm=True)
            require("native DM action", result["accepted"], result=result)
            return result
        dm("locate-crafter", op="locate_fixture", actor="pc", place="a")
        dm("introduce-forge", op="introduce_facility", id="working-forge", type=ref("forge"), place=ref("a"),
           operator="pc", grade="basic", batch_limit=3, slots=1, operational=True)
        dm("give-grant", op="grant_facility", id="private-grant", facility="working-forge", principal="pc",
           grantor="pc", begins=0)
        # Keep the synthetic world's unrelated milestone out of the 30-second work interval.
        recipe = ref("recipe.weapon.dagger")
        Manufacturing.stock(case, "pc", recipe)
        case.tx("learn_recipe", recipe=recipe, source="Synthetic")
        station = dict(kind="fixed", id="working-forge", type=ref("forge"), grant="private-grant")
        case.tx("start_project", project="dagger", recipe=recipe, station=station, batch=1, quality="standard")
        case.tx("queue_project", project="dagger", seconds=125)
        case.tx("advance", actor=None, public=None, seconds=30)
        dm("close", op="local_change", id="a", feature="access", value="closed", basis="Synthetic closure")
        stored = c.load(case.db, "pc")
        worked = stored["projects"]["dagger"]["worked"]
        require("exact boundary and no claim", worked == 30 and "assigned_work" not in stored
                and not case.db.execute("SELECT 1 FROM facility_claim").fetchone())
        refused = execute(case, "closed-resume", [dict(op="queue_project", actor="pc", project="dagger",
                          seconds=100, public=True)], Rolls())
        require("closed workshop refuses", not refused["accepted"] and refused["revision_change"] == 0)
        return dict(elapsed_work=worked, claim_released=True, refused=refused)
    finally:
        case.doCleanups()


def bound_terminal():
    case = Round2()
    try:
        case.setUp()
        case.reservoir()
        case.make("npc")
        before = k.state(case.db)
        donor = c.load(case.db, "pc")
        actions = [
            dict(op="charge_bound_reservoir", actor="pc", lot="store", amount=1, public=True),
            dict(op="transfer_item", actor="pc", lot="store", count=1, new_lot="received", target="npc", public=True),
        ]
        out = execute(case, "bound-nonterminal", actions, Rolls())
        require("bound charge is terminal", not out["accepted"] and "terminal" in out["error"]
                and k.state(case.db) == before and c.load(case.db, "pc") == donor)
        return out
    finally:
        case.doCleanups()


def timed_boundaries():
    answers = []
    for at in (599, 600, 601):
        case = Round2()
        try:
            case.setUp()
            case.make("npc")
            case.give("pc", "item.leather_boots", "boots")
            case.give("pc", "consumable.leather_wax", "wax")
            case.tx("schedule", actor=None, id="decision", due=at, notice="Choose first", decision=True)
            actions = [
                dict(op="use_item", actor="pc", lot="wax", target_lot="boots", safe=True, public=True),
                dict(op="transfer_item", actor="pc", lot="boots", count=1, new_lot="received", target="npc", public=True),
            ]
            out = execute(case, "treat-and-move", actions, Rolls())
            state = k.state(case.db)
            moved = any(eq.identity(g) == "received" for g in c.load(case.db, "npc")["gear"])
            answers.append(dict(scheduled_second=at, settled_second=state["seconds"], waiting=state["waiting"],
                                transfer_committed=moved, **out))
        finally:
            case.doCleanups()
    return answers


def ledger_coverage():
    from pathlib import Path
    from engine import catalogue_map as cm
    rows = {row["id"]: row for row in json.loads(Path("review/m8/ledger.json").read_text())}
    found = {
        "installed_capture_formula": list(cm.CAPTURE_FORMULAS),
        "installed_captured_dose": [key.replace("alchemy.", "consumable.", 1) for key in cm.CAPTURE_FORMULAS],
        "installed_area_dose": list(cm.AREA_DOSES),
        "installed_endurance_dose": [professions.ENDURANCE_KEY],
        "installed_repair_catalyst": ["consumable.repair_resin"],
    }
    return {family: {key: rows[key]["status"] for key in keys} for family, keys in found.items()}


if __name__ == "__main__":
    import sys
    names = sys.argv[1:] or ["keeper", "reserved_spend", "cross_mana", "traveling_zone", "projected_capture",
                              "native_workshop_closure", "bound_terminal", "timed_boundaries", "ledger_coverage"]
    failed = False
    for name in names:
        try:
            print(json.dumps({"check": name, "output": globals()[name]()}, sort_keys=True), flush=True)
        except Exception as error:
            failed = True
            print(json.dumps({"check": name, "harness_error": repr(error)}), flush=True)
    sys.exit(int(failed))
