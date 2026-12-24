"""M8 readiness ledger: one machine-readable row per authored or derived catalogue record.

Usage: python -B review/m8/ledger.py OUT_DIR   (writes ledger.json and summary.json)

Status vocabulary (no generic success labels):
  staged   source-validated and imported; no executable mapping yet
  mapped   an executable mapping exists but no entry-specific test names it
  tested   mapped and named by an entry-specific test; awaiting independent review
  ready    tested and covered by a prior independent review (the eight M3-reviewed programs)
  blocked  a precise blocker or ruling ID prevents mapping
  partial  executable in part; the pending facets are named (perks, ancestries)
  locked   executable, but a prerequisite is not yet purchasable (perks)
Partial coverage is explicit: a tested entry can still list blocked facets.

M8.1 additions (consolidation 2026-12-20), so source-authored, executable, acquisition and evidence are not conflated:
  executable    a native program consumes the pinned row (false for staged rows)
  acquisition   how a player obtains it natively: "creator", "purchase", "none" (staged or synthetic-only), ...
  evidence      "native" or "synthetic prebound" (bound effects run only on fixture gear until a technique is enabled)
Ancestries: selectable packages whose resistance scopes run only in a DM-adjudicated resistance check are partial,
pending A-OPPOSITION (engine-generated opposition such as maneuvers, sleep magic or illness does not consult them).
"""
import ast
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import ancestry, bindings, catalogue_map, characters, creatures, kernel, portable, professions  # noqa: E402
from decimal import Decimal  # noqa: E402
from engine.catalogue_pins import REVIEWED  # noqa: E402

CHECKPOINT = ROOT / "checkpoint/Caldris-6.0-master-M7.2-staging.zip"
CHECKPOINT_SHA = "bcbf31f5dd083c1a869d9b29cc370b8f0412d998fe856646c4461443e2b78e45"
SOURCES = {
    "spell": "dm/Caldris-v0.2.zip",
    "perk": "review/Caldris-Perks-v0.1.zip",
    "equipment-materials": "review/Caldris-Equipment-Materials-v0.1.zip",
    "enchantment": "review/Caldris-Enchantments-v0.1.zip",
    "final-additions": "review/Caldris-Final-Catalogue-Additions-v0.1.zip",
}
GEAR = {"weapon", "armor", "shield", "focus", "equipment", "material"}


def family(kind, ident):
    if kind == "recipe":
        prefix = ident.split(".")[0]
        return {"recipe": ("recipe", "authored", "final-additions"),
                "binding": ("binding-technique", "derived", "enchantment"),
                "alchemy": ("alchemical-formula", "derived", "final-additions")}[prefix]
    if kind in GEAR:
        return ("equipment-materials", "authored", "equipment-materials")
    if kind in ("consumable", "creature", "ancestry"):
        return (kind, "authored", "final-additions")
    return (kind, "authored", {"spell": "spell", "perk": "perk", "enchantment": "enchantment"}[kind])


def spell_group(a):
    """Deterministic triage of an unmapped spell into an M8B work group. Triage, not a blocker."""
    target, res = a["target"].lower(), a["resolution"]
    if a["tier"] == 0:
        return "S-MINOR"
    if res == "opposed_magic":
        return "S-ANTIMAGIC"
    if any(w in target for w in ("radius", "point", "line", "area", "cone", "up to two")):
        return "S-AREA"
    if res in ("hostile", "hostile_area", "illusion"):
        return "S-CONDITION" if res != "illusion" else "S-ILLUSION"
    if "ritual" in a["casting_time"]:
        return "S-RITUAL"
    if res == "spell_attack_physical":
        return "S1-RIDER"
    if any(w in target for w in ("object", "container", "item", "text", "doorway", "site", "anchor", "fire", "plane")):
        return "S-NONLIVING"
    return "S-PERSIST" if a["duration"] not in ("instantaneous", "instant") else "S-UTILITY"


