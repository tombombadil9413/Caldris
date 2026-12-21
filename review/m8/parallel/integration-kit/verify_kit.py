"""Run inside the extracted kit. Every native command names its database with --db. Uses only bundled code."""
import json
import os
import subprocess
import sys
import tempfile
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / "runtime"
CLI = str(RUNTIME / "caldris.py")
results = {}
tmp = Path(tempfile.mkdtemp(prefix="caldris-kit-"))


def require(ok, message):
    if not ok:
        raise SystemExit("KIT FAILURE: " + message)


def cli(*args, db=None, expected=0, runtime=RUNTIME, cwd=None):
    prefix = ["--db", str(db)] if db else []
    done = subprocess.run([sys.executable, "-B", str(runtime / "caldris.py"), *prefix, *args], cwd=cwd or tmp,
                          capture_output=True, text=True, timeout=300)
    require(done.returncode == expected, f"{args[:2]}: {done.stderr or done.stdout}")
    text = done.stdout.strip() or done.stderr.strip()
    return json.loads(text) if text.startswith(("{", "[")) else {"text": text}


def restore(name):
    seed = ROOT / "seeds" / f"seed-{name}.zip"
    digest = json.loads((ROOT / "seeds" / f"seed-{name}.receipt.json").read_text())["sha256"]
    slot = tmp / f"slot-{name}"
    info = cli("verify-restore", str(seed), str(slot), digest)
    cli("verify", db=slot / "state.sqlite")
    return slot / "state.sqlite", info


def turn(db, key, actions, viewer, dm=False, expected=0, request=None):
    guard = cli("look", json.dumps({"viewer": viewer}), db=db)["context"]["guard"]
    q = request or dict(id=key, guard=guard, viewer=viewer, actions=actions, adjudicate=dm)
    out = cli("turn", json.dumps(q), db=db, expected=expected)
    return out, q


def revision(db):
    return cli("status", db=db)["revision"]


# 0. Integrity: every shipped file against the archive-embedded runtime identity.
source = json.loads((ROOT / "SOURCE.json").read_text())
for name, digest in source["seeds"].items():
    require(hashlib.sha256((ROOT / "seeds" / f"seed-{name}.zip").read_bytes()).hexdigest() == digest, "seed digest " + name)
results["runtime_commit"] = source["runtime_commit"]

# 1. Migration inputs: the frozen M8.2 holds and M8.3 ward restore through the verified chain into this runtime.
for name in ("m82-holds", "m83-ward"):
    receipt = json.loads((ROOT / "migration-inputs" / f"{name}.receipt.json").read_text())
    slot = tmp / f"mig-{name}"
    info = cli("verify-restore", str(ROOT / "migration-inputs" / f"{name}.zip"), str(slot), receipt["sha256"])
    cli("verify", db=slot / "state.sqlite")
    results["migrated_" + name] = info.get("runtime", {}).get("sha256", "accepted")

# 2. Prior readers refuse every schema 11 archive cleanly and create no destination.
seed = ROOT / "seeds/seed-workshop.zip"
digest = json.loads((ROOT / "seeds/seed-workshop.receipt.json").read_text())["sha256"]
for label in ("prior-reader-271e3b7", "prior-reader-7e24772"):
    dest = tmp / ("refused-" + label)
    done = subprocess.run([sys.executable, "-B", str(ROOT / label / "caldris.py"), "verify-restore", str(seed), str(dest), digest],
                          cwd=tmp, capture_output=True, text=True)
    require(done.returncode != 0 and not dest.exists(), f"{label} must refuse and create no destination")
    results["refused_" + label] = (done.stderr or done.stdout).strip().splitlines()[-1][:200]

# 3. Fixed workshop: DM-only administration before replay, exact retry, authorized permit, Keen Edge.
db, _ = restore("workshop")
facility = dict(op="introduce_facility", id="demonstration", type={"id": "bench", "version": 1},
                place={"id": "fixture.place", "version": 1}, operator="pc", grade="basic", batch_limit=4, slots=1, operational=True)
