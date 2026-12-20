"""Build or verify the issue #18 inherited-encounter kit (M8.2 corrected verification candidate).

Inputs: two schema 8 archives built by the ORIGINAL M8.1 reader from the trusted seed of the frozen M8.1 perk-tranche
kit (28d1ae7a…, seed 057a7600…) through real guarded host turns (tests/m82_inherited.py, shipped as
construct/m82_inherited.py): an active encounter guard, and a managed battle inside an encounter. No database is
edited by hand. The original limited-use kit (56c18e37…) and its evidence are untouched.

verify runs, with the bundled M8.2 reader only, every closure path of #18: the guard closed by the encounter op; the
battle ended without encounter_continues; and a battle continued, restarted, saved mid-encounter and then explicitly
closed. Immediately after each close: verify, export, verified re-restore, exact retry of the closing request; then
the next new encounter's native defeat history and Relentless Assault eligibility. Dice are declared faces; CLI calls
name --db. With --m81-kit it also rebuilds both inputs from the M8.1 kit and checks they restore to the same state."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ARTIFACT = "Caldris-M82-Migration-Fix.zip"
PATHS = ("active", "battle")
DOC = Path(__file__).with_name("KIT-START-HERE.md")
NONRUNTIME = {"manifest.json", "resume.json", "state.sqlite"}
# The harm terms of the synthetic cut (tests/test_m3.py HARM), declared, not inferred.
HARM = dict(dr=0, penetration=0, susceptibility="ordinary", wound="acute", lethal=True, injury_dc=15, binary="threshold")
M81_KIT_SHA = "28d1ae7a5ede69326b7244f858b1d5236457f3b72471c037ca53addf0457e9db"

# Run inside a fresh interpreter with only the bundled M8.2 reader on its path.
DRIVE = r'''
import json, sys
args = json.loads(sys.argv[1])
sys.path.insert(0, args["reader"])
from engine import characters as c, encounter as e, equipment as eq, host, kernel, limited, portable
class Faces:
    def __init__(self, faces): self.faces = iter(faces)
    def randint(self, lo, hi):
        value = next(self.faces); assert lo <= value <= hi; return value
def REF(key): return dict(id=key, version=1)
ATTACK = dict(op="attack", actor="hero", target="courier", reason="Synthetic cut",
              weapon=REF("weapon.greatsword"), skill="Bladed Weapons", attribute="STR", modifier=0,
              advantage=False, disadvantage=False, harm=args["harm"], public=True,
              relentless=dict(reason="A hostile raider presses the attack"))
STRIKE = [19, 6, 6] + [20] * 6
db = kernel.connect(args["db"])
log = []
def serial(): return list(limited.serial(db))
def turn(action, faces=(), adjudicate=False, key=None):
    guard = host.look(db, {"viewer": "hero"})["context"]["guard"]
    q = dict(id=key or "kit-%d" % kernel.state(db)["revision"], guard=guard, viewer="hero", actions=[action],
             adjudicate=adjudicate)
    return q, host.turn(db, q, Faces(list(faces)))
def ok(action, faces=(), **kw):
    q, out = turn(action, faces, **kw)
    assert out["committed"], out
    log.append(dict(op=action["op"], revision=kernel.state(db)["revision"], serial=serial()))
    return q, out
def holder():
    """FIXTURE PLACEMENT through the native save validator (labelled): hero holds the Relentless chain and a
    greatsword; the courier is weakened so one hit is a genuine defeat. No limited-use record is written."""
    courier = c.load(db, "courier"); courier["resources"]["hp"] = 5; e.save(db, "courier", courier)
    hero = c.load(db, "hero")
    if REF("perk.str.relentless_assault") in hero["perks"]: return
    hero["stats"]["STR"] = 5; hero["xp"] = 250 * 30 * 29
    hero["perks"] += [REF("perk.str.heavy_hitter"), REF("perk.str.relentless_assault")]
    hero["gear"] = [g for g in hero["gear"] if g.get("location") != "both"] + [dict(entry=REF("weapon.greatsword"), location="both", count=1)]
    hero["carried_g"] = eq.mass(db, hero); e.save(db, "hero", hero)
def refused_relentless():
    q, out = turn(ATTACK, STRIKE, adjudicate=True)
    assert (out["committed"], out.get("error")) == (False, "this encounter's defeat history predates M8.2"), out
    log.append(dict(op="attack+relentless", refused=out["error"], serial=serial()))
CLOSE = dict(op="end_battle", actor="hero", resolution="truce", reason="Synthetic truce", public=True)
START = dict(op="start_battle", actors=["hero", "courier"], public=True)
result = dict(restored=serial(), schema=db.execute("PRAGMA user_version").fetchone()[0])
if args["phase"] == "probe":
    pass
elif args["phase"] == "close":
    path = args["path"]
    if path == "active":
        ok(dict(op="encounter", actor="hero", active=True))           # re-declaration: no reset
        assert serial() == [1, 0, 0]
        holder(); ok(START, [20, 1]); refused_relentless()
        ok(dict(CLOSE, encounter_continues=True)); assert serial()[2] == 0
        last, done = ok(dict(op="encounter", actor="hero", active=False))
    elif path == "battle":
        holder(); refused_relentless()
        last, done = ok(CLOSE)
    elif path == "continued-1":
        holder(); ok(dict(CLOSE, encounter_continues=True)); ok(START, [20, 1])
        assert serial() == [1, 2, 0]; refused_relentless()
        result.update(log=log); print(json.dumps(result)); raise SystemExit(0)   # saved mid-encounter by the CLI
    elif path == "continued-2":
        refused_relentless()                                           # restore is no reset
        ok(dict(CLOSE, encounter_continues=True)); assert serial()[2] == 0
        last, done = ok(dict(op="encounter", actor="hero", active=False))
    assert serial()[2] == 1
    assert db.execute("SELECT count(*) FROM perk_use WHERE scope IN ('encounter','turn','round')").fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM defeat").fetchone()[0] == 0
    result.update(log=log, last=last, receipt=done["receipt"], closed=serial())
else:
    before = kernel.state(db)["revision"]
    retry = host.turn(db, args["last"], Faces([]))
    assert retry["committed"] and retry["retry"] and retry["receipt"] == args["receipt"], retry
    assert kernel.state(db)["revision"] == before
    ok(dict(op="encounter", actor="hero", active=True))
    encounter = serial()[0]; assert serial()[2] == 1
    holder(); ok(START, [20, 1]); battle = serial()[1]
    ok(dict(op="spend_resource", actor="hero", pool="sp", amount=6, reason="Synthetic exertion"))
    sp = c.load(db, "hero")["resources"]["sp"]
    _, out = ok(ATTACK, STRIKE, adjudicate=True)
    assert out["receipt"]["outcomes"][0]["relentless"]["recovered_sp"] == 3
    assert c.load(db, "hero")["resources"]["sp"] == sp + 3
    assert [tuple(r) for r in db.execute("SELECT encounter,actor FROM defeat")] == [(encounter, "courier")]
    assert [tuple(r) for r in db.execute("SELECT actor,perk,scope,scope_id FROM perk_use")] == \
        [("hero", "perk.str.relentless_assault", "round", "B%d:R1" % battle)]
    result.update(log=log, exact_retry=True, next_encounter=dict(serial=serial(), defeat=[encounter, "courier"],
                  relentless_recovered_sp=3))
db.close()
print(json.dumps(result))
'''


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def cli(reader, cwd, *args, db=None, expected=0):
    prefix = ["--db", str(db)] if db else []
    done = subprocess.run([sys.executable, "-B", str(reader / "caldris.py"), *prefix, *args], cwd=cwd,
                          capture_output=True, text=True, timeout=120)
    body = json.loads(done.stdout or done.stderr)
    require(done.returncode == expected, json.dumps(body))
    return body


def drive(reader, cwd, **args):
    done = subprocess.run([sys.executable, "-I", "-B", "-c", DRIVE, json.dumps(dict(reader=str(reader), **args))],
                          cwd=cwd, capture_output=True, text=True, timeout=300)
    require(done.returncode == 0, done.stderr or done.stdout)
    return json.loads(done.stdout)


def snapshot(reader, cwd, archive, receipt, slot):
    """The restored state an input stands for (exports are not byte-deterministic: save id and archive times)."""
    restored = cli(reader, cwd, "verify-restore", str(archive), str(slot), receipt["sha256"])
    look = cli(reader, cwd, "look", '{"viewer":"hero"}', db=slot / "state.sqlite")
    return dict(build=restored["build"], revision=look["session"]["revision"],
                serial=drive(reader, cwd, db=str(slot / "state.sqlite"), phase="probe", harm=HARM)["restored"])


def build(runtime, pin, out):
    sys.path.insert(0, str(runtime / "tests"))
    import m82_inherited as m
    with TemporaryDirectory(dir=out) as folder:
        temp = Path(folder)
        made = {p: m.inherited(p, temp / p) for p in PATHS}
        from engine import kernel, portable
        portable.verified_restore(made["active"][0], temp / "probe", made["active"][1])
        db = kernel.connect(temp / "probe/state.sqlite")
        receipt = portable.export(db, temp / "probe.zip")
        db.close()
        meta = dict(engine=pin, build=receipt["build"], runtime=receipt["runtime"], m81_kit_sha256=m.KIT_SHA,
                    m81_seed_sha256=m.SEED_SHA, inputs={})
        with ZipFile(out / ARTIFACT, "x", ZIP_DEFLATED) as kit, ZipFile(temp / "probe.zip") as native:
            kit.write(DOC, "START-HERE.md")
            kit.write(runtime / "tests/m82_inherited.py", "construct/m82_inherited.py")
            for p, (archive, built) in made.items():
                require(built["build"] == "6.0-master-M8.1", "inputs come from the M8.1 reader")
                kit.write(archive, f"inputs/inherited-{p}.zip")
                kit.writestr(f"inputs/inherited-{p}.receipt.json", json.dumps(built, indent=2, sort_keys=True) + "\n")
                meta["inputs"][p] = dict(sha256=built["sha256"], build=built["build"], runtime=built["runtime"],
                                         revision=built["resume"]["revision"], steps=m.PATHS[p])
            for key in native.namelist():
                if key not in NONRUNTIME:
                    data = native.read(key)
                    require((runtime / key).read_bytes() == data, "reader differs at " + key)
                    kit.writestr("reader/" + key, data)
            kit.writestr("SOURCE.json", json.dumps(meta, indent=2, sort_keys=True) + "\n")
        digest = sha(out / ARTIFACT)
        (out / (ARTIFACT + ".sha256")).write_text(f"{digest}  {ARTIFACT}\n")
        (out / "receipt.json").write_text(json.dumps(dict(archive=ARTIFACT, sha256=digest, **meta), indent=2, sort_keys=True) + "\n")


def verify(runtime, pin, archive, digest, out, m81_kit=None):
    require(sha(archive) == digest, "wrong migration-fix kit digest")
    with TemporaryDirectory(dir=out) as folder:
        temp = Path(folder)
        with ZipFile(archive) as packet:
            require(packet.testzip() is None, "invalid ZIP")
            packet.extractall(temp)            # the separately supplied digest pins these bytes
        source = json.loads((temp / "SOURCE.json").read_text())
        require(source["engine"] == pin, "wrong runtime commit")
        reader = temp / "reader"
        for name in (p.relative_to(reader).as_posix() for p in reader.rglob("*") if p.is_file()):
            require((reader / name).read_bytes() == (runtime / name).read_bytes(), "reader drift: " + name)
        harm = HARM
        results = dict(sha256=digest, python=sys.version.split()[0], runtime=source["runtime"], paths={})
        for name, base in (("active", "active"), ("battle", "battle"), ("continued", "battle")):
            work = temp / name
            work.mkdir()
            receipt = json.loads((temp / f"inputs/inherited-{base}.receipt.json").read_text())
            require(receipt["build"] == "6.0-master-M8.1", "input build")
            restored = cli(reader, work, "verify-restore", str(temp / f"inputs/inherited-{base}.zip"), str(work / "s1"), receipt["sha256"])
            require((restored["build"], restored["schema"]) == ("6.0-master-M8.1", 8), "the input is an M8.1 schema 8 save")
            state = work / "s1/state.sqlite"
            cli(reader, work, "verify", db=state)                     # an ongoing inherited encounter is valid
            row = dict(input=dict(build=receipt["build"], schema=restored["schema"], revision=receipt["resume"]["revision"]))
            require(drive(reader, work, db=str(state), phase="probe", harm=harm)["schema"] == 9, "restore upgrades to schema 9")
            row["restored_schema"] = 9
            if name == "continued":
                first = drive(reader, work, db=str(state), phase="close", path="continued-1", harm=harm)
                mid = cli(reader, work, "export", str(work / "mid.zip"), db=state)
                cli(reader, work, "verify-restore", str(work / "mid.zip"), str(work / "s1b"), mid["sha256"])
                state = work / "s1b/state.sqlite"
                closed = drive(reader, work, db=str(state), phase="close", path="continued-2", harm=harm)
                closed["log"] = first["log"] + [dict(op="export+verified restore", serial=closed["restored"])] + closed["log"]
                closed["restored"] = first["restored"]
            else:
                closed = drive(reader, work, db=str(state), phase="close", path=name, harm=harm)
            cli(reader, work, "verify", db=state)                     # immediately after the close
            saved = cli(reader, work, "export", str(work / "closed.zip"), db=state)
            cli(reader, work, "verify-restore", str(work / "closed.zip"), str(work / "s2"), saved["sha256"])
            after = drive(reader, work, db=str(work / "s2/state.sqlite"), phase="next", last=closed["last"],
                          receipt=closed["receipt"], harm=harm)
            require(after["restored"] == closed["closed"], "re-restore changed the scope state")
            cli(reader, work, "verify", db=work / "s2/state.sqlite")
            cli(reader, work, "export", str(work / "next.zip"), db=work / "s2/state.sqlite")
            row.update(restored_serial=closed["restored"], steps=closed["log"], closed_serial=closed["closed"],
                       verify_after_close="ok", export_after_close="ok", re_restore_serial=after["restored"],
                       exact_retry=after["exact_retry"], next_encounter=after["next_encounter"],
                       next_steps=after["log"])
            results["paths"][name] = row
        if m81_kit:
            require(sha(m81_kit) == M81_KIT_SHA, "wrong M8.1 perk-tranche kit digest")
            sys.path.insert(0, str(temp / "construct"))
            import m82_inherited as m
            results["rebuilt"] = {}
            for p in PATHS:
                archive_p, built = m.inherited(p, temp / "rebuild" / p, kit=m81_kit)
                shipped = json.loads((temp / f"inputs/inherited-{p}.receipt.json").read_text())
                a = snapshot(reader, temp, temp / f"inputs/inherited-{p}.zip", shipped, temp / "rebuild" / f"ship-{p}")
                b = snapshot(reader, temp, archive_p, built, temp / "rebuild" / f"new-{p}")
                require(a == b, f"rebuilt {p} input differs: {a} vs {b}")
                results["rebuilt"][p] = a
        require(sha(archive) == digest, "kit changed during verification")
        (out / "verified.json").write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=("build", "verify"))
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--digest")
    parser.add_argument("--m81-kit", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    runtime = a.engine.resolve()
    require(subprocess.check_output(["git", "-C", runtime, "rev-parse", "HEAD"], text=True).strip() == a.pin, "wrong candidate checkout")
    require(not subprocess.check_output(["git", "-C", runtime, "status", "--porcelain"], text=True), "candidate checkout must be clean")
    sys.path.insert(0, str(runtime))
    out = a.out.resolve()
    out.mkdir(parents=True)
    if a.mode == "build":
        build(runtime, a.pin, out)
    else:
        verify(runtime, a.pin, a.archive.resolve(), a.digest, out, a.m81_kit.resolve() if a.m81_kit else None)


if __name__ == "__main__":
    main()
