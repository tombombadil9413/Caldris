"""Bounded additional M8.1 QA probes and candidate readiness overlay."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from m81_host import PIN
from run import Lab, check, git


def expiry(lab):
    from engine import author, catalogue_integration, encounter, kernel
    from fixture import Session, action, doc, tick

    s = Session(lab, "dated-doses", actors=False, events=False, gear=["weapon.dagger"])
    catalogue_integration.import_production(s.db, lab.src/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
    pairs = (("stone_guard", "stone_skin", "ward:physical", 2, 1, 70),
             ("storm_dash", "windstride", "stride:ordinary", 5, 2, 35))
    records = {key: {"id": "consumable."+key, "version": 1} for pair in pairs for key in pair[:2]}
    origin = kernel.lookup(s.db, "fixture.origin")
    origin["version"] += 1
    origin["data"]["gear"].extend(records.values())
    author.author_import(s.db, [origin])
    for i, (strong, weak, channel, high, low, remaining) in enumerate(pairs):
        who = f"tester{i}"
        s.create(who, doc(origin={k:origin[k] for k in ("id", "version")},
                          gear=[dict(entry=records[key], count=1) for key in (strong, weak)]))

        def due(key):
            return s.db.execute("SELECT scheduled.due FROM effect JOIN scheduled ON effect.expiry=scheduled.id "
                                "WHERE effect.target=? AND effect.spell=?", (who, "consumable."+key)).fetchone()[0]

        s.turn(action("use_item", actor=who, lot="consumable."+strong, safe=True))
        s.turn(tick(due(strong)-kernel.state(s.db)["seconds"]-remaining))
        s.turn(action("use_item", actor=who, lot="consumable."+weak, safe=True))
        both = encounter.protection(s.db, who, channel)
        first, second = due(strong), due(weak)
        check(both == high and first < second, "stronger effect not preserved with distinct expiry")
        s.turn(tick(first-kernel.state(s.db)["seconds"]))
        weaker = encounter.protection(s.db, who, channel)
        s.turn(tick(second-kernel.state(s.db)["seconds"]))
        expired = encounter.protection(s.db, who, channel)
        check((weaker, expired) == (low, 0), "remaining weaker effect or its expiry was lost")
        lab.emit("QA-007 distinct expiry", "strongest, then surviving weaker, then zero",
                 channel=channel, due=[first, second], powers=[both, weaker, expired])
    s.close()


def ancestry_and_overlay(lab):
    from authoring import ancestry_program as adapter
    from engine import ancestry, author, bindings, catalogue_integration, catalogue_map as cm, characters, kernel
    from test_m8_perks import rows
    from fixture import Session, doc
    s = Session(lab, "ancestry-qa", actors=False, events=False, gear=["weapon.dagger"])
    catalogue_integration.import_population(s.db, lab.src/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
    root = kernel.lookup(s.db, "fixture.origin")
    root["version"] += 1
    root["data"]["ancestries"].extend(ancestry.ref(key) for key in ancestry.PINS)
    author.author_import(s.db, [root])
    choices = {
        "beastkin": {"sense": "hearing", "locomotion": "climbing"},
        "dwarf": {}, "fae_blooded": {}, "orc": {},
        "mixed_heritage": dict(heritages=["ancestry.orc", "ancestry.dwarf"],
                               package="ancestry.dwarf", package_choices={}),
    }
    origin = {k: root[k] for k in ("id", "version")}
    s.create("legacy", doc(origin=origin))
    baseline = characters.load(s.db, "legacy")
    for key, selection in choices.items():
        s.create(key, doc(origin=origin, ancestry=ancestry.ref("ancestry."+key), ancestry_choices=selection))
        created = characters.load(s.db, key)
        fields = ("stats", "resources", "copper", "skills", "perks", "affinities", "spells", "xp")
        check(all(created[k] == baseline[k] for k in fields), "ancestry changed a budget")
        lab.emit("native creator", "selection persists with unchanged budget", ancestry=key,
                 selection=created["ancestry_selection"])
    for key, trait in ancestry.BLOCKED.items():
        who = "blocked-"+key.split(".")[-1]
        s.turn(dict(op="edit_draft", actor=who, changes=doc(origin=origin, ancestry=ancestry.ref(key), ancestry_choices={})))
        view = characters.draft_view(s.db, who)
        check(not view["confirmable"] and all(name in view["invalid"] for name in trait), "blocked ancestry became selectable")
        lab.emit("blocked creator", "confirmed refusal names missing trait", ancestry=key, trait=trait)
    s.close()
    check(ancestry.PINS == adapter.PINS and ancestry.OPTIONS == adapter.OPTIONS and
          {k: [vars(c) for c in v] for k, v in ancestry.CHECKS.items()} ==
          {k: [vars(c) for c in v] for k, v in adapter.CHECKS.items()}, "ancestry table drift")
    programs = {key: cm.perk_status(program) for key, program in cm.PERKS.items()}
    locked = sorted(row["id"] for row in rows() if programs[row["id"]] == "complete"
                    and any(programs[prereq] != "complete" for prereq in row["prerequisites"]))
    perks = dict(Counter(programs.values()))
    perks.update(locked_complete=locked, purchasable_if_eligible=perks["complete"]-len(locked))
    summary = {
        "candidate": PIN, "perks": perks,
        "ancestry": {
            "legacy": "synthetic control",
            "selectable": ["ancestry."+key for key in choices],
            "blocked": ancestry.BLOCKED,
            "scoped_resolution": "partial for selected packages; forced maneuver opposition is not wired",
            "production_status": "this is a candidate, not the production ledger",
        },
        "enchantments": {
            "native_fixture_only": sorted(bindings.CATALOGUE_BINDINGS),
            "hook_only": ["enchant.steady_heart"], "staged_effects_including_hook_only": 90,
            "techniques_staged": 100, "catalogue_acquisition_enabled": 0,
        },
        "production_ledger": "summary.json ancestry/enchantments stays staged on production",
    }
    lab.save("readiness.json", summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.engine, args.out = args.engine.resolve(), args.out.resolve()
    check(git(args.engine,"rev-parse","HEAD") == PIN and not git(args.engine,"status","--porcelain"), "clean exact engine required")
    sys.path[:0] = [str(args.engine), str(args.engine/"tests")]
    args.seed, args.commit = 907, PIN
    args.out.mkdir(parents=True)
    with TemporaryDirectory(dir=args.out) as temp:
        lab = Lab(args, Path(temp), "probes", 0)
        expiry(lab)
        ancestry_and_overlay(lab)


if __name__ == "__main__":
    main()