before = revision(db)
refused, _ = turn(db, "player-intro", [facility], "pc", dm=False, expected=1)
require(refused["rejected"] == "invalid" and "DM adjudication required" in refused["error"], "player facility refusal")
require(revision(db) == before, "refused request changed the revision")
done, request = turn(db, "dm-intro", [facility], "pc", dm=True)
require(done["committed"] and revision(db) == before + 1, "DM introduction")
replay, _ = turn(db, "dm-intro", None, "pc", request=request, dm=True)
require(replay["retry"] and replay["receipt"] == done["receipt"], "exact DM retry")
unauth, _ = turn(db, "dm-intro", None, "pc", request=dict(request, adjudicate=False), expected=1)
require(unauth["rejected"] == "invalid" and "receipt" not in unauth, "unauthorized replay refused before receipt lookup")
grant = dict(op="grant_facility", id="primary", facility="demonstration", principal="pc", grantor="pc", begins=0)
turn(db, "dm-grant", [grant], "pc", dm=True)
station = dict(kind="fixed", id="demonstration", type={"id": "bench", "version": 1}, grant="primary")
edge = dict(op="start_project", actor="pc", project="edge", recipe={"id": "binding.keen_edge", "version": 1},
            vessel="dagger", quality="standard", batch=1, station="fixture.equipment", public=True)
bad, _ = turn(db, "no-bench", [edge], "pc", expected=1)
require("fixed workshop" in bad["error"], "a portable station cannot run the fixed-workshop technique")
started, _ = turn(db, "edge-start", [dict(edge, station=station)], "pc")
require(started["receipt"]["outcomes"][0]["spent_mp"] == 2, "Keen Edge start pays exactly 2 MP")
results["workshop"] = "DM-only administration, exact retry, refused replay, native Keen Edge start"
saved = cli("export", str(tmp / "workshop-progress.zip"), db=db)
slot = tmp / "workshop-fresh"
cli("verify-restore", str(tmp / "workshop-progress.zip"), str(slot), saved["sha256"])
again, _ = turn(slot / "state.sqlite", "dm-intro", None, "pc", request=request, dm=True)
require(again["retry"] and again["receipt"] == done["receipt"], "exact retry after restore")

# 4. Area dose: DM-only before replay; targets prevalidated before any roll.
db, _ = restore("dose")
harm = dict(dr=0, penetration=0, susceptibility="ordinary", wound="acute", lethal=False, injury_dc=14, binary="threshold")
area = dict(point="Stone slab", distance_m=10, exposed=[dict(target="npc", basis="Near", separation_m=1, harm=harm),
                                                       dict(target="third", basis="Near", separation_m=2, harm=harm)])
dose = dict(op="use_item", actor="pc", public=True, lot="burst", area=area)
before = revision(db)
out, _ = turn(db, "dose-player", [dose], "pc", expected=1)
require("DM" in out["error"] and revision(db) == before, "player area dose refused")
bad = dict(dose, area=dict(area, exposed=[area["exposed"][0], dict(area["exposed"][1], separation_m=99)]))
out, _ = turn(db, "dose-bad", [bad], "pc", dm=True, expected=1)
require(revision(db) == before and "range" in out["error"], "malformed second participant refused before any roll")
out, request = turn(db, "dose-dm", [dose], "pc", dm=True)
require(set(out["receipt"]["outcomes"][0]["targets"]) == {"npc", "third"}, "both targets resolved")
replay, _ = turn(db, "dose-dm", None, "pc", request=request, dm=True)
require(replay["retry"] and replay["receipt"] == out["receipt"], "exact area retry")
results["area_dose"] = "DM-only, prevalidated, exact retry"

# 5. Ritual, reservoir compartment and mana accounting.
db, _ = restore("caster")
spell = {"id": "verdance.accelerate_recovery", "version": 1}
requirements = ["prepared site", "appropriate materials"]
cast = dict(target="ally", spell=spell, distance_m=0, vitality=False, requirements=json.loads(
    subprocess.check_output([sys.executable, "-B", "-c", "import sys,json;sys.path.insert(0,'.');from engine import catalogue_map as c;"
                             "print(json.dumps(c.SPELLS['verdance.accelerate_recovery']['program']['requirements']))"],
                            cwd=RUNTIME, text=True)), reservoirs=[dict(focus="store", compartment="bound", limit=1)])
