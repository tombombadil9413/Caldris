"""Build or verify the M8.1 perk-tranche fixture from the committed M8.1 item-consumer kit seed.

No new world, alpha or campaign: the base is the native Alder Relay seed inside the published item-consumer kit,
pinned by its SHA-256. Every perk is bought through the native purchase path; every CLI call names --db."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

BASE_SHA = "2ef6943709d244d7d7e3024dd5f0ed0c9093d84f092e2a530d62858b36cc2c35"   # Caldris-M81-Item-Consumers.zip
ARTIFACT = "Caldris-M81-Perk-Tranche.zip"
SEED = "M81-perk-seed.zip"
DOC = Path(__file__).with_name("KIT-START-HERE.md")
NONRUNTIME = {"manifest.json", "resume.json", "state.sqlite"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def ref(key):
    return dict(id=key, version=1)


def build(runtime, pin, base, out):
    from engine import characters, encounter, equipment, kernel, portable, views
    require(sha(base) == BASE_SHA, "wrong M8.1 item-consumer kit digest")
    with TemporaryDirectory(dir=out) as folder:
        temp = Path(folder)
        with ZipFile(base) as prior:
            (temp/"base.zip").write_bytes(prior.read("M81-item-seed.zip"))
            info = json.loads(prior.read("M81-item-seed.receipt.json"))
        portable.verified_restore(temp/"base.zip", temp/"original", info)
        with closing(kernel.connect(temp/"original/state.sqlite")) as db:
            def act(key, action, dm=True):
                rev = kernel.state(db)["revision"]
                return kernel.transact(db, dict(id=key, expected_revision=rev, actions=[action]), dm=dm)["outcomes"][0]
            # Native advancement only: XP, then attribute points. The perks themselves are bought in verify.
            act("perk-kit-xp", dict(op="award_xp", actor="hero", amount=250*7*6, source="perk-kit-xp",
                                    reason="Synthetic advancement"))
            for attribute in ("AGI", "VIT"):
                act("perk-kit-"+attribute, dict(op="raise_attribute", actor="hero", attribute=attribute, points=3))
            hero = characters.load(db, "hero")
            bow = ref("weapon.shortbow")
            ammo = characters.record(db, bow, {"weapon"})["profile"]["ammunition_id"]
            hero["gear"] += [dict(lot="perk-kit-bow", entry=bow, location="carried", count=1),
                             dict(lot="perk-kit-arrows", entry=ref(ammo), location="pouch", count=6)]
            hero["carried_g"] = equipment.mass(db, hero)
            encounter.save(db, "hero", hero)
            # Native wardrobe moves: stow the dagger, then take the bow in both hands.
            act("perk-kit-stow", dict(op="move_item", actor="hero", lot="weapon.dagger", count=1, location="carried", public=True))
            act("perk-kit-ready", dict(op="move_item", actor="hero", lot="perk-kit-bow", count=1, location="both", public=True))
            projection = views.view(db, dict(view="sheet", viewer="hero"))["text"]
            receipt = portable.export(db, temp/SEED)
        seed = temp/SEED
        meta = dict(engine=pin, base_kit_sha256=BASE_SHA, seed=receipt)
        with ZipFile(out/ARTIFACT, "x", ZIP_DEFLATED) as outer, ZipFile(seed) as inner:
            outer.write(DOC, "START-HERE.md")
            outer.write(seed, SEED)
            outer.write(seed.with_suffix(".receipt.json"), seed.with_suffix(".receipt.json").name)
            outer.writestr("PLAYER-SHEET.txt", projection+"\n")
            outer.writestr("SOURCE.json", json.dumps(meta, sort_keys=True))
            for key in inner.namelist():
                if key not in NONRUNTIME:
                    data = inner.read(key)
                    require((runtime/key).read_bytes() == data, "reader differs at "+key)
                    outer.writestr("reader/"+key, data)
        digest = sha(out/ARTIFACT)
        (out/(ARTIFACT+".sha256")).write_text(f"{digest}  {ARTIFACT}\n")
        (out/"receipt.json").write_text(json.dumps(dict(archive=ARTIFACT, sha256=digest, **meta), indent=2, sort_keys=True)+"\n")


def verify(runtime, pin, archive, digest, out):
    require(sha(archive) == digest, "wrong perk kit digest")
    with TemporaryDirectory(dir=out) as folder:
        temp = Path(folder)
        with ZipFile(archive) as packet:
            require(packet.testzip() is None, "invalid ZIP")
            packet.extractall(temp)            # the separately supplied digest pins these bytes
        source = json.loads((temp/"SOURCE.json").read_text())
        require(source["engine"] == pin, "wrong runtime commit")
        reader, seed = temp/"reader", temp/SEED
        with ZipFile(seed) as native:
            for name in native.namelist():
                if name not in NONRUNTIME:
                    require(native.read(name) == (reader/name).read_bytes() == (runtime/name).read_bytes(), "reader drift: "+name)

        def cli(*args, db=None, expected=0):
            prefix = ["--db", str(db)] if db else []
            done = subprocess.run([sys.executable, "-B", str(reader/"caldris.py"), *prefix, *args], cwd=temp,
                                  capture_output=True, text=True, timeout=60)
            require(done.returncode == expected, done.stderr or done.stdout)
            return json.loads(done.stdout or done.stderr)

        slot = temp/"perk-slot"
        restored = cli("verify-restore", str(seed), str(slot), source["seed"]["sha256"])
        require(restored["runtime"] == source["seed"]["runtime"], "fingerprint drift")
        state = slot/"state.sqlite"

        def turn(key, action, dm=False, expected=0, previous=None):
            guard = cli("look", '{"viewer":"hero"}', db=state)["context"]["guard"]
            q = previous or dict(id=key, guard=guard, viewer="hero", actions=[action], adjudicate=dm)
            return cli("turn", json.dumps(q), db=state, expected=expected), q

        def buy(key, perk, expected=0):
            return turn(key, dict(op="buy_perk", actor="hero", entry=ref(perk)), expected=expected)[0]

        def outcome(response):
            return response["receipt"]["outcomes"][0]

        results = {}
        # 1. Purchase legality: natural minimum and locked prerequisite refusals, then legal purchases.
        require("natural prerequisite unmet" in buy("buy-heavy", "perk.str.heavy_hitter", 1)["error"], "STR 1 minimum")
        require("missing or circular perk prerequisite" in buy("buy-dual", "perk.agi.dual_weapon_expert", 1)["error"], "locked")
        shot = dict(op="attack", actor="hero", target="courier", reason="Synthetic covered shot", weapon=ref("weapon.shortbow"),
                    skill="Archery", attribute="AGI", modifier=0, advantage=False, disadvantage=False, distance_m=20,
                    cover="partial", public=True, harm=dict(dr=0, penetration=0, susceptibility="ordinary", wound="acute",
                                                             lethal=False, injury_dc=14, binary="threshold"))
        control, _ = turn("shot-control", shot)
        for i, perk in enumerate(("perk.vit.deep_reserves", "perk.vit.efficient_exertion", "perk.agi.marksmans_eye", "perk.agi.deadeye")):
            buy(f"buy-{i}", perk)
        # 2. Deadeye: partial cover's +2 Defense is removed on a ranged weapon attack (a deterministic DC, any face).
        covered, request = turn("shot-deadeye", shot)
        results["cover_dc"] = [outcome(control)["rolls"][0]["dc"], outcome(covered)["rolls"][0]["dc"]]
        require(results["cover_dc"][0] - results["cover_dc"][1] == 2, "deadeye cover reduction")
        # 3. Efficient Exertion: full SP after 300 s of safe rest. First clear the seed's 60 s relay milestone the
        # same way the item-consumer kit does, so the rest is not cut short by that scheduled barrier.
        for i in range(4):
            now = cli("status", db=state)["seconds"]
            if now >= 120:
                break
            wait, _ = turn(f"clear-{i}", dict(op="advance", seconds=120-now))
            for task in wait["next"].get("pending", []):
                guard = cli("look", '{"viewer":"hero"}', db=state)["context"]["guard"]
                turn(f"pending-{i}-{task['id']}", dict(op="settle_pending", id=task["id"], guard=guard,
                     basis="Synthetic relay inspection", effect=dict(feature="notice", value="posted")), dm=True)
        require(cli("status", db=state)["seconds"] == 120, "relay milestone not cleared")
        turn("tire", dict(op="spend_resource", actor="hero", pool="sp", amount=3, reason="Synthetic exertion"))
        turn("rest", dict(op="rest", actor="hero", seconds=300, safe=True))
        sheet = cli("sheet", "hero", db=state)
        results["sp_after_300s"] = [sheet["resources"]["sp"], sheet["maxima"]["sp"]]
        require(results["sp_after_300s"][0] == results["sp_after_300s"][1], "five-minute SP rest")
        # 4. Export, verified restore in a fresh slot, exact retry of the Deadeye shot.
        saved = cli("export", str(temp/"progress.zip"), db=state)
        slot = temp/"fresh-slot"
        cli("verify-restore", str(temp/"progress.zip"), str(slot), saved["sha256"])
        state = slot/"state.sqlite"
        replay, _ = turn("unused", {}, previous=request)
        require(replay["retry"] and replay["receipt"] == covered["receipt"], "exact replay")
        require(sha(archive) == digest, "fixture changed during play")
        results.update(sha256=digest, python=sys.version.split()[0], runtime=restored["runtime"], exact_retry=True)
        (out/"verified.json").write_text(json.dumps(results, indent=2, sort_keys=True)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("build", "verify"))
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--digest")
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    runtime = a.engine.resolve()
    require(subprocess.check_output(["git", "-C", runtime, "rev-parse", "HEAD"], text=True).strip() == a.pin, "wrong candidate checkout")
    require(not subprocess.check_output(["git", "-C", runtime, "status", "--porcelain"], text=True), "candidate checkout must be clean")
    sys.path.insert(0, str(runtime))
    out = a.out.resolve()
    out.mkdir(parents=True)
    (build if a.mode == "build" else verify)(runtime, a.pin, a.archive.resolve(), *(() if a.mode == "build" else (a.digest,)), out)


if __name__ == "__main__":
    main()
