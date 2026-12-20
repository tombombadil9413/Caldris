"""Build or verify the M8.2 limited-use fixture from the committed M8.1 perk-tranche kit seed.

No new world, alpha or campaign: the base is the native Alder Relay seed inside the published perk-tranche kit,
pinned by its SHA-256. Every perk is bought through the native purchase path; every CLI call names --db.
build also runs the base kit's own M8.1 reader against the new seed and records its explicit refusal."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

BASE_SHA = "28d1ae7a5ede69326b7244f858b1d5236457f3b72471c037ca53addf0457e9db"   # Caldris-M81-Perk-Tranche.zip
ARTIFACT = "Caldris-M82-Limited-Use.zip"
SEED = "M82-limited-seed.zip"
DOC = Path(__file__).with_name("KIT-START-HERE.md")
NONRUNTIME = {"manifest.json", "resume.json", "state.sqlite"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def ref(key):
    return dict(id=key, version=1)


def run(reader, cwd, *args, db=None):
    prefix = ["--db", str(db)] if db else []
    done = subprocess.run([sys.executable, "-B", str(reader/"caldris.py"), *prefix, *args], cwd=cwd,
                          capture_output=True, text=True, timeout=60)
    return done.returncode, json.loads(done.stdout or done.stderr)


def build(runtime, pin, base, out):
    from engine import kernel, portable, views
    require(sha(base) == BASE_SHA, "wrong M8.1 perk-tranche kit digest")
    with TemporaryDirectory(dir=out) as folder:
        temp = Path(folder)
        with ZipFile(base) as prior:
            (temp/"base.zip").write_bytes(prior.read("M81-perk-seed.zip"))
            info = json.loads(prior.read("M81-perk-seed.receipt.json"))
            prior.extractall(temp/"m81", [n for n in prior.namelist() if n.startswith("reader/")])
        # The M8.1 seed restores under M8.2, is upgraded to schema 9 with an empty use history, and is exported
        # unchanged in play state: no perk, encounter or use is preinstalled.
        portable.verified_restore(temp/"base.zip", temp/"original", info)
        with closing(kernel.connect(temp/"original/state.sqlite")) as db:
            projection = views.view(db, dict(view="sheet", viewer="hero"))["text"]
            receipt = portable.export(db, temp/SEED)
        seed = temp/SEED
        # The M8.1 reader refuses the M8.2 archive and the schema 9 file explicitly.
        old = temp/"m81/reader"
        code, archive = run(old, temp, "verify-restore", str(seed), str(temp/"old-slot"), receipt["sha256"])
        require(code == 1 and "incompatible version" in archive["error"], "the M8.1 reader must refuse the archive")
        code, file = run(old, temp, "verify", db=temp/"original/state.sqlite")
        require(code == 1 and "incompatible foundation database" in file["error"], "the M8.1 reader must refuse schema 9")
        refusal = dict(reader="M8.1 perk-tranche kit reader (994719b)", archive=archive["error"], schema9_file=file["error"])
        meta = dict(engine=pin, base_kit_sha256=BASE_SHA, seed=receipt, old_reader=refusal)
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
    require(sha(archive) == digest, "wrong limited-use kit digest")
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
            code, body = run(reader, temp, *args, db=db)
            require(code == expected, json.dumps(body))
            return body

        slot = temp/"limited-slot"
        restored = cli("verify-restore", str(seed), str(slot), source["seed"]["sha256"])
        require(restored["runtime"] == source["seed"]["runtime"] and restored["build"] == "6.0-master-M8.2", "build drift")
        state = slot/"state.sqlite"

        def turn(key, action, dm=False, expected=0, previous=None):
            guard = cli("look", '{"viewer":"hero"}', db=state)["context"]["guard"]
            q = previous or dict(id=key, guard=guard, viewer="hero", actions=[action], adjudicate=dm)
            return cli("turn", json.dumps(q), db=state, expected=expected), q

        def outcome(response):
            return response["receipt"]["outcomes"][0]

        wind = dict(op="use_perk", actor="hero", perk=ref("perk.vit.second_wind"), public=True)
        results = {}
        # 1. Legal purchases; Quick Draw unlocks Precision Strike (locked in M8.1).
        for i, perk in enumerate(("perk.vit.second_wind", "perk.agi.quick_draw", "perk.agi.precision_strike")):
            turn(f"buy-{i}", dict(op="buy_perk", actor="hero", entry=ref(perk)))
        # 2. No encounter, no encounter scope: refused, nothing changes.
        refused, _ = turn("wind-outside", wind, expected=1)
        require("no current encounter scope" in refused["error"], "outside an encounter")
        # 3. A genuine encounter: Second Wind once, then refused.
        turn("begin", dict(op="encounter", actor="hero", active=True))
        turn("tire", dict(op="spend_resource", actor="hero", pool="sp", amount=4, reason="Synthetic exertion"))
        first, request = turn("wind-1", wind)
        results["second_wind"] = outcome(first)
        require(outcome(first)["recovered_sp"] == 4, "Second Wind recovery")
        again, _ = turn("wind-2", wind, expected=1)
        require("already used this encounter" in again["error"], "second use")
        sheet = cli("view", '{"view":"sheet","viewer":"hero"}', db=state)["data"]["limited_uses"]
        require({"perk": ref("perk.vit.second_wind"), "scope": "encounter", "state": "spent"} in sheet, "sheet use state")
        # 4. Save mid-scope, verified restore in a fresh slot: still spent; the exact request replays its receipt.
        saved = cli("export", str(temp/"mid.zip"), db=state)
        slot = temp/"fresh-slot"
        cli("verify-restore", str(temp/"mid.zip"), str(slot), saved["sha256"])
        state = slot/"state.sqlite"
        replay, _ = turn("unused", {}, previous=request)
        require(replay["retry"] and replay["receipt"] == first["receipt"], "exact replay")
        again, _ = turn("wind-3", wind, expected=1)
        require("already used this encounter" in again["error"], "restore is no reset")
        # 5. Ending the encounter ends its uses; a new encounter has a new identity.
        turn("end", dict(op="encounter", actor="hero", active=False))
        turn("begin-2", dict(op="encounter", actor="hero", active=True))
        turn("tire-2", dict(op="spend_resource", actor="hero", pool="sp", amount=2, reason="Synthetic exertion"))
        fresh, _ = turn("wind-4", wind)
        require(outcome(fresh)["recovered_sp"] == 4, "new encounter")
        cli("verify", db=state)
        require(sha(archive) == digest, "fixture changed during play")
        results.update(sha256=digest, python=sys.version.split()[0], runtime=restored["runtime"], exact_retry=True,
                       old_reader=source["old_reader"])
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