sheet0 = cli("sheet", "druid", db=db)
begun, _ = turn(db, "ritual-begin", [dict(op="ritual", actor="druid", step="begin", cast=cast, attested=requirements, public=True)], "druid", dm=True)
reserved = begun["receipt"]["outcomes"][0]["reserved_mp"]
sheet1 = cli("sheet", "druid", db=db)
require(sheet1["resources"]["mp"] == sheet0["resources"]["mp"], "a ritual reservation is not a debit")
blocked, _ = turn(db, "ritual-cast", [dict(op="cast", actor="druid", **cast, public=True)], "druid", expected=1)
require("ritual in progress" in blocked["error"], "no other activity during a ritual")
finished, _ = turn(db, "ritual-go", [dict(op="ritual", actor="druid", step="continue", seconds=5000, public=True)], "druid")
outcome = finished["receipt"]["outcomes"][0]
require(outcome["ritual"] == "completed", "ritual completed")
paid = outcome["cast"]["payment"]
total = paid["mp"] + sum(paid.get("reservoirs", {}).values()) + sum(d["mp"] for d in paid.get("compartments", []))
require(total == reserved, "the reserved quote is paid exactly once across compartments")
results["ritual_reservoir"] = dict(reserved=reserved, paid=total)

# 6. Charged reaction: Clear Thought spends exactly one charge and one reaction before the fear roll.
db, _ = restore("reaction")
fear = dict(op="creature_ability", target="pc", ability="fear", distance_m=5, visible=True, reason="Synthetic contest", public=True)
clear = dict(lot="tunic", binding={"id": "enchant.clear_thought", "version": 1})
before = revision(db)
bad, _ = turn(db, "fear-bad", [dict(fear, actor="wt", resistance_reaction=dict(clear, binding={"id": "enchant.deflection_band", "version": 1}))], "pc", dm=True, expected=1)
require("ineligible" in bad["error"] and revision(db) == before, "wrong reaction refused before RNG and payment")
first, _ = turn(db, "fear-1", [dict(fear, actor="wt", resistance_reaction=clear)], "pc", dm=True)
require(first["receipt"]["outcomes"][0]["resistance_reaction"]["modifier"] == 3, "Clear Thought +3")
turn(db, "wt-end", [dict(op="end_turn", actor="wt", public=True)], "pc")
dup, _ = turn(db, "fear-2", [dict(fear, actor="wt2", resistance_reaction=clear)], "pc", dm=True, expected=1)
require("reaction spent" in dup["error"], "no duplicate reaction")
results["clear_thought"] = "one charge, one reaction, refused duplicate"

# 6b. QA-P2-01 and QA-P2-02: the independent Phase 2 probe must now show refusals with zero draws and a rejected checkpoint.
probe = subprocess.run([sys.executable, "-B", str(RUNTIME / "review/m8/parallel/independent_probe.py")], cwd=RUNTIME / "tests",
                       env=dict(os.environ, PYTHONPATH=f"{RUNTIME}:{RUNTIME / 'tests'}"), capture_output=True, text=True)
require(probe.returncode == 0, "probe failed: " + probe.stderr[-500:])
found = json.loads(probe.stdout)
for key in ("remote_counterspell", "remote_dispel"):
    require(found[key]["accepted"] is False and found[key]["draws"] == 0 and found[key]["revision_change"] == 0, key + " must refuse")
require(found["remote_dispel"]["effect_removed"] is False, "remote dispel must not remove the effect")
require(found["unpaid_capture"]["checkpoint_rejected"] is True, "unpaid capture must be rejected at the checkpoint")
seal = subprocess.run([sys.executable, "-B", str(RUNTIME / "review/m8/parallel/independent_seal_probe.py")], cwd=RUNTIME / "tests",
                      env=dict(os.environ, PYTHONPATH=f"{RUNTIME / 'review/m8/parallel'}:{RUNTIME}:{RUNTIME / 'tests'}"),
                      capture_output=True, text=True)
