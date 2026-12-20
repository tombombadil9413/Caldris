"""Build and exercise the Alder Relay synthetic A0.1 candidate with native readers."""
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


QA_PIN = "80fdd4e395f8949eb10f8380de5ff07ccb64b172"
NAME = "Caldris-A0.1-Alder-Relay-Candidate.zip"
STARTERS = ("hero", "trailhand")


def build(args):
    # Reuse the independently pinned M8 QA fixture without writing to its checkout.
    from fixture import doc, ref
    from host_fixture import Cli, SECRET, seed, smoke
    from run import Lab, check, encode, sha
    from engine import characters, commerce, host, kernel, portable, scope, views

    def listing(db, viewer):
        return {view: views.view(db, dict(view=view, viewer=viewer))["data"]
                for view in ("sheet", "inventory", "spellbook", "journal", "finances")}

    def terms(stock):
        return dict(actor="hero", buyer="hero", seller="keeper", lines=[
            dict(lot="fixture.material", new_lot="relay-delivery", count=1, offer=stock)])

    with TemporaryDirectory(dir=args.out) as scratch:
        lab = Lab(args, Path(scratch), "candidate", 0)
        base = seed(lab)
        old_path = lab.out/"M8-synthetic-seed.zip"
        old_slot = lab.tmp/"fixture-original"
        portable.verified_restore(old_path, old_slot, base)
        path = lab.out/"Alder-Relay-seed.zip"

        with closing(kernel.connect(old_slot/"state.sqlite")) as db:
            def apply(key, action, viewer="hero", dm=False):
                result = host.turn(db, dict(id=key, guard=scope.guard(db), viewer=viewer,
                                           adjudicate=dm, actions=[action]))
                check(result["committed"], str(result.get("error")))
                return result["receipt"]["outcomes"][0]

            optional = doc(aptitude="Unkindled", affinities=[], spells=[], perks=[],
                           skill_ranks={"Smithing": 1, "Bladed Weapons": 1})
            optional["profile"]["name"] = "Mara Flint"
            apply("alpha-edit", dict(op="edit_draft", actor="trailhand", changes=optional))
            check(characters.draft_view(db, "trailhand")["confirmable"], "illegal Unkindled draft")
            apply("alpha-confirm", dict(op="confirm_draft", actor="trailhand", confirm=True,
                                       draft_revision=kernel.state(db)["revision"]))
            apply("alpha-craft-known", dict(op="learn_recipe", actor="trailhand", recipe=ref("recipe"),
                                           source="Portable relay bench instruction", public=True), "trailhand")
            apply("alpha-relay-offer", dict(op="open_offer", id="relay-stock", merchant="keeper",
                                          entry=ref("material"), side="ask", quality="standard", channel="retail",
                                          availability=100, conditions=100, modifier=100, limit=dict(count=3),
                                          reason="Finite synthetic relay inventory"), dm=True)
            info = portable.export(db, path)
            projections = {viewer: listing(db, viewer) for viewer in STARTERS}
            check(SECRET not in encode(projections), "private fact in STARTERS")
            check(characters.load(db, "trailhand")["resources"]["mp"] is None, "Unkindled MP")
            ledger = dict(
                player_starts={viewer: {name: characters.load(db, viewer)[name] for name in
                                       ("aptitude", "ancestry", "origin", "spells", "perks", "recipes")}
                               for viewer in STARTERS},
                market=commerce.market_quote(db, terms("relay-stock"))["settled_copper"],
                gear=[row["entry"] for row in projections["hero"]["inventory"]["lots"]],
                creatures=["creature.wolf@1", "creature.skeleton@1"],
                facility="fixture.equipment portable bench",
                programme_limits=["Three seeded fixture spells for Ari", "No staged ancestry or enchantment effects",
                                  "No fixed-place workshop", "Creature special facets limited by pinned production runtime"],
            )

        packet = args.out/NAME
        with ZipFile(packet, "x", ZIP_DEFLATED) as kit, ZipFile(path) as native:
            docs = Path(__file__).parent
            for name in ("START-HERE.md", "DM-PROTOCOL.md", "AVAILABILITY.md"):
                kit.write(docs/name, name)
            kit.write(path, path.name)
            receipt = path.with_suffix(".receipt.json")
            kit.write(receipt, receipt.name)
            kit.writestr("PLAYER-SHEETS.json", encode(projections))
            kit.writestr("AVAILABILITY.json", encode(ledger))
            pins = {str(file.relative_to(args.engine)): sha(file.read_bytes())
                    for file in (args.engine/"catalogues").rglob("*") if file.is_file()}
            kit.writestr("SOURCE.json", encode(dict(engine=args.commit, qa=QA_PIN, runtime=info["runtime"],
                                                   native_sha256=info["sha256"], build=info["build"], pins=pins)))
            for name in native.namelist():
                if name not in {"state.sqlite", "manifest.json", "resume.json"}:
                    data = native.read(name)
                    check(data == (args.engine/name).read_bytes(), f"runtime drift: {name}")
                    kit.writestr("reader/"+name, data)

        digest = sha(packet.read_bytes())
        # Reuse the frozen host test against these exact kit bytes. Its seed basename stays historical.
        compatibility = lab.tmp/"smoke-input.zip"
        with ZipFile(packet) as kit, ZipFile(compatibility, "x", ZIP_DEFLATED) as adapter:
            for name in kit.namelist():
                if name.startswith("reader/") or name == path.name:
                    adapter.writestr("M8-synthetic-seed.zip" if name == path.name else name, kit.read(name))
        smoke(lab, compatibility, info)

        # New checks run against the actual distributed bytes and bundled reader.
        opened = lab.tmp/"alpha-kit"
        with ZipFile(packet) as kit:
            kit.extractall(opened)
        reader = Cli(lab, opened/"reader")
        native = opened/path.name
        wrong = subprocess.run([sys.executable, "-B", "caldris.py", "verify-restore", str(native),
                                str(lab.tmp/"bad"), "0"*64], cwd=opened/"reader",
                               capture_output=True, text=True, timeout=30)
        check(wrong.returncode == 1 and "digest" in (wrong.stdout+wrong.stderr).lower()
              and not (lab.tmp/"bad").exists(), "wrong digest accepted")
        verified = reader.restore(native, lab.tmp/"trade-slot", info["sha256"])
        check(verified["runtime"] == info["runtime"] and verified["resume"] == info["resume"], "restore drift")
        cli = Cli(lab, lab.tmp/"trade-slot")
        before = cli("verify")
        unauthorized, _ = cli.turn("no-authority", dict(op="open_offer", id="forged", merchant="keeper",
                               entry=ref("material"), side="ask", quality="standard", channel="retail",
                               availability=100, conditions=100, modifier=100, limit=dict(count=1),
                               reason="Negative control"), expected=1)
        check(not unauthorized["committed"] and cli("verify") == before, "unprivileged market authoring changed state")
        quote = cli("market-quote", encode(terms("relay-stock")))
        trade = dict(op="trade", public=True, **terms("relay-stock"), accepted_copper=quote["settled_copper"])
        result, request = cli.turn("relay-purchase", trade)
        check(result["committed"], "valid purchase rejected")
        replay, _ = cli.turn("ignored", prior=request)
        check(replay["retry"] and replay["receipt"] == result["receipt"], "purchase not idempotent")
        stale, _ = cli.turn("ignored", prior=dict(request, id="different-intent-old-guard"), expected=1)
        check(stale["rejected"] == "stale" and cli("verify")["revision"] == result["session"]["revision"],
              "stale intent changed state")
        lots = cli("view", encode(dict(viewer="hero", view="inventory")))["data"]["lots"]
        check(sum(row["count"] for row in lots if row["lot"] == "relay-delivery") == 1, "duplicate purchased unit")
        cli.turn("alpha-equip", dict(op="move_item", actor="hero", public=True, lot="weapon.dagger",
                                    location="right", count=1))
        from fixture import HARM
        attack = dict(op="attack", actor="hero", target="courier", public=True, reason="Synthetic practice",
                      weapon=dict(id="weapon.dagger", version=1), skill="Bladed Weapons", attribute="STR",
                      modifier=0, advantage=False, disadvantage=False, harm=dict(HARM, lethal=False))
        struck, _ = cli.turn("alpha-weapon-practice", attack)
        check(struck["committed"], "weapon practice failed")
        # Use the native story barrier when rest spans the inspection event.
        rest = dict(op="rest", actor="hero", seconds=28800, safe=True, injury_recovery_limit=0)
        rested, _ = cli.turn("alpha-rest-prefix", rest)
        check(rested["committed"], "rest prefix failed")
        for task in rested["next"].get("pending", []):
            guard = cli("look", '{"viewer":"hero"}')["context"]["guard"]
            settled, _ = cli.turn("alpha-settle-"+task["id"], dict(op="settle_pending", id=task["id"], guard=guard,
                basis="Synthetic alpha inspection", effect=dict(feature="notice", value="posted")), dm=True)
            check(settled["committed"], "story barrier could not settle")
        final, _ = cli.turn("alpha-rest-full", rest)
        check(final["committed"] and cli("verify")["seconds"] >= 28800, "full safe rest failed")
        check(sha(packet.read_bytes()) == digest, "distribution changed during verification")
        lab.emit("alpha extras", "wrong digest, unauthorized offer, purchase replay, weapon attack and rest",
                 price_c=quote["settled_copper"], sha256=digest, runtime=info["runtime"])
        (args.out/(NAME+".sha256")).write_text(f"{digest}  {NAME}\n")
        (args.out/"receipt.json").write_text(json.dumps(dict(archive=NAME, sha256=digest, seed=info,
            engine=args.commit, python=platform.python_version(), sqlite=sqlite3.sqlite_version,
            bytes=packet.stat().st_size, checks=dict(lab.counts)), indent=2)+"\n")
        print(args.out/"receipt.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--qa", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.engine, args.qa, args.out = (path.resolve() for path in (args.engine, args.qa, args.out))
    for path, expected in ((args.engine, args.commit), (args.qa, QA_PIN)):
        def git(*parts):
            return subprocess.check_output(["git", "-C", path, *parts], text=True).strip()
        if git("rev-parse", "HEAD") != expected or git("status", "--porcelain"):
            parser.error(f"clean exact checkout required for {path}")
    sys.path[:0] = [str(args.engine), str(args.engine/"tests"), str(args.qa/"qa/m9")]
    args.seed = 907
    args.out.mkdir(parents=True)
    build(args)


if __name__ == "__main__":
    main()
