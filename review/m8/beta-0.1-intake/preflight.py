"""Check a complete native world handoff against a disposable copy of inactive staging."""
import argparse
from collections import Counter
from contextlib import closing
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from caldris import unique_keys
from engine import ancestry, kernel, portable, scope, world
from engine.resolution import fields, integer, label, require


def read_json(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_keys)


def ref(value):
    fields(value, ("id", "version"))
    return label(value["id"]), integer(value["version"], 1)


def inventory(db, edition, launch, plan, ledger):
    """Classify declared progression requirements and validate the opening path's native links."""
    fields(plan, ("origin", "start", "opening_quest", "opening_ending", "legs", "requirements"))
    for key in ("legs", "requirements"):
        require(isinstance(plan[key], list), f"{key} must be an array")
    records = world.records(edition)
    pinned = {(item["id"], item["version"]): item for item in scope.sources(db, edition["revision"])}
    origin = ref(plan["origin"])
    require(origin in {ref(item) for item in launch["origins"]}, "opening origin is absent from launch")
    start = ref(plan["start"])
    require(start in {ref(item) for item in pinned[origin]["data"]["places"]}, "start does not belong to the origin")

    def authored(key, kind):
        require(key in records and records[key][0] == kind, f"expected authored {kind}")
        return records[key][1]

    place = authored(start[0], "place")
    require(place["version"] == start[1], "opening place revision mismatch")
    for leg in plan["legs"]:
        fields(leg, ("route", "to", "mode"))
        route_ref, destination = ref(leg["route"]), ref(leg["to"])
        route = authored(route_ref[0], "route")
        require(route["version"] == route_ref[1], "route revision mismatch")
        require(authored(destination[0], "place")["version"] == destination[1], "destination revision mismatch")
        require((place["id"], route_ref[0], destination[0]) in tuple(world.edges(route)), "route is disconnected or reversed")
        require(leg["mode"] in route["modes"], "unsupported travel mode on opening route")
        place = authored(destination[0], "place")

    opening = authored(label(plan["opening_quest"]), "quest")
    require(plan["opening_ending"] in {item["id"] for item in opening["endings"]}, "unknown opening quest ending")
    prerequisite_edges = set()
    pending = [opening["id"]]
    visited = set()
    while pending:
        key = pending.pop()
        if key in visited:
            continue
        visited.add(key)
        for dep in authored(key, "quest")["dependencies"]:
            prerequisite_edges.add((key, dep["quest"], dep["ending"]))
            pending.append(dep["quest"])

    results = []
    for req in plan["requirements"]:
        fields(req, ("entry", "quest", "facet", "acquisition"))
        key = ref(req["entry"])
        authored(label(req["quest"]), "quest")
        label(req["facet"])
        label(req["acquisition"])
        native = ledger.get(key)
        if key not in pinned:
            disposition = "missing_edition_pin"
        elif native is None:
            disposition = "needs_runtime_review"
        elif native.get("executable") is False or native["status"] in {"staged", "blocked", "pending", "locked"}:
            disposition = "unavailable"
        elif native.get("blocked") or native["status"] in {"partial", "mapped"}:
            disposition = "needs_facet_review"
        else:
            disposition = "listed_usable"
        results.append(dict(quest=req["quest"], entry=req["entry"], disposition=disposition,
                            ledger_status=native["status"] if native else None))
    for entry in launch["origins"]:
        row = pinned[ref(entry)]
        if not any(ref(item)[0] == ancestry.MIXED for item in row["data"]["ancestries"]):
            continue
        # Readiness considers the live catalogue. Confirm the edition itself pins at least one feasible pair.
        present = []
        for key in ancestry.HERITAGES:
            candidate = ancestry.ref(key)
            if ref(candidate) not in pinned:
                continue
            try:
                ancestry.source(db, candidate)
            except ValueError:
                continue
            present.append(key)
        if len(present) < 2 or all(ancestry.blockers(key) for key in present):
            results.append(dict(entry=ancestry.ref(ancestry.MIXED), disposition="needs_edition_heritage_review",
                                ledger_status=None))
    return results, sorted(prerequisite_edges)


def verify(base, source, origins, plan, ledger):
    require(isinstance(source, dict), "expected a world edition or import envelope")
    if "pack" in source:
        fields(source, ("pack",), ("catalogue", "expected"))
        envelope = source
    else:
        envelope = dict(pack=source)
    pack = envelope["pack"]
    counts = world.validate(pack)["counts"]
    require(pack["stage"] == "reviewed" and pack["synthetic"] is False, "expected a reviewed staging edition")
    with TemporaryDirectory(prefix="caldris-intake-") as folder:
        path = Path(folder) / "preview.sqlite"
        kernel.init(path)
        with closing(kernel.connect(path)) as clone, closing(
            # SQLite backup gives the copy a consistent snapshot even when a WAL is present.
            sqlite3.connect(base.resolve().as_uri() + "?mode=ro", uri=True)
        ) as original:
            original.backup(clone)
            require(kernel.state(clone)["mode"] == "staging", "expected an inactive staging database")
            world.install(clone, **envelope)
            revision = pack["revision"]
            manifest = scope.manifest(clone, revision)["manifest"]
            launch = dict(edition=revision, manifest=manifest, review=pack["review"], origins=origins)
            scope.readiness(clone, launch)
            dependencies, prerequisites = inventory(clone, pack, launch, plan, ledger)
            portable.validate(clone)
            timers = clone.execute("SELECT count(*) FROM scheduled WHERE resolved=0").fetchone()[0]
            actors = clone.execute("SELECT count(*) FROM actor").fetchone()[0]
            require(timers == actors == 0, "staging contains live actors or scheduled work")
    return dict(campaign_active=False, staged_copy_verified=True, edition=revision, manifest=manifest,
                record_counts=counts, actors=actors, armed_timers=timers,
                dependency_counts=dict(Counter(item["disposition"] for item in dependencies)),
                opening_prerequisite_count=len(prerequisites)), dependencies, prerequisites


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--edition", required=True, type=Path)
    parser.add_argument("--origins", required=True, type=Path)
    parser.add_argument("--opening", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--private-details", action="store_true", help="Include identifiers. Keep output private.")
    args = parser.parse_args()
    try:
        ledger = {(row["id"], row["version"]): row for row in read_json(args.ledger)}
        receipt, dependencies, prerequisites = verify(args.base, read_json(args.edition), read_json(args.origins),
                                                    read_json(args.opening), ledger)
        if args.private_details:
            receipt.update(dependencies=dependencies, opening_prerequisites=prerequisites)
        print(json.dumps(receipt, indent=2))
        return int(any(row["disposition"] != "listed_usable" for row in dependencies))
    except (KeyError, OSError, TypeError, ValueError, sqlite3.Error) as error:
        detail = str(error) if args.private_details else "Native staging checks did not complete. Re-run with private output."
        print(json.dumps(dict(staged_copy_verified=False, error=detail)))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