require(seal.returncode == 0, "seal probe failed: " + seal.stderr[-500:])
control, remote = json.loads(seal.stdout)
require(control["accepted"] and control["seal_bonus_after"] == 0, "same-place seal dispel must succeed")
require(not remote["accepted"] and remote["draws"] == 0 and remote["mp_spent"] == 0 and remote["revision_change"] == 0
        and remote["seal_bonus_after"] > 0, "remote seal dispel must refuse with nothing spent")
results["qa_p2_seal_probe"] = remote["error"]
results["qa_p2_probe"] = {k: found[k].get("error") or found[k].get("checkpoint_rejected") for k in found}

# 6c. QA-P2-03 to QA-P2-08: the consolidated independent probe, unchanged, must now show each corrected behavior.
phase2 = subprocess.run([sys.executable, "-B", str(RUNTIME / "review/m8/parallel/independent_phase2_completion.py")], cwd=RUNTIME,
                        env=dict(os.environ, PYTHONPATH=f"{RUNTIME / 'review/m8/parallel'}:{RUNTIME}:{RUNTIME / 'tests'}"),
                        capture_output=True, text=True)
require(phase2.returncode == 0, "phase 2 probe failed: " + (phase2.stdout + phase2.stderr)[-800:])
checks = {row["check"]: row["output"] for row in map(json.loads, phase2.stdout.splitlines())}
boundary = checks["timed_boundaries"]
require(all(not b["accepted"] and b["revision_change"] == 0 and not b["transfer_committed"] for b in boundary),
        "QA-P2-03: no batch may commit an action across the decision")
zone = checks["traveling_zone"]
require(not zone["accepted"] and zone["draws"] == 0 and zone["hp_lost"] == 0 and zone["revision_change"] == 0,
        "QA-P2-04: a traveler must not be exposed")
spend = checks["reserved_spend"]
require(not spend["accepted"] and spend["current_personal_mp"] == spend["prior_personal_mp"] and spend["reservation_remains"],
        "QA-P2-05: a voluntary spend must not consume reserved MP")
keeper = checks["keeper"]
require((keeper["base_seconds"], keeper["perk_seconds"], keeper["donor_debit"]) == (60, 40, 1), "QA-P2-06: Keeper rate")
require(checks["projected_capture"]["projected_production_provenance"] == {"mp": 12}, "QA-P2-07: projected dose only")
staged = [k for family in checks["ledger_coverage"].values() for k, v in family.items() if v == "staged"]
require(not staged, "QA-P2-08: installed paths still staged: " + ", ".join(staged))
require(checks["bound_terminal"]["accepted"] is False and checks["cross_mana"]["trusted_restore"], "controls")
results["qa_p2_consolidated"] = {k: (checks[k].get("error") if isinstance(checks[k], dict) else
                                     [b["error"] for b in checks[k]]) for k in ("timed_boundaries", "traveling_zone", "reserved_spend")}

# 6d. QA-P2-09 to QA-P2-11: the final acceptance recheck probe, unchanged, must show each corrected behavior.
final = subprocess.run([sys.executable, "-B", str(RUNTIME / "review/m8/parallel/independent-evidence-final/recheck.py")], cwd=RUNTIME,
                       env=dict(os.environ, PYTHONPATH=f"{RUNTIME / 'review/m8/parallel'}:{RUNTIME}:{RUNTIME / 'tests'}"),
                       capture_output=True, text=True)
require(final.returncode == 0, "final recheck failed: " + (final.stdout + final.stderr)[-800:])
again = {row["check"]: row["output"] for row in map(json.loads, final.stdout.splitlines())}
for name in ("wax_at_arrival", "bound_charge_at_arrival", "ordinary_advance_at_arrival"):
    got = again[name]
    require(got["outcome"]["accepted"] and got["after"].get("place") == "b" and got["restored_presence"].get("place") == "b"
            and not got["active_journey"], "QA-P2-09: " + name + " must keep the arrival through restore")
