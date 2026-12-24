"""Beta 0.1: translate a private creative baseline into the native staging inputs, without authoring anything.

    python3.12 -B beta/convert_baseline.py <baseline.zip> <expected-sha256> <private-output-folder>

Reads the archive read-only and verifies its SHA-256 and every MANIFEST.json file digest before using it. Writes into
the private output folder (refused inside the source tree): `envelope.json`, `launch.json` (no manifest; staging binds
it) and `conversion-report.json`. The world edition is copied unchanged except for fields the launch plan supplies and
the native launch contract requires, each listed in the report:

- the civil calendar's `anchor` and `weekdays`, from the plan's `calendar_anchor` (month and weekday names become
  their one-based positions; the authored weekday anchor must agree);
- each milestone's `trigger` and `effect`, from the plan's matching occurrence (same ID, scope and second;
  `independent_absolute` becomes `absolute`; a private-adjudication policy becomes a `private` effect);
- each fixed quest deadline's `trigger`, from its matching occurrence (`independent_absolute`, same second, becomes
  `absolute`).

Origins become native origin records: the proposal's place, the executable reviewed ancestries, and no starting spells,
innate techniques or gear (the plan authorizes no inferred capability or possessions). Proposal prose has no native
origin field; it stays in the private source for the DM. Anything that does not match exactly stops the conversion.
Nothing here activates a campaign.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WORLD, PLAN = "world-reviewed.json", "launch-plan-provisional.json"
PLAN_FORMAT = "caldris.authoring.provisional-launch.1"
EXECUTABLE = ("ancestry.beastkin", "ancestry.draconic", "ancestry.dwarf", "ancestry.elf", "ancestry.fae_blooded",
              "ancestry.halfling", "ancestry.human", "ancestry.mixed_heritage", "ancestry.orc", "ancestry.riverborn")


class Refused(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Refused(message)


def read(archive, expected):
    data = Path(archive).read_bytes()
    need(hashlib.sha256(data).hexdigest() == expected, "baseline archive digest mismatch")
    with zipfile.ZipFile(archive) as z:
        need(z.testzip() is None, "corrupt baseline archive")
        names = z.namelist()
        need(all("/" not in n and not n.startswith(".") for n in names), "unexpected archive layout")
        files = {n: z.read(n) for n in names}
    manifest = json.loads(files["MANIFEST.json"])
    need(set(manifest["files"]) | {"MANIFEST.json"} == set(files), "manifest does not list the archive exactly")
    for name, digest in manifest["files"].items():
        need(hashlib.sha256(files[name]).hexdigest() == digest, f"internal digest mismatch: {name}")
    return manifest, json.loads(files[WORLD]), json.loads(files[PLAN]), json.loads(files.get("ancestry-ids.json", b"[]"))


def convert(world, plan):
    need(plan.get("format") == PLAN_FORMAT and plan["active"] is False, "unsupported launch plan")
    need(world["format"] == "caldris.m6.1" and world["synthetic"] is False and world["stage"] == "reviewed",
         "not a reviewed real edition")
    need(plan["edition"] == world["revision"] and plan["world"] == world["world"], "plan names another edition")
    pack = deepcopy(world)
    notes, changes = [], []

    # Calendar anchor.
    a = plan["calendar_anchor"]
    civil = next(c for c in pack["calendar"] if c["id"] == pack["clock"])
    need(a["calendar"] == civil["id"] and "anchor" not in civil and "weekdays" not in civil, "calendar already anchored")
    months = [m if isinstance(m, str) else m["name"] for m in civil["months"]]
    weekdays = list(a["weekdays"])
    need(len(set(weekdays)) == len(weekdays) and a["weekday"] in weekdays and a["month"] in months, "unknown calendar names")
    anchor = dict(year=a["year"], month=months.index(a["month"]) + 1, day=a["day"], second=a["second_of_day"],
                  weekday=weekdays.index(a["weekday"]) + 1)
    w = a["weekday_anchor"]
    need(w["year"] == a["year"] and w["month"] == a["month"], "weekday anchor outside the start month")
    need((weekdays.index(w["weekday"]) + (a["day"] - w["day"])) % len(weekdays) == anchor["weekday"] - 1,
         "weekday anchor disagrees with the start weekday")
    civil.update(anchor=anchor, weekdays=weekdays)
    changes.append(dict(field="calendar.anchor+weekdays", records=1))
    notes.append("calendar: start anchor and weekdays supplied from the plan; the authored weekday anchor agrees")
    notes.append("calendar: no native field for `ashen_days_continue_week`; native weekdays run continuously, which matches "
                 "true but should be confirmed by the creative author")
    notes.append("calendar: lunar observances have no native field and no mechanical specification; left to the DM")

    # Milestones and deadlines.
    occurrences = {o["id"]: o for o in plan["occurrences"]}
    need(len(occurrences) == len(plan["occurrences"]), "duplicate occurrence")
    used = set()
    for m in pack["milestone"]:
        o = occurrences.get(m["id"])
        need(o and o["trigger"] == "independent_absolute" and o["time_basis"] == "launch_elapsed_seconds"
             and o["at"] == m["at"] and o["scope"] == m["scope"] and "trigger" not in m and "effect" not in m,
             f"milestone without an exact occurrence: {m['id']}")
        need(o["policy"].startswith("private scoped adjudication"), f"unmapped milestone policy: {m['id']}")
        m.update(trigger="absolute", effect=dict(kind="private"))
        used.add(o["id"])
    changes.append(dict(field="milestone.trigger+effect", records=len(pack["milestone"])))
    for q in pack["quest"]:
        d = q["deadline"]
        if d["kind"] == "none":
            continue
        need(d["kind"] == "fixed" and "trigger" not in d, f"unmapped deadline kind: {q['id']}")
        o = [x for x in plan["occurrences"] if x["subject"] == q["id"] and x["id"].startswith("deadline.")]
        need(len(o) == 1 and o[0]["trigger"] == "independent_absolute" and o[0]["at"] == d["at"]
             and o[0]["time_basis"] == "launch_elapsed_seconds", f"deadline without an exact occurrence: {q['id']}")
        d["trigger"] = "absolute"
        used.add(o[0]["id"])
    changes.append(dict(field="quest.deadline.trigger", records=sum(q["deadline"]["kind"] != "none" for q in pack["quest"])))
    need(used == set(occurrences), "occurrences without a matching milestone or deadline")
    notes.append("deadlines: native absolute fixed deadlines resolve automatically at the authored second; the plan's "
                 "'DM verify prerequisites' step has no native counterpart and needs the creative author's confirmation")

    # Origins.
    places = {p["id"]: p["version"] for p in pack["place"]}
    origins = []
    for o in plan["origin_proposals"]:
        need(o["place"] in places, f"origin place not in the edition: {o['id']}")
        need(set(o) == {"id", "place", "name", "context", "limitations", "status"}, f"unexpected origin fields: {o['id']}")
        origins.append(dict(id=o["id"], version=1, kind="origin", name=o["name"], tags=[], dependencies=[],
                            data=dict(spells=[], innate_minors=[], gear=[],
                                      places=[dict(id=o["place"], version=places[o["place"]])],
                                      ancestries=[dict(id=k, version=1) for k in EXECUTABLE])))
    notes.append("origins: place and all ten executable ancestries; no starting spells, techniques or gear, because "
                 "the plan authorizes no inferred capability or possessions. Context and limitations stay DM-facing")
    launch = dict(edition=pack["revision"], origins=[dict(id=o["id"], version=1) for o in origins],
                  review=dict(authorship=dict(by="ChatGPT (creative proposals); Claude (native conversion)",
                                              notes="Native launch inputs translated mechanically from the reviewed "
                                                    "baseline's provisional launch plan; no content authored."),
                              critical=dict(by="Claude (conversion self-check; not an independent review)",
                                            notes="Checked exact occurrence, calendar and place matches; independent "
                                                  "critical review by Codex required before activation.")))
    report = dict(format="caldris.beta.conversion.1", world=pack["world"], edition=pack["revision"], changes=changes,
                  origins=len(origins), ancestries=list(EXECUTABLE), notes=notes,
                  unmapped_plan_fields=sorted(k for k in plan if k not in (
                      "format", "world", "edition", "active", "calendar_anchor", "occurrences", "origin_proposals")))
    return dict(pack=pack, catalogue=origins), launch, report


def main(archive, expected, out):
    out = Path(out).expanduser().resolve()
    need(out.is_dir() and out != ROOT and ROOT not in out.parents, "private output folder required outside the source tree")
    manifest, world, plan, _ = read(archive, expected)
    envelope, launch, report = convert(world, plan)
    report["source"] = dict(sha256=expected, files=len(manifest["files"]), internal_digests="verified")
    for name, body in (("envelope.json", envelope), ("launch.json", launch), ("conversion-report.json", report)):
        (out / name).write_text(json.dumps(body, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    try:
        print(json.dumps(main(*sys.argv[1:4]), indent=1))
    except Refused as exc:
        print(json.dumps(dict(ok=False, refused=str(exc))))
        sys.exit(1)