def dispatch_consumable(ident):
    """QA-P2-08: consumables a native path executes without a CONSUMABLE_PROGRAMS entry, with that path's
    restrictions. The tables are the engine's own dispatch tables, so the ledger cannot drift from them."""
    if ident in catalogue_map.AREA_DOSES:
        return "B1.area-dose", {"use": "thrown area exposure; DM adjudication required (use_item area)"}
    if catalogue_map.CAPTURE_FORMULAS.get(ident.replace("consumable.", "alchemy.", 1)) and characters.CAPTURE_ESCROW_V1:
        return "P2.captured-dose", {"use": "self only; the lot must carry a paid capture record (checkpoint audit)"}
    if ident == professions.ENDURANCE_KEY:
        return "B5.endurance", {"use": "self only; temporary VIT with expiry and clamp (ENDURANCE_EXPIRY_V1)"}
    if ident == "consumable.repair_resin":
        return "P1.repair-catalyst", {"use": "consumed by a repair project (start_project resin), not by use_item"}
    return None


EQUIPMENT_PREFIXES = {"weapon", "armor", "shield", "focus", "item", "material"}


def tests_naming(ids):
    """Map entry IDs to the test functions whose source mentions them literally."""
    found = {i: [] for i in ids}
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        tree = ast.parse(path.read_text())
        for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
            for fn in [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]:
                text = ast.get_source_segment(path.read_text(), fn)
                for i in ids:
                    if f'"{i}"' in text or f"'{i}'" in text:
                        found[i].append(f"{path.name}::{cls.name}.{fn.name}")
    return found


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    sources = {k: dict(path=v, sha256=hashlib.sha256((ROOT / v).read_bytes()).hexdigest(),
                       bytes=(ROOT / v).stat().st_size) for k, v in SOURCES.items()}
    with tempfile.TemporaryDirectory() as tmp:
        restored = portable.verified_restore(CHECKPOINT, Path(tmp) / "s", CHECKPOINT_SHA)
        db = sqlite3.connect(Path(tmp) / "s/state.sqlite")
        rows = db.execute("SELECT id,version,kind,body FROM content ORDER BY kind,id,version").fetchall()
        heads = dict(db.execute("SELECT id,version FROM head").fetchall())
        db.close()
    spell_ids = [r[0] for r in rows if r[2] == "spell"]
    bodies = {(r[0], r[1]): json.loads(r[3]) for r in rows}
    tests = tests_naming(set(spell_ids) | {r[0] for r in rows if r[2] in ("recipe", "consumable") or r[0].split(".")[0] in EQUIPMENT_PREFIXES or r[2] in ("creature", "perk", "ancestry", "enchantment")})
    ledger = []
    def made_by(ident):
        """Acquisition, kept apart from implementation: the executable formulas that produce this consumable."""
        makers = sorted(r[0] for r in rows if r[2] == "recipe" and (r[0] in catalogue_map.ALCHEMY or (
            r[0] in catalogue_map.CAPTURE_FORMULAS and characters.CAPTURE_ESCROW_V1))
            and bodies[(r[0], r[1])]["data"].get("formula_source", {}).get("id") == ident)
        return "manufacture (" + ", ".join(makers) + ")" if makers else "none"
    for ident, version, kind, body in rows:
        doc = json.loads(body)
        fam, origin, src = family(kind, ident)
        entry = dict(family=fam, origin=origin, kind=kind, id=ident, version=version, head=heads[ident] == version,
                     source=sources[src]["path"], source_sha256=sources[src]["sha256"],
                     row_sha256=hashlib.sha256(kernel.encode(doc).encode()).hexdigest(),
                     dependencies=[f"{d['id']}@{d['version']}" for d in doc.get("dependencies", [])])
        if kind == "spell":
            a = doc["data"]["authored"]
            entry.update(authored_sha256=catalogue_map.row_digest(a), tier=a["tier"], currents=a["currents"])
            m = catalogue_map.SPELLS.get(ident)
            if ident in REVIEWED:
                entry.update(status="ready", mapping="content program (M3 review)", family_handler="M3.living-target",
                             rules=["VII.3", "VII.5", "D01", "D08"], tests=tests[ident] or ["test_m3.py::M3.test_all_reviewed_authored_programs_at_each_mastery_stage"],
                             # M8.3: a strike on a feature with authored HP is executable (strike_feature); ordinary
                             # objects without authored durability and material consequences stay on R-M8-03.
                             **({"covers": "M8.3: strikes on a feature with authored HP (strike_feature)"} if "object" in a["target"] else {}),
                             blocked={"objects without authored durability, and material consequences": "R-M8-03"} if "object" in a["target"] else {})
            elif m:
                entry.update(status="tested" if tests[ident] else "mapped", mapping=f"catalogue_map v{catalogue_map.MAP_VERSION}",
                             family_handler=m["family"], rules=list(m["rules"]), covers=m["covers"],
                             blocked=m["blocked"], tests=tests[ident])
            else:
                entry.update(status="staged", work_group=spell_group(a), tests=[])
        elif kind == "recipe" and (ident in catalogue_map.CRAFT or ident in catalogue_map.ALCHEMY
                                   or (ident in catalogue_map.CAPTURE_FORMULAS and characters.CAPTURE_ESCROW_V1)):
            # Credited only if the pin matches this exact catalogue row: production_plan refuses any other revision.
            source = doc["data"].get("formula_source")
            formula = bodies[(source["id"], source["version"])]["data"] if source else None
            plan = catalogue_map.production_plan(dict(id=ident, version=version), doc["data"], formula)
            entry.update(status="tested" if tests[ident] else "mapped", mapping=f"catalogue_map v{catalogue_map.MAP_VERSION}",
                         family_handler="P2.alchemy" if source else "P1.manufacture", plan=plan, tests=tests[ident],
                         blocked={}, restrictions={"station": "a workshop the DM introduces and permits (introduce_facility, "
                                                   "grant_facility); every type is exercised in test_m8_workshops.py"})
        elif fam == "equipment-materials" and origin == "authored":
            covers, blocked = catalogue_map.equipment_facets(kind, doc["data"])
            entry.update(status="tested" if tests[ident] else "mapped", mapping=f"catalogue_map v{catalogue_map.MAP_VERSION}",
                         family_handler="E1." + kind, covers=covers, blocked=blocked, tests=tests[ident])
        elif kind == "consumable" and ident in catalogue_map.CONSUMABLE_PROGRAMS:
            prog = catalogue_map.consumable_program(dict(id=ident, version=version), doc["data"])
            entry.update(status="tested" if tests[ident] else "mapped", mapping=f"catalogue_map v{catalogue_map.MAP_VERSION}",
                         family_handler="P4.scene" if "scene" in prog else "P3.restore" if "use" in prog else "P3.effect", tests=tests[ident],
                         executable=True, acquisition=made_by(ident),
                         blocked={**prog["blocked"], "administer to another creature": "P3-OTHER"})
        elif kind == "consumable" and dispatch_consumable(ident):
            handler, restrictions = dispatch_consumable(ident)
            entry.update(status="tested" if tests[ident] else "mapped", mapping=f"catalogue_map v{catalogue_map.MAP_VERSION}",
                         family_handler=handler, executable=True, acquisition=made_by(ident), restrictions=restrictions,
                         tests=tests[ident], blocked={} if handler in ("B1.area-dose", "P1.repair-catalyst")
                         else {"administer to another creature": "P3-OTHER"})
        elif kind == "creature" and ident.removeprefix("creature.") in creatures.PROGRAMS:
            # C1: the pinned row's numbers and natural attack execute; every unmapped prose ability stays blocked.
            # A reviewed amendment (A1, A3, A5) is the row every new spawn uses, so the ledger reports that revision.
            raw, revision = doc["data"]["m6_source"], version
            if version == 1 and ident in creatures.AMENDMENTS:
                raw, revision = creatures.amended_row(raw, ident), 2
            prog = creatures.program(dict(id=ident, version=revision), json.loads(raw, parse_float=Decimal))
            entry.update(status="tested" if tests[ident] else "mapped", mapping="creatures C1-C3, S4", executed_revision=revision, family_handler="C1.sheet" + ("+C2.ability" if prog["abilities"] else "") + ("+C3.rider" if prog["rider"] else ""),
                         covers=["attributes", "skill ranks", "resources", "defenses", "natural DR", "movement", "life",
                                 "typed traits", "reward ceiling", "harvest ceiling"]
                         + (["natural attack"] if prog["attack"]["resolution"] == "physical_attack" else [])
                         + [f"ability:{name}" for name in sorted(prog["abilities"])]
                         + [f"mode:{m}" for m in prog["modes"]] + (["rider:" + "+".join(sorted(set(prog["rider"]) - {"resist"}))] if prog["rider"] else [])
                         + [x for x in ("charge", "pack", "sense", "passage", "exposed_dr") if prog[x]],
                         adjudicated=prog["facts"], blocked=prog["blocked"], tests=tests[ident])
        elif kind == "perk" and ident in catalogue_map.PERKS:
            # M8C: credited only as a whole. A perk with any pending or blocked facet is not purchasable.
            prog = catalogue_map.perk_program(dict(id=ident, version=version), doc["data"])
            state = catalogue_map.perk_status(prog)
            def reachable(key, seen=()):   # Stream A: transitive; a complete perk behind a locked one is locked
                data = bodies[(key, 1)]["data"]
                return key not in seen and catalogue_map.perk_acquirable(key, catalogue_map.PERKS[key]) and \
                    all(reachable(d["id"], seen + (key,)) for d in data["prerequisites"])
            unreachable = [f"{d['id']}@{d['version']}" for d in doc["data"]["prerequisites"] if not reachable(d["id"])]
            if state == "complete" and unreachable:
                state = "locked"   # executable, but a prerequisite is not purchasable yet
            entry.update(status=("tested" if tests[ident] else "mapped") if state == "complete" else state,
                         mapping=f"catalogue_map v{catalogue_map.MAP_VERSION} perks M8C-1", family_handler="M8C.perk",
                         covers=[f"maxima:{k}" for k in sorted(prog["maxima"])] + [f"check:{k}" for k in sorted(prog["checks"])] + [f"effect:{k}" for k in sorted(prog["effects"])],
                         pending=prog["pending"], blocked=prog["blocked"], tests=tests[ident],
                         **({"locked_by": unreachable} if unreachable else {}))
        elif kind == "ancestry" and ident in ancestry.PINS and version == 1 \
                and hashlib.sha256(doc["data"]["m6_source"].encode()).hexdigest() == ancestry.PINS[ident]:
            # M8C: whole packages only. Selectable iff no authored trait is blocked. Resistance scopes run in the DM's
            # resistance check (and Grounded stance in a shove): no engine event yet generates the other causes.
            checks = ancestry.CHECKS.get(ident, ())
            pending = {}
            blocked = {t: "A-TRAIT" for t in ancestry.blockers(ident)}
            state = "blocked" if blocked else "partial" if pending else ("tested" if tests[ident] else "mapped")
            entry.update(status=state, mapping="engine/ancestry.py (M8.1)", family_handler="M8C.ancestry",
                         executable=not blocked, acquisition="creator" if not blocked else "none", evidence="native",
                         covers=(["R-M8-11 selection"] if ident == ancestry.MIXED else [])
                         + [f"check:{c.purpose}" for c in checks]
                         + [f"bonus:{k}" for k in ancestry.BONUSES.get(ident, {})]
                         + [f"trait:{t}" for t in ancestry.BLOCKED.get(ident, {}) if t not in blocked],
                         pending=pending, blocked=blocked, tests=tests[ident])
        elif kind == "enchantment" and (ident in bindings.CATALOGUE_BINDINGS or ident in bindings.REACTION_CANDIDATES) \
                and bindings.catalogue_effect(dict(id=ident, version=version), doc["data"]) is not None:
            # M8D: the pinned effect executes on a bound item. Integration: only Keen Edge has a technique, and only at
            # the approved synthetic bench on a dagger; every other binding stays prebound fixture gear.
            mapped = bindings.CATALOGUE_BINDINGS.get(ident) or bindings.REACTION_CANDIDATES[ident]
            keen = ident == "enchant.keen_edge"
            entry.update(status="tested" if tests[ident] else "mapped",
                         mapping="engine/bindings.py " + ("CATALOGUE_BINDINGS" if ident in bindings.CATALOGUE_BINDINGS
                                                          else "REACTION_CANDIDATES (ITEM_REACTION_V2)"),
                         family_handler="M8D.binding." + mapped[1]["group"],
                         executable=True, acquisition="synthetic fixed facility" if keen else "none",
                         evidence="synthetic facility" if keen else "synthetic prebound",
                         blocked={} if keen else {"acquisition (binding technique)": "B-ACQUIRE"},
                         **({"pending": {"production pairing (only the synthetic bench and dagger are reviewed)": "B-ACQUIRE"}}
                            if keen else {}), tests=tests[ident])
        elif kind == "recipe" and ident == "binding.keen_edge":
            # Integration: the one approved pairing (learned technique, exact bill, authorized synthetic bench, dagger).
            entry.update(status="partial", mapping="engine/bindings.py technique_plan", family_handler="B12.facility",
                         executable=True, acquisition="synthetic fixed facility", evidence="synthetic facility",
                         pending={"production pairing (only the synthetic bench and dagger are reviewed)": "B-ACQUIRE"},
                         tests=tests[ident])
        else:
            entry.update(status="staged", work_group=f"{fam}: family triage pending", tests=[])
            if kind == "enchantment" and ident == "enchant.thermal_shunt":
                # M81-ITEM-CONSUMERS: the call site exposes damage kinds, not a stable per-event component key.
                entry.update(pending={"stable incoming fire-component identity (no ruling yet)": "E-COMPONENT-KEY"})
            if fam in ("enchantment", "binding-technique", "ancestry"):
                entry.update(executable=False, acquisition="none")
        ledger.append(entry)
    authored = [e for e in ledger if e["origin"] == "authored"]
    summary = dict(
        checkpoint=dict(file=CHECKPOINT.name, sha256=restored["sha256"], runtime=restored["runtime"]),
        # The summary is committed in the commit it describes, so HEAD here is that commit's parent. The evidence pin
        # is the commit that contains this file; the digests below identify the inputs that produced it.
        parent_commit=subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        evidence="the commit that contains this summary",
        inputs={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted([*(ROOT / "engine").glob("*.py"), *(ROOT / "tests").glob("test_*.py")])},
        map_version=catalogue_map.MAP_VERSION, sources=sources,
        records=len(ledger), identities=len({(e["id"]) for e in ledger}),
        authored_records=len(authored), authored_identities=len({e["id"] for e in authored}),
        derived_records=len(ledger) - len(authored),
        by_family={f: dict(Counter(e["status"] for e in ledger if e["family"] == f))
                   for f in sorted({e["family"] for e in ledger})},
        spell_work_groups=dict(Counter(e.get("work_group") for e in ledger if e["kind"] == "spell" and e["status"] == "staged")),
        blocked_facets=dict(Counter(v for e in ledger for v in e.get("blocked", {}).values())),
        pending_facets=dict(Counter(v for e in ledger for v in e.get("pending", {}).values())),
        acquisition={f: dict(Counter(e.get("acquisition", "unrecorded") for e in ledger if e["family"] == f))
                     for f in ("ancestry", "enchantment", "binding-technique")},
        evidence_kinds={f: dict(Counter(e.get("evidence", "none") for e in ledger if e["family"] == f))
                  for f in ("ancestry", "enchantment")})
    (out / "ledger.json").write_text(json.dumps(ledger, indent=1) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    return summary


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1]), indent=1))