require(again["bound_charge_at_arrival"]["donor_mp_delta"] == -1, "QA-P2-09: one MP moved")
escape = again["solo_escape"]
require(escape["outcome"]["accepted"] and "pace_divisor" not in escape["after"]["terms"]
        and escape["after"]["elapsed"] == escape["before"]["elapsed"], "QA-P2-10: solo self-escape")
require(all(v["turn_contains_prompt"] and v["cold_look_contains_prompt"] for v in again["decision_prompt"].values()),
        "QA-P2-11: the prompt must reach the turn and a cold look")
results["qa_p2_final"] = {k: ("ok" if not isinstance(v, dict) or v.get("outcome", {}).get("accepted", True) else v)
                          for k, v in again.items()}

# 6e. QA-P2-12 to QA-P2-14: the corrected-4 shared timing probe, unchanged, must show each corrected behavior.
timing = subprocess.run([sys.executable, "-B", str(RUNTIME / "review/m8/parallel/independent-evidence-corrected-4/shared_timing.py")],
                        cwd=RUNTIME, env=dict(os.environ, PYTHONPATH=f"{RUNTIME / 'review/m8/parallel'}:{RUNTIME}:{RUNTIME / 'tests'}"),
                        capture_output=True, text=True)
require(timing.returncode == 0, "shared timing probe failed: " + (timing.stdout + timing.stderr)[-800:])
shared = {row["check"]: row["output"] for row in map(json.loads, timing.stdout.splitlines())}
for name in ("workshop_foreground", "workshop_background", "workshop_permit_expiry"):
    require(shared[name]["worked"] == 30 and not shared[name]["continued"]["accepted"], "QA-P2-12: " + name)
for name in ("study_private_boundary", "study_public_boundary", "research_private_boundary", "research_public_boundary"):
    got = shared[name]
    require(not got["learned"] and got["transaction"]["draws"] == 0
            and (got["research"] or {}).get("next", 0) == 0, "QA-P2-13: " + name + " must defer completion")
for name in ("ritual_private_boundary", "ritual_public_boundary"):
    require(shared[name]["open_ritual"] and shared[name]["effects"] == [], "QA-P2-13: " + name + " must defer payment")
rest = shared["rest_at_endurance_expiry"]
require(rest["reported"] == rest["stored"] and rest["exact_retry"], "QA-P2-14: rest receipt must match the save")
results["qa_p2_beta"] = {"worked_before_closure": shared["workshop_foreground"]["worked"],
                         "private_boundary": shared["study_private_boundary"]["boundary"]["required"],
                         "rest_sp": [rest["reported"], rest["stored"]]}

# 6f. Personal-beta live-play blockers: Codex's personal-beta boundary probe, unchanged, must show each correction.
beta = subprocess.run([sys.executable, "-B", str(RUNTIME / "review/m8/parallel/independent-evidence-personal-beta/beta_boundaries.py")],
                      cwd=RUNTIME, env=dict(os.environ, PYTHONPATH=f"{RUNTIME / 'review/m8/parallel'}:{RUNTIME}:{RUNTIME / 'tests'}"),
                      capture_output=True, text=True)
require(beta.returncode == 0, "personal-beta boundary probe failed: " + (beta.stdout + beta.stderr)[-800:])
gate = {row["check"]: row["output"] for row in map(json.loads, beta.stdout.splitlines())}
fore = gate["portable_foreground_close"]
require(fore["worked"] == 30 and fore["receipt"].get("stop") == "condition" and not fore["next_work"]["accepted"],
        "QA-P2-12: portable foreground work must stop at the closure")
require(gate["portable_background_close"]["worked"] == 30, "QA-P2-12: portable queued work")
for name in ("harvest_private_exact", "harvest_public_exact", "harvest_private_before"):
    got = gate[name]
    require(got["first"]["accepted"] and got["first"]["draws"] == 0 and got["exact_retry"]
            and got["resumed"]["accepted"] and got["resumed"]["draws"] == 1 and got["final_attempts"] == 1
            and got["final_clock"] == 1800, "QA-P2-15: " + name + " must commit, settle and roll once")
