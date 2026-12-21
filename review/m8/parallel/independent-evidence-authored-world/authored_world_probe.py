"""Disposable full-catalogue world handoff and opening-path verification.

Run via PYTHONPATH=review/m8/parallel:.:tests python3.12 -B <this-file>.
Reads only public source archives and generates a synthetic edition.
"""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from authoring.character_example import draft, ref
from engine import atlas, characters, equipment, host, kernel, stories
from independent_probe import Rolls
from test_m4 import records
from test_m61 import ready

ROOT = Path(__file__).resolve().parents[4]
CATALOGUES = (
    ("import-dm", "dm/Caldris-v0.2.zip"),
    ("import-equipment", "review/Caldris-Equipment-Materials-v0.1.zip"),
    ("import-perk-review", "review/Caldris-Perks-v0.1.zip"),
    ("import-enchantments", "review/Caldris-Enchantments-v0.1.zip"),
    ("import-production", "review/Caldris-Final-Catalogue-Additions-v0.1.zip"),
    ("import-population", "review/Caldris-Final-Catalogue-Additions-v0.1.zip"),
)


def cli(db, command, *args, success=True):
    terms = [json.dumps(arg) if isinstance(arg, (dict, list)) else str(arg) for arg in args]
    proc = subprocess.run([sys.executable, "-B", str(ROOT / "caldris.py"), "--db", str(db), command, *terms],
                          cwd=ROOT, capture_output=True, text=True)
    if (proc.returncode == 0) != success:
        raise AssertionError((command, proc.stdout, proc.stderr))
    return json.loads(proc.stdout if proc.stdout.strip() else proc.stderr)


def blob(path, data):
    path.write_text(json.dumps(data))
    return "@" + str(path)


def origin(key, selection):
    row = deepcopy(next(row for row in records() if row["id"] == "fixture.origin"))
    row.update(id=key, name=key)
    row["data"].update(places=[dict(id="a", version=1)], ancestries=[selection], spells=[])
    return row


def install(directory, synthetic):
    label = "play" if synthetic else "stage"
    db = directory / (label + ".sqlite")
    cli(db, "init-fixture" if synthetic else "init")
    cli(db, "import", blob(directory / (label + "-foundation.json"), records()))
    imports = {command: cli(db, command, ROOT / source) for command, source in CATALOGUES}
    pack = ready()
    pack.update(world="synthetic-beta-handoff", synthetic=synthetic)
    pack["calendar"][0]["anchor"]["year"] = 412
    pack["route"][0]["distance_m"] = 10
    pack["quest"][0]["deadline"]["at"] = 1200
    pack["quest"][0]["truth"] = "SYNTHETIC-SEALED-TRUTH"
    pack["milestone"][0].update(at=32, scope="b")
    dwarf, human = (dict(id="ancestry." + name, version=1) for name in ("dwarf", "human"))
    origins = [origin("test.dwarf-origin", dwarf), origin("test.human-origin", human),
               origin("test.control-origin", ref("ancestry"))]
    checked = cli(db, "world-check", blob(directory / (label + "-pack.json"), pack))
    request = blob(directory / (label + "-install.json"), dict(pack=pack, catalogue=origins))
    installed = cli(db, "world-import", request)
    assert checked == installed == cli(db, "world-import", request)
    anchor = cli(db, "dm-manifest", {"edition": 1})
    readiness = {}
    for row in origins:
        launch = dict(edition=1, manifest=anchor["manifest"], review=pack["review"],
                      origins=[dict(id=row["id"], version=1)])
        readiness[row["id"]] = cli(db, "world-ready", launch, success=row["id"] == "test.control-origin")
    with closing(kernel.connect(db)) as conn:
        counts = {table: conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                  for table in ("content", "canon", "edition", "scheduled", "actor")}
    assert counts["actor"] == 0
    assert counts["scheduled"] == (2 if synthetic else 0)
    return db, dict(imports=imports, counts=counts, readiness=readiness, manifest=anchor["manifest"])


