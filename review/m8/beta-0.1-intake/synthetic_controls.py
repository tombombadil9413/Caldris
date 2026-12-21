"""Generate and exercise an inactive full-catalogue intake control, with no campaign sources."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from engine import ancestry, kernel, scope
from preflight import read_json, verify
from test_m4 import records
from test_m61 import ready


def main(base, ledger_file):
    pack = ready()
    pack.update(world="synthetic-intake-control", synthetic=False)
    pack["calendar"][0]["anchor"]["year"] = 412
    origin = deepcopy(next(row for row in records() if row["id"] == "fixture.origin"))
    origin.update(id="test.intake-origin")
    origin["data"].update(places=[dict(id="a", version=1)], ancestries=[ancestry.ref("ancestry.dwarf")], spells=[], gear=[])
    envelope = dict(pack=pack, catalogue=[origin])
    ledger = {(row["id"], row["version"]): row for row in read_json(ledger_file)}
    origins = [dict(id=origin["id"], version=1)]
    plan = dict(origin=origins[0], start=dict(id="a", version=1), opening_quest="q", opening_ending="end",
                legs=[dict(route=dict(id="ab", version=1), to=dict(id="b", version=1), mode="walk")],
                requirements=[dict(entry=ancestry.ref("ancestry.dwarf"), quest="q", facet="starting ancestry",
                                   acquisition="creator"), dict(entry=ancestry.ref("ancestry.beastkin"), quest="q",
                                   facet="native hearing scope", acquisition="creator"),
                              dict(entry=dict(id="arcane.alarm", version=1),
                                   quest="q", facet="alarm effect", acquisition="opening quest reward"),
                              dict(entry=dict(id="test.missing", version=1),
                                   quest="q", facet="test effect", acquisition="test reward")])
    # Work from a temporary copy of the installed public catalogue rows. No edition is added to base.
    with TemporaryDirectory(prefix="beta-intake-control-") as folder:
        control = Path(folder) / "control.sqlite"
        with closing(sqlite3.connect(base.resolve().as_uri()+"?mode=ro", uri=True)) as source, closing(
            sqlite3.connect(control)
        ) as destination:
            source.backup(destination)
        with closing(kernel.connect(control)) as db:
            before = scope.guard(db)
        receipt, details, prerequisites = verify(control, envelope, origins, plan, ledger)
        assert receipt["dependency_counts"] == {"listed_usable": 1, "needs_facet_review": 1, "unavailable": 1, "missing_edition_pin": 1}, (receipt, details)
        assert receipt["staged_copy_verified"] and not receipt["actors"] and not receipt["armed_timers"]
        bad = deepcopy(plan)
        bad["legs"][0]["to"] = {"id": "a", "version": 1}
        try:
            verify(control, envelope, origins, bad, ledger)
        except ValueError as error:
            assert "route is disconnected or reversed" in str(error), error
        else:
            raise AssertionError("accepted invalid route")
        with closing(kernel.connect(control)) as db:
            assert scope.guard(db) == before
            assert not db.execute("SELECT 1 FROM edition").fetchone()
        print(json.dumps(dict(synthetic_only=True, source_unchanged=True, broken_route_refused=True, **receipt)))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
