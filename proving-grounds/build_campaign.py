"""Build the disposable Proving Grounds campaign from pack/*.json.

Uses only existing engine entry points (author_import, transact, portable.export).
Runs in the engine's synthetic mode, so no production activation path is touched.

    python3 proving-grounds/build_campaign.py OUT_DIR
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from engine import author, equipment, kernel, portable, spells  # noqa: E402

PACK = HERE / "pack"
VERSION = "PG-0.1"
MECH_TEXT = "Proving Grounds seed"


def ref(ident, version=1):
    return {"id": ident, "version": version}


def mech():
    return {"requirements": [], "costs": [], "effects": [], "conditions": [], "activation": MECH_TEXT,
            "duration": MECH_TEXT, "scaling": MECH_TEXT, "rounding": MECH_TEXT, "stacking": MECH_TEXT, "test_cases": []}


def record(ident, kind, name, data, tags=("proving-grounds",), deps=()):
    return {"id": ident, "version": 1, "kind": kind, "name": name, "tags": list(tags),
            "dependencies": list(deps), "data": data}


def load_pack():
    world = json.loads((PACK / "world.json").read_text())
    cast = json.loads((PACK / "cast.json").read_text())
    raw = (PACK / "world.json").read_bytes() + (PACK / "cast.json").read_bytes()
    return world, cast, hashlib.sha256(raw).hexdigest()


def gear_ids(cast):
    ids = set()
    for group in ("npcs", "foes"):
        for entry in cast[group]:
            ids |= {g["entry"] for g in entry["sheet"]["gear"]}
    ids |= {g["entry"] for g in cast["pc"]["sheet"]["gear"]}
    return ids


def content_records(world, cast):
    out = []
    cal = world["calendar"]
    out.append(record(cal["id"], "calendar", cal["name"], {"origin": cal["origin"], "day_seconds": 86400, "months": cal["months"]}))
    w = world["world"]
    out.append(record(w["id"], "world", w["name"], {"calendar": ref(cal["id"]), "regions": [], "history": w["history"],
                                                     "cultures": w["cultures"], "editorial_stage": w["editorial_stage"]}))
    for p in world["places"]:
        out.append(record(p["id"], "place", p["name"], {"x_km": p["x_km"], "y_km": p["y_km"], "terrain": p["terrain"],
                                                         "public_description": p["public"]}))
    for r in world["routes"]:
        out.append(record(r["id"], "route", r["id"], {"endpoints": [ref(r["a"]), ref(r["b"])], "distance_m": r["distance_m"],
                                                       "terrain": r["terrain"], "modes": r["modes"]}))
    for a in cast["ancestries"]:
        out.append(record(a["id"], "ancestry", a["name"], {**mech(), "traits": a["traits"], "limits": a["limits"]}))
    for p in cast["perks"]:
        out.append(record(p["id"], "perk", p["name"], {**mech(), "tree": p["tree"], "natural_minima": p["natural_minima"],
                                                        "prerequisites": [], "point_cost": p["point_cost"], "trigger": p["trigger"],
                                                        "bonuses": p["bonuses"]}))
    for s in cast["test_spells"]:
        gate = (-3, -1, 1, 3, 5, 7)[s["tier"]]
        out.append(record(s["id"], "spell", s["name"], {
            **mech(), "currents": s["currents"], "tier": s["tier"], "int_gate": gate, "mp": s["mp"], "target": "One creature",
            "range": str(s["program"]["range_m"]), "area": "One creature", "potency": "Fixed", "casting_time": "1 action",
            "manifestation": "Shimmer", "concentration": True, "learning": "1", "refined": "none", "mastered": "none",
            "defense": "automatic", "limits": s["note"], "program": s["program"]}, tags=("proving-grounds", "synthetic-test-fixture")))
    for n in cast["npcs"]:
        out.append(record(n["id"], "npc", n["name"], {"voice": n["voice"], "motives": n["motives"], "boundaries": n["boundaries"],
                                                       "home": ref(n["home"])}))
    for f in cast["foes"]:
        out.append(record(f["id"], "creature", f["name"], {**mech(), "attributes": {k: v for k, v in f["sheet"]["stats"].items()},
                                                            "attacks": f["attacks"], "resistances": f["resistances"],
                                                            "habitat": f["habitat"], "conduct": f["conduct"]}))
    for f in world["factions"]:
        out.append(record(f["id"], "faction", f["name"], {"objectives": f["objectives"], "seat": ref(f["seat"]),
                                                           "members": [ref(m) for m in f["members"]]}))
    for q in world["narratives"]:
        out.append(record(q["id"], "quest", q["name"], {k: q[k] for k in ("truth", "motives", "clues", "alternatives",
                                                                           "developments", "consequences", "reviews")} | {"tier": q["tier"]}))
    return out


def origin_record(cast):
    spell_ids = set()
    for entry in cast["npcs"] + [cast["pc"]]:
        spell_ids |= set(entry["sheet"]["spells"])
    place_ids = {n["home"] for n in cast["npcs"]} | {cast["pc"]["start_place"]} | {f["home"] for f in cast["foes"]}
    return record("pg.origin.reach", "origin", "Marrow Reach origin", {
        "spells": [ref(s) for s in sorted(spell_ids)], "innate_minors": [], "gear": [ref(g) for g in sorted(gear_ids(cast))],
        "places": [ref(p) for p in sorted(place_ids)], "ancestries": [ref(a["id"]) for a in cast["ancestries"]]})


def draft_for(entry, ancestry, place, relationships):
    profile_keys = ("name", "age", "gender", "appearance", "culture", "upbringing", "status", "background", "education",
                    "occupation", "history", "ambitions", "circumstances")
    given = dict(entry.get("profile", {}))
    given.setdefault("name", entry["name"] if "name" in entry else given.get("name", "Unspecified"))
    profile = {k: given.get(k, "Unspecified") for k in profile_keys}
    s = entry["sheet"]
    return {"profile": profile, "ancestry": ref(ancestry), "origin": ref("pg.origin.reach"), "place": ref(place),
            "relationships": relationships, "level": s["level"], "stats": s["stats"], "aptitude": s["aptitude"],
            "affinities": s["affinities"], "skill_ranks": s["skill_ranks"],
            "spells": [ref(x) for x in s["spells"]], "perks": [ref(x) for x in s.get("perks", [])],
            "gear": [{"entry": ref(g["entry"]), "count": g["count"]} for g in s["gear"]]}


def actor_drafts(cast):
    drafts = {}
    pc = cast["pc"]
    drafts[pc["id"]] = draft_for(pc, "pg.ancestry.reachborn", pc["start_place"],
                                 [{"npc": ref(r["npc"]), "connection": r["connection"]} for r in pc["relationships"]])
    for n in cast["npcs"]:
        drafts[n["id"]] = draft_for(n, "pg.ancestry.reachborn", n["home"], [])
    for f in cast["foes"]:
        drafts[f["id"]] = draft_for(f, f["ancestry"], f["home"], [])
    return drafts


def equip_actions(db, cast):
    """Pre-equip weapons, shields and body armor so combat needs no setup calls."""
    actions = []
    entries = cast["npcs"] + cast["foes"] + [cast["pc"]]
    for entry in entries:
        for line in entry["sheet"]["gear"]:
            record_ = kernel.lookup(db, line["entry"], 1)
            kind = record_["kind"]
            if kind == "weapon":
                hands = record_["data"].get("profile", {}).get("hands", 1)
                where = "both" if hands == 2 else "right"
            elif kind == "shield":
                where = "left"
            elif kind == "armor":
                where = "torso"
            else:
                continue
            actions.append({"op": "move_item", "actor": entry["id"], "lot": line["entry"], "count": 1, "location": where, "public": False})
    return actions


def txn(db, ident, actions):
    rev = kernel.state(db)["revision"]
    return kernel.transact(db, {"id": ident, "expected_revision": rev, "actions": actions})


def build(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    state_path = out / "build.sqlite"
    if state_path.exists():
        raise SystemExit(f"{state_path} exists; build into an empty directory")
    world, cast, pack_hash = load_pack()
    kernel.init(state_path, synthetic=True)
    db = kernel.connect(state_path)
    try:
        spells.import_dm(db, ROOT / "dm/Caldris-v0.2.zip")
        equipment.import_equipment(db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        author.author_import(db, content_records(world, cast) + [origin_record(cast)])
        drafts = actor_drafts(cast)
        txn(db, "pg-build-drafts", [{"op": "edit_draft", "actor": k, "changes": v} for k, v in drafts.items()])
        draft_rev = kernel.state(db)["revision"]
        txn(db, "pg-build-confirm", [{"op": "confirm_draft", "actor": k, "draft_revision": draft_rev, "confirm": True} for k in drafts])
        txn(db, "pg-build-equip", equip_actions(db, cast))
        # World state: scene, observations, scheduled events and build marker, in one batch.
        start = cast["pc"]["start_place"]
        actions = [{"op": "enter", "place": start}]
        for o in world["observations"]:
            actions.append({"op": "observe", "id": o["id"], "scope": o["scope"], "body": o["body"], "source": o["source"],
                            "certainty": o["certainty"], "public": o["public"]})
        for e in world["events"]:
            actions.append({"op": "schedule", "id": e["id"], "due": e["at_hours"] * 3600, "notice": e["notice"],
                            "decision": e["decision"], "public": e["public"]})
        actions.append({"op": "observe", "id": "pg.meta.build", "scope": "pg.meta", "public": False, "certainty": "firsthand",
                        "source": "builder", "body": f"Proving Grounds {VERSION}; pack sha256 {pack_hash[:16]}; engine {portable.BUILD}"})
        txn(db, "pg-build-world", actions)
        receipt = portable.export(db, out / f"ProvingGrounds-{VERSION}-start.zip")
    finally:
        db.close()
    state_path.unlink()
    return receipt


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(json.dumps(build(sys.argv[1]), indent=2))