require(gate["harvest_private_after"]["first"]["draws"] == 1, "QA-P2-15: uninterrupted harvest")
for name in ("battle_private", "battle_public"):
    got = gate[name]
    require(got["restored_battle"] == {"boundary_pending": 1, "remaining": 4, "round": 1, "turn": 1}
            and got["next"]["required"] == "finish_round" and not got["pc_move"]["accepted"],
            "BB-03: " + name + " must hold the interrupted round")
results["qa_p2_live"] = {"portable_worked": fore["worked"],
                         "harvest_exact_clock": gate["harvest_private_exact"]["clock"],
                         "battle_private_round": gate["battle_private"]["restored_battle"]}

# 6g. AW-01: Codex's authored-world probe. Run unchanged, it must stop only because the authored Dwarf origin is
# now launch-ready (it asserted the defect). A copy changing only that expectation (Human refused, Dwarf and the
# legacy control ready) must then complete the whole staging and opening path.
world_probe = RUNTIME / "review/m8/parallel/independent-evidence-authored-world/authored_world_probe.py"
world_env = dict(os.environ, PYTHONPATH=f"{RUNTIME / 'review/m8/parallel'}:{RUNTIME / 'review/m8/parallel/independent-evidence-personal-beta'}:{RUNTIME}:{RUNTIME / 'tests'}")
as_published = subprocess.run([sys.executable, "-B", str(world_probe)], cwd=RUNTIME, env=world_env, capture_output=True, text=True)
require(as_published.returncode != 0 and "AssertionError: ('world-ready', '{\"campaign_active\":false,\"edition\":1,\"ready\":true}" in as_published.stderr
        and as_published.stdout == "", "AW-01: the published probe must stop only at the now-ready authored origin")
text = world_probe.read_text()
expectation = 'success=row["id"] == "test.control-origin")'
require(text.count(expectation) == 1 and text.count("parents[4]") == 1, "AW-01: unexpected probe text")
adapted = tmp / "authored_world_probe_aw01.py"
adapted.write_text(text.replace(expectation, 'success=row["id"] != "test.human-origin")')
                   .replace("Path(__file__).resolve().parents[4]", repr(str(RUNTIME)).join(("Path(", ")"))))
world = subprocess.run([sys.executable, "-B", str(adapted)], cwd=RUNTIME, env=world_env, capture_output=True, text=True)
require(world.returncode == 0, "AW-01 adapted world probe failed: " + (world.stdout + world.stderr)[-800:])
rows = [json.loads(line) for line in world.stdout.splitlines()]
ready_rows = [r["readiness"] for r in rows if "readiness" in r]
require(len(ready_rows) == 2 and all(r["test.dwarf-origin"]["ready"] and r["test.control-origin"]["ready"]
        and "not yet executable" in r["test.human-origin"]["error"] for r in ready_rows),
        "AW-01: staging and synthetic readiness must accept Dwarf and the control and refuse Human")
path = next(r for r in rows if "played_ancestry" in r)
require(path["played_ancestry"] == "ancestry.dwarf" and path["unavailable_ancestry_refused"] == "ancestry.human"
        and path["quest"] == "resolved", "AW-01: authored opening path")
results["aw_01"] = {"readiness": ready_rows[0], "opening_path": {k: path[k] for k in ("played_ancestry", "quest", "production")}}

# 7. Scripted-face combined scenarios (exact dice) from the bundled test modules, on the bundled runtime.
env = dict(os.environ, PYTHONPATH=f"{RUNTIME}:{RUNTIME / 'tests'}")
done = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_integration", "test_m8_round2_b", "test_stream_a_interfaces",
                       "test_qa_p2_consolidated", "test_qa_p2_final",
                       "test_qa_p2_beta", "test_qa_p2_live", "test_aw01_readiness"],
                      cwd=RUNTIME / "tests", env=env, capture_output=True, text=True)
tail = (done.stderr or done.stdout).strip().splitlines()
require(done.returncode == 0, "scripted scenarios failed: " + "\n".join(tail[-15:]))
results["scripted_scenarios"] = tail[-3:]
results["python"] = sys.version.split()[0]
(ROOT / "VERIFIED.json").write_text(json.dumps(results, indent=1, sort_keys=True) + "\n")
print(json.dumps(results, indent=1, sort_keys=True))