def expand_staging(database, scratch, old_digest):
    with closing(kernel.connect(database)) as db:
        edition = json.loads(db.execute("SELECT body FROM edition WHERE revision=1").fetchone()[0])
    edition["revision"] = 2
    previous = "b"
    for n in range(2, 64):
        current = f"test.place-{n}"
        place = dict(edition["place"][1], id=current, name=current, point=[50 + n, 20])
        route = dict(edition["route"][0], id=f"test.route-{n}", name=f"Synthetic route {n}",
                     origin=previous, destination=current)
        route.pop("geometry")
        edition["place"].append(place)
        edition["route"].append(route)
        previous = current
    starter = edition["quest"][0]
    for n, tier in enumerate([3] * 24 + [4] * 6 + [5] * 2, 1):
        prior = edition["quest"][-1]["id"]
        quest = dict(starter, id=f"test.arc-{n}", tier=tier, name=f"Synthetic arc {n}",
                     dependencies=[dict(quest=prior, ending="end")],
                     deadline=dict(kind="relative", duration=3600, ending="late", trigger="acceptance"))
        edition["quest"].append(quest)
    guard = cli(database, "dm-guard", {})
    invalid = deepcopy(edition)
    invalid["quest"][0]["dependencies"] = [dict(quest=invalid["quest"][-1]["id"], ending="end")]
    refused = cli(database, "world-import", blob(scratch / "invalid-edition.json", dict(pack=invalid, expected=guard)),
                  success=False)
    assert "cyclic" in refused["error"] and cli(database, "dm-guard", {}) == guard
    confirmed = cli(database, "world-import", blob(scratch / "expanded-edition.json", dict(pack=edition, expected=guard)))
    assert [confirmed["counts"][kind] for kind in ("place", "route", "quest")] == [64, 63, 33]
    assert confirmed["tranches"]["world"]["actual"] == [25, 6, 2]
    launch = dict(edition=2, manifest=old_digest, review=edition["review"],
                  origins=[dict(id="test.control-origin", version=1)])
    assert "wrong baseline digest" in cli(database, "world-ready", launch, success=False)["error"]
    manifest = cli(database, "dm-manifest", {"edition": 2})["manifest"]
    assert cli(database, "world-ready", dict(launch, manifest=manifest))["ready"]
    assert cli(database, "verify")["mode"] == "staging"
    with closing(kernel.connect(database)) as db:
        assert not db.execute("SELECT 1 FROM actor UNION ALL SELECT 1 FROM scheduled LIMIT 1").fetchone()
    return dict(edition=2, places=64, routes=63, world_arcs=[25, 6, 2], cycle_rejected_atomically=True,
                stale_digest_rejected=True, armed_timers=0, actors=0, manifest=manifest)


def guarded(db, key, *actions, faces=(), accepted=True, viewer=None):
    guard = host.look(db, {} if viewer is None else {"viewer": viewer})["context"]["guard"]
    ask = dict(id=key, guard=guard, actions=list(actions), adjudicate=True)
    if viewer:
        ask["viewer"] = viewer
    dice = Rolls(*faces)
    result = host.turn(db, ask, dice)
    assert result["committed"] == accepted, (key, result)
    if result["committed"]:
        assert "reconstruct" not in result, (key, result)
    return ask, result


def create(db, who, lineage="dwarf"):
    choices = {} if lineage == "dwarf" else {"skill": "Athletics"}
    create = dict(draft(), origin=dict(id=f"test.{lineage}-origin", version=1), place=dict(id="a", version=1),
                  ancestry=dict(id=f"ancestry.{lineage}", version=1), ancestry_choices=choices, spells=[],
                  relationships=[dict(npc=dict(id="n", version=1), connection="Known")],
                  gear=[dict(entry=ref("equipment"), count=1), dict(entry=ref("material"), count=15)])
    _, edited = guarded(db, f"draft-{who}", dict(op="edit_draft", actor=who, changes=create))
    review = characters.draft_view(db, who)
    action = dict(op="confirm_draft", actor=who, draft_revision=edited["session"]["revision"], confirm=True)
    if lineage == "human":
        assert not review["confirmable"] and "acclimation" in json.dumps(review), review
        _, refused = guarded(db, f"confirm-{who}", action, accepted=False)
        assert refused["session"]["revision"] == edited["session"]["revision"]
        assert not db.execute("SELECT 1 FROM actor WHERE id=?", (who,)).fetchone()
        return
    assert review["confirmable"], review
    guarded(db, f"confirm-{who}", action)
    assert characters.load(db, who)["ancestry_selection"]["package"] == "ancestry.dwarf"


def round_path(db, path, scratch):
    def run(key, op, **fields):
        return guarded(db, key, dict(op=op, **fields), viewer="hero")
    run("public-gate", "schedule", id="beat", due=34, notice="Proceed across the bridge?", public=True, decision=True)
    guarded(db, "initiative", dict(op="start_battle", actors=["hero", "guide"], public=True), faces=(19, 1), viewer="hero")
    run("hero-end", "end_turn", actor="hero", public=True)
    request, stopped = run("guide-end", "end_turn", actor="guide", public=True)
    assert stopped["session"]["seconds"] == 32 and stopped["next"]["required"] == "settle_pending"
    archive = scratch / "round.zip"
    receipt = cli(path, "export", archive)
    dest = scratch / "round-restored"
    cli(path, "verify-restore", archive, dest, receipt["sha256"])
    with closing(kernel.connect(dest / "state.sqlite")) as restored:
        before = host.look(restored, {"viewer": "hero"})
        assert before["next"]["required"] == "settle_pending"
        assert host.turn(restored, request, Rolls())["receipt"] == stopped["receipt"]
        task = before["next"]["pending"][0]["id"]
        request = dict(op="settle_pending", id=task, basis="The bridge is passable",
                       guard=before["context"]["guard"], effect=dict(feature="bridge", value="open"))
        _, settled = guarded(restored, "settle", request, viewer="hero")
        assert settled["next"]["required"] == "finish_round"
        _, second = guarded(restored, "second-stop", dict(op="end_turn", actor="guide", public=True), viewer="hero")
        assert second["session"]["seconds"] == 34 and second["next"]["decision"] == "beat"
        guarded(restored, "answer", dict(op="answer", id="beat", choice="Proceed"), viewer="hero")
        _, resumed = guarded(restored, "finish", dict(op="end_turn", actor="guide", public=True), viewer="hero")
        assert resumed["session"]["seconds"] == 35 and resumed["receipt"]["outcomes"][0]["active"] == "hero"
        guarded(restored, "truce", dict(op="end_battle", actor="hero", reason="Safe route", resolution="truce", public=True),
                viewer="hero")
    return dest / "state.sqlite"


