"""Build and verify the pinned M8.1 host fixture, and check historical restore paths."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from run import Lab, check, encode, git, sha

PIN = "710220324f0fe82dc4937451566adf61d05d7c84"
QA_PIN = "e80ec7e3f707c106b117e0da26d7f5e0d209bbac"
FROZEN_SHA = "56073561da56bf72e9e6fd424699cb992122f35caca80e6be847f67ef1e455d9"
MEREWICK_SHA = "10123820876f31598407208939b0f25e1a01ec62e9458fa1ccf827ae7cbf7902"
SEED = "M81-synthetic-seed.zip"
PACK = "Caldris-M8.1-Synthetic-Verification.zip"
BUILD = "6.0-master-M8.1"
DOCS = Path(__file__).with_name("m81-kit")
ANCESTRY = {"id": "ancestry.dwarf", "version": 1}
PERK = {"id": "perk.int.field_scholar", "version": 1}
DAGGER = {"id": "weapon.dagger", "version": 1}
ARMOR = {"id": "armor.clothing", "version": 1}


def actor_documents(slot):
    db = (slot/"state.sqlite").resolve()
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro", uri=True)) as handle:
        return {key: json.loads(value) for key, value in handle.execute("select id,document from actor order by id")}


def create(lab):
    from engine import ancestry, author, catalogue_integration as ci, characters, encounter, equipment, kernel
    from engine import perk_review, portable, views
    from fixture import Session, doc, action, ref
    from host_fixture import SECRET, world_fixture

    source = lab.src/"review"
    s = Session(lab, name="m81", actors=False, gear=[DAGGER["id"], ARMOR["id"]], customize_world=world_fixture)
    ci.import_population(s.db, source/"Caldris-Final-Catalogue-Additions-v0.1.zip")
    ci.import_enchantments(s.db, source/"Caldris-Enchantments-v0.1.zip")
    perk_review.import_review(s.db, source/"Caldris-Perks-v0.1.zip")
    origin = kernel.lookup(s.db, "fixture.origin")
    origin["version"] += 1
    origin["data"]["ancestries"].extend(ancestry.ref(key) for key in ancestry.PINS)
    author.author_import(s.db, [origin])
    origin_ref = {key: origin[key] for key in ("id", "version")}

    # Keep the existing host actors; the separate probes exercise every eligible package.
    actors = (
        ("hero", "Ari Flint", dict(ancestry=ANCESTRY, ancestry_choices={}, perks=[PERK],
                                   gear=doc()["gear"]+[dict(entry=DAGGER, count=1), dict(entry=ARMOR, count=1)])),
        ("keeper", "Iona Reed", {}),
        ("courier", "Dane Pike", {}),
    )
    for ident, name, selection in actors:
        draft = doc(origin=origin_ref, **selection)
        draft["profile"]["name"] = name
        s.create(ident, draft)
    for who, ident in (("keeper", "n"), ("courier", "j")):
        s.turn(dict(op="introduce", id=ident, sheet=who), dm=True)
    for ident, key in (("wolf", "wolf"), ("skeletal", "skeleton")):
        s.turn(dict(op="spawn_creature", actor=ident, creature=ancestry.ref(f"creature.{key}"),
                    place=ancestry.ref("b"), name=key.title()), dm=True)
    s.turn(dict(op="discover", viewer="hero", id="b", degree="rumored", basis="Public route sign"), dm=True)
    s.turn(dict(op="journal_entry", viewer="hero", id="a", observed="Relay inspection at the portable worktable.",
                basis="Public notice"), dm=True)
    s.turn(action("learn_recipe", recipe=ref("recipe"), source="Synthetic relay instruction"))
    hero = characters.load(s.db, "hero")
    # Prebound synthetic gear only. The native creator never grants a catalogue technique.
    for lot, slot, quality, keys in ((DAGGER["id"], "right", "fine", ("consecrated_edge", "keen_edge")),
                                     (ARMOR["id"], "torso", "fine", ("glacial_plate",))):
        line = equipment.lot(hero, lot)
        line.update(location=slot, quality=quality, enchants=[ancestry.ref("enchant."+key) for key in keys])
    equipment.validate(s.db, hero)
    encounter.save(s.db, "hero", hero)
    view = views.view(s.db, dict(view="sheet", viewer="hero"))["text"]
    check(SECRET not in view and "Dwarf" in view, "player sheet disclosure or missing ancestry")
    (lab.out/"PLAYER-SHEET.txt").write_text(view+"\n")
    result = portable.export(s.db, lab.out/SEED)
    s.close()
    return result


def verified_cli(cli, native, slot, digest):
    return cli("verify-restore", str(native), str(slot), digest)


def run_turn(cli, key, viewer, action, *, dm=False, previous=None, expected=0):
    request = previous or dict(id=key, viewer=viewer, guard=cli("look", encode({"viewer":viewer}))["context"]["guard"],
                               adjudicate=dm, actions=[action])
    return cli("turn", encode(request), expected=expected), request


def historical(lab, reader, packet, merewick):
    from host_fixture import Cli
    old_archive = packet/"reference/M8.0-early-seed.zip"
    check(sha(old_archive.read_bytes()) == FROZEN_SHA, "frozen archive digest")
    old_reader_dir = lab.tmp/"historical-reader"
    old_reader_dir.mkdir()
    # Only the separately pinned historical archive supplies this executable reader.
    with ZipFile(old_archive) as old:
        for member in old.namelist():
            if member not in {"state.sqlite", "manifest.json", "resume.json"}:
                old.extract(member, old_reader_dir)
    original = lab.tmp/"historical-slot"
    original_receipt = verified_cli(Cli(lab, old_reader_dir), old_archive, original, FROZEN_SHA)
    old_docs = actor_documents(original)
    modern = lab.tmp/"upgrade-slot"
    upgrade = verified_cli(reader, old_archive, modern, FROZEN_SHA)
    new_docs = actor_documents(modern)
    check(upgrade == original_receipt, "early seed resume changed")
    for hero in old_docs.values():
        if "creature" in hero:
            check(not ({"spent", "burned"} & hero["creature"].keys()), "frozen fixture shape changed")
            hero["creature"].update(spent=[], burned=False)
    check(old_docs == new_docs, "upgrade changed more than the two creature fields")
    # Use the candidate reader against the upgraded DB, then export a native M8.1 archive.
    def cli(*args, expected=0):
        return reader(args[0], "--db", str(modern/"state.sqlite"), *args[1:], expected=expected)
    step, request = run_turn(cli, "early-m81-continue", "hero", dict(op="advance", seconds=30))
    path = lab.tmp/"converted.zip"
    receipt = cli("export", str(path))
    restored = lab.tmp/"converted-slot"
    verified_cli(reader, path, restored, receipt["sha256"])
    rerun, _ = run_turn(Cli(lab, restored), "unused", "hero", {}, previous=request)
    check(receipt["build"] == BUILD and rerun["retry"] and rerun["receipt"] == step["receipt"],
          "early upgrade retry/continuation")
    check(sha(old_archive.read_bytes()) == FROZEN_SHA, "frozen archive changed")
    lab.emit("issue #17", "original and M8.1 readers, two-field upgrade, continuation, native re-export and retry",
             original=original_receipt, converted=receipt)

    prior_archive = lab.src/"checkpoint/Caldris-6.0-master-M7.2-staging.zip"
    prior_receipt = json.loads(prior_archive.with_suffix(".receipt.json").read_text())
    slot = lab.tmp/"m72-slot"
    prior = verified_cli(reader, prior_archive, slot, prior_receipt["sha256"])
    check(Cli(lab, slot)("verify") == prior["resume"], "M7.2 reader control")
    lab.emit("M7.2 control", "M8.1 reader opens staging; original reader validates", receipt=prior)

    if merewick is None:
        return
    check(sha(merewick.read_bytes()) == MEREWICK_SHA, "Merewick outer digest")
    alpha = lab.tmp/"merewick"
    with ZipFile(merewick) as z:
        z.extractall(alpha)
    seed = alpha/"seed.zip"
    start = lab.tmp/"merewick-start"
    old = Cli(lab, alpha/"reader")
    alpha_receipt = json.loads((alpha/"seed.receipt.json").read_text())
    verified_cli(old, seed, start, alpha_receipt["sha256"])
    stock = Cli(lab, start)
    action = dict(op="character_check", actor="pg.rowan", attribute="INT", skill="Investigation", modifier=0,
                  dc=10, stakes="Synthetic migration control", public=True)
    run_turn(stock, "merewick-export-check", "pg.rowan", action)
    run_turn(stock, "merewick-export-clock", "pg.rowan", dict(op="advance", seconds=1))
    save = lab.tmp/"merewick-progress.zip"
    receipt = stock("export", str(save))
    alpha_modern = lab.tmp/"merewick-new-slot"
    up = verified_cli(reader, save, alpha_modern, receipt["sha256"])
    check(up["resume"] == receipt["resume"] and actor_documents(start) == actor_documents(alpha_modern),
          "Merewick identity, revision, clock or character state changed")
    check(any(d.get("gear") for d in actor_documents(alpha_modern).values()), "empty inventory control")
    def alpha_cli(*args, expected=0):
        return reader(args[0], "--db", str(alpha_modern/"state.sqlite"), *args[1:], expected=expected)
    continued, _ = run_turn(alpha_cli, "merewick-m81-check", "pg.rowan", action)
    check(continued["session"]["revision"] == receipt["resume"]["revision"]+1, "Merewick continuation")
    check(sha(merewick.read_bytes()) == MEREWICK_SHA and sha(save.read_bytes()) == receipt["sha256"],
          "Merewick archive or save changed")
    lab.emit("Merewick migration", "original exported save preserved; all actor documents and resume match",
             source=receipt, restored=up, continuation=continued["session"])


def native_actions():
    from fixture import HARM
    lore = dict(op="character_check", actor="hero", attribute="INT", skill="Lore", modifier=0, dc=12,
                stakes="Identify and interpret the directly examined inscribed natural stone", public=True)
    lore["trait_scopes"] = [
        dict(source=ANCESTRY, purpose="identify_natural_stone_or_ore_by_examination"),
        dict(source=PERK, purpose="directly examined remains, inscriptions or records"),
    ]
    armor = dict(op="trauma", actor="courier", target="hero", reason="Controlled cold component",
                 category="traumatic", public=True, harm=dict(HARM, lethal=False),
                 components=[dict(type="cold", count=0, sides=4, flat=8, armor=False, traits=[])])
    attack = dict(op="attack", actor="hero", target="skeletal", reason="Controlled bound weapon hit",
                  weapon=DAGGER, weapon_lot=DAGGER["id"], skill="Bladed Weapons", attribute="STR",
                  modifier=25, advantage=False, disadvantage=False, public=True,
                  harm=dict(HARM, wound="structural", lethal=False))
    project = dict(op="start_project", actor="hero", project="bench-job", recipe={"id":"fixture.recipe","version":1},
                   station="fixture.equipment", quality="standard", batch=2, public=True)
    return dict(lore=lore, armor=armor, attack=attack, project=project)


def native_package(lab, archive, digest, merewick):
    from host_fixture import Cli, SECRET
    check(sha(archive.read_bytes()) == digest, "outer archive digest")
    packet = lab.tmp/"opened"
    with ZipFile(archive) as kit:
        check(kit.testzip() is None, "bad kit ZIP")
        kit.extractall(packet)
    source = json.loads((packet/"SOURCE.json").read_text())
    check(source["engine"] == PIN, "wrong engine pin")
    reader_path = packet/"reader"
    native = packet/SEED
    receipt = json.loads(native.with_suffix(".receipt.json").read_text())
    reader = Cli(lab, reader_path)
    with ZipFile(native) as snapshot:
        manifest = json.loads(snapshot.read("manifest.json"))
        check(receipt["runtime"] == manifest["runtime"] and manifest["schema"] == 8, "native layout/fingerprint")
        for name in set(manifest["digests"])-{"state.sqlite", "resume.json"}:
            check((reader_path/name).read_bytes() == snapshot.read(name) == (lab.src/name).read_bytes(),
                  "reader mismatch: "+name)
    wrong = subprocess.run([sys.executable, "-B", "caldris.py", "verify-restore", str(native),
                            str(lab.tmp/"wrong"), "0"*64], cwd=reader_path, capture_output=True, text=True, timeout=30)
    check(wrong.returncode == 1 and "trusted digest" in wrong.stderr and not (lab.tmp/"wrong").exists(),
          "wrong digest accepted")

    slot = lab.tmp/"native-slot"
    verified = verified_cli(reader, native, slot, receipt["sha256"])
    cli = Cli(lab, slot)
    check(verified["runtime"] == receipt["runtime"] and cli("verify") == receipt["resume"], "restore drift")
    check(actor_documents(slot)["hero"]["ancestry_selection"]["package"] == ANCESTRY["id"], "missing ancestry")
    for panel in ("sheet", "inventory", "journal", "spellbook"):
        view = cli("view", encode(dict(view=panel, viewer="hero")))
        check(SECRET not in encode(view) and "m6_source" not in encode(view), "player projection leak")

    actions = json.loads((packet/"DM-REQUESTS.json").read_text())
    rejected, _ = run_turn(cli, "player-claim", "hero", actions["lore"], expected=1)
    check(rejected["rejected"] == "invalid" and "DM adjudication" in rejected["error"], "untrusted claim")
    control, _ = run_turn(cli, "lore-control", "hero", dict(actions["lore"], trait_scopes=[]), dm=True)
    mixed, _ = run_turn(cli, "lore-scoped", "hero", actions["lore"], dm=True)
    bonus = lambda result: result["receipt"]["outcomes"][0]["bonus"]
    check(bonus(mixed)-bonus(control) == 4, "perk and ancestry did not both apply")
    rejected, _ = run_turn(cli, "wrong-skill", "hero", dict(actions["lore"], skill="Smithing"), dm=True, expected=1)
    check("scope does not cover" in rejected["error"], "ineligible scope accepted")

    cold, _ = run_turn(cli, "bound-armor", "hero", actions["armor"], dm=True)
    check(cold["receipt"]["outcomes"][0]["damage"] == 4, "bound cold resistance")
    run_turn(cli, "start-work", "hero", actions["project"])
    work, request = run_turn(cli, "interrupted-work", "hero",
                            dict(op="work_project", actor="hero", project="bench-job", seconds=120, public=True))
    partial = work["receipt"]["outcomes"][0]
    check(partial["worked"] == 60 and work["next"]["required"] == "settle_pending", "clock barrier")
    saved = lab.tmp/"interrupted.zip"
    progress = cli("export", str(saved))
    transfer = lab.tmp/"transfer"
    verified_cli(reader, saved, transfer, progress["sha256"])
    cli = Cli(lab, transfer)
    retry, _ = run_turn(cli, "unused", "hero", {}, previous=request)
    check(retry["retry"] and retry["receipt"] == work["receipt"], "work receipt changed on restore")
    for task in retry["next"]["pending"]:
        guard = cli("look", '{"viewer":"hero"}')["context"]["guard"]
        run_turn(cli, "settle-"+task["id"], "hero", dict(op="settle_pending", id=task["id"], guard=guard,
                 basis="Synthetic inspection", effect=dict(feature="notice", value="posted")), dm=True)
    post, _ = run_turn(cli, "restored-scope", "hero", actions["lore"], dm=True)
    check(bonus(post) == bonus(mixed), "ancestry and perk changed after restore")
    run_turn(cli, "to-landing", "hero", dict(op="travel", actor="hero", route="ab", mode="walk"), dm=True)
    invalid, _ = run_turn(cli, "invalid-injury", "hero", dict(actions["attack"], harm=dict(
                          actions["attack"]["harm"], wound="acute")), expected=1)
    check("biological" in invalid["error"], "illegal anatomy not rejected")
    for i in range(6):
        trial, _ = run_turn(cli, f"bound-hit-{i}", "hero", actions["attack"])
        if trial["receipt"]["outcomes"][0]["hit"]:
            break
    check(trial["receipt"]["outcomes"][0]["hit"], "no legal hit observed in six attempts")
    cli("verify")
    lab.emit("exact host package", "matched reader bytes, safe player views, mixed +4, bound defense and attack, clock/retry",
             sha256=digest, native_seed=receipt, work=partial, mixed_bonus=bonus(mixed), control_bonus=bonus(control),
             bound_attack=trial["receipt"]["outcomes"][0], python=platform.python_version(),
             sqlite=sqlite3.sqlite_version)
    historical(lab, reader, packet, merewick)
    check(sha(archive.read_bytes()) == digest, "kit bytes changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("build","verify"))
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--digest")
    parser.add_argument("--merewick", type=Path)
    args = parser.parse_args()
    args.engine, args.out = args.engine.resolve(), args.out.resolve()
    check(git(args.engine,"rev-parse","HEAD") == PIN and not git(args.engine,"status","--porcelain"), "clean exact engine required")
    sys.path[:0] = [str(args.engine), str(args.engine/"tests")]
    args.out.mkdir(parents=True)
    args.seed = 907
    args.commit = PIN
    with TemporaryDirectory(dir=args.out) as scratch:
        lab = Lab(args, Path(scratch), "m81", 0)
        if args.operation == "verify":
            native_package(lab, args.archive.resolve(), args.digest, args.merewick)
            return
        receipt = create(lab)
        native = lab.out/SEED
        archive = args.out/PACK
        with ZipFile(archive, "x", ZIP_DEFLATED) as kit, ZipFile(native) as snap:
            for name in ("START-HERE.md", "DM-PROTOCOL.md"):
                kit.write(DOCS/name, name)
            kit.write(native, SEED)
            kit.write(native.with_suffix(".receipt.json"), native.with_suffix(".receipt.json").name)
            kit.write(lab.out/"PLAYER-SHEET.txt", "PLAYER-SHEET.txt")
            frozen = args.engine/"tests/fixtures/m80-qa-host-seed.zip"
            check(sha(frozen.read_bytes()) == FROZEN_SHA, "frozen host seed hash")
            kit.write(frozen, "reference/M8.0-early-seed.zip")
            kit.write(frozen.with_suffix(".receipt.json"), "reference/M8.0-early-seed.receipt.json")
            kit.writestr("DM-REQUESTS.json", encode(native_actions()))
            for name in snap.namelist():
                if name not in ("state.sqlite", "resume.json", "manifest.json"):
                    kit.writestr("reader/"+name, snap.read(name))
            pins = {str(p.relative_to(args.engine)):sha(p.read_bytes())
                    for p in sorted((args.engine/"catalogues").rglob("*")) if p.is_file()}
            kit.writestr("SOURCE.json", encode(dict(engine=PIN, qa_directive=QA_PIN, build=receipt["build"],
                                                   runtime=receipt["runtime"], inner_sha256=receipt["sha256"], pins=pins)))
        digest = sha(archive.read_bytes())
        (args.out/(PACK+".sha256")).write_text(f"{digest}  {PACK}\n")
        (args.out/"receipt.json").write_text(json.dumps(dict(engine=PIN, archive=PACK, sha256=digest,
                                                           bytes=archive.stat().st_size, seed=receipt), indent=2)+"\n")


if __name__ == "__main__":
    main()