def play(database, scratch):
    with closing(kernel.connect(database)) as db:
        create(db, "blocked-choice", "human")
        create(db, "hero")
        create(db, "guide")
        guarded(db, "guide-introduction", dict(op="introduce", id="n", sheet="guide"), viewer="hero")
        for transition, extra in (("discover", {}), ("accept", {"participates": True})):
            guarded(db, "quest-" + transition, dict(op="story", id="q", basis="Synthetic opening", transition=transition, **extra),
                    viewer="hero")
        for who in ("hero", "guide"):
            guarded(db, "depart-" + who, dict(op="travel", actor=who, route="ab", mode="walk", background=True), viewer="hero")
        guarded(db, "arrive", dict(op="advance", seconds=29), viewer="hero")
        assert all(atlas.presence(db, who)["place"] == "b" for who in ("hero", "guide"))
        assert not db.execute("SELECT 1 FROM content WHERE id IN ('a','b','n')").fetchone()
        play_path = round_path(db, database, scratch)
    with closing(kernel.connect(play_path)) as db:
        guarded(db, "develop", dict(op="story", id="q", transition="develop", stage="phase", basis="Bridge traversed"),
                dict(op="story", id="q", transition="resolve", ending="end", basis="Safe arrival"), viewer="hero")
        guarded(db, "observed-only", dict(op="journal_entry", viewer="hero", id="q", observed="The bridge is open.",
                                         basis="Seen directly"), viewer="hero")
        guarded(db, "learn", dict(op="learn_recipe", actor="hero", recipe=ref("recipe"), source="Workshop instructions",
                                  public=True), viewer="hero")
        guarded(db, "project", dict(op="start_project", actor="hero", recipe=ref("recipe"), project="kit",
                                    station="fixture.equipment", quality="standard", batch=1, public=True), viewer="hero")
        guarded(db, "work", dict(op="work_project", actor="hero", project="kit", seconds=60, public=True), viewer="hero")
        request, result = guarded(db, "finish-kit", dict(op="finish_project", actor="hero", project="kit", public=True),
                                  faces=(10,), viewer="hero")
        assert stories.arc(db, "q")["ending"] == "end"
        assert equipment.lot(characters.load(db, "hero"), "output/kit/0")["entry"] == ref("consumable")
    notes = cli(play_path, "journal", {"viewer": "hero"})
    assert "The bridge is open." in json.dumps(notes) and "SYNTHETIC-SEALED-TRUTH" not in json.dumps(notes)
    verified = cli(play_path, "verify")
    final = scratch / "finished.zip"
    receipt = cli(play_path, "export", final)
    dst = scratch / "finished"
    cli(play_path, "verify-restore", final, dst, receipt["sha256"])
    with closing(kernel.connect(dst / "state.sqlite")) as db:
        assert host.turn(db, request, Rolls())["receipt"] == result["receipt"]
        assert stories.arc(db, "q")["ending"] == "end"
        assert atlas.presence(db, "hero")["place"] == "b"
    return dict(route_elapsed=29, round_events=[32, 34, 35], played_ancestry="ancestry.dwarf",
                unavailable_ancestry_refused="ancestry.human",
                quest="resolved", production="one portable output", verified=verified,
                private_truth_excluded_from_journal=True, trusted_round_and_final_restore=True, exact_retry=True)


def main():
    with TemporaryDirectory(prefix="caldris-world-check-") as folder:
        scratch = Path(folder)
        for synthetic in (False, True):
            database, setup = install(scratch, synthetic)
            print(json.dumps(dict(mode="synthetic" if synthetic else "staging", **setup)), flush=True)
            if synthetic:
                print(json.dumps(play(database, scratch)), flush=True)
            else:
                blocked = cli(database, "transact", dict(id="staging-probe", expected_revision=0,
                              actions=[dict(op="advance", seconds=1)]), success=False)
                assert "staging is paused" in blocked["error"]
                print(json.dumps(dict(staging_refusal=blocked, verified=cli(database, "verify"))), flush=True)
                print(json.dumps(dict(expanded_staging=expand_staging(database, scratch, setup["manifest"]))), flush=True)


if __name__ == "__main__":
    main()
