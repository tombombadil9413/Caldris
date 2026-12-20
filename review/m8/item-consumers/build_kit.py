"""Build a portable item-consumer fixture from the frozen M8.1 Alder Relay seed."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


BASE_SHA = "bddccf069b6ba7004a63df8d2f9a7f4019c709be7f0c024a459c6c8fc31e5048"
ARTIFACT = "Caldris-M81-Item-Consumers.zip"
SEED = "M81-item-seed.zip"
DOC = Path(__file__).with_name("KIT-START-HERE.md")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True)+"\n")


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def ref(key):
    return dict(id=key, version=1)


def build(runtime, pin, base, out):
    from engine import bindings, characters, encounter, equipment, kernel, portable, views

    with TemporaryDirectory(dir=out) as folder:
        temp = Path(folder)
        require(sha(base) == BASE_SHA, "wrong frozen M8.1 fixture digest")
        with ZipFile(base) as prior:
            seed = temp/"base.zip"
            seed.write_bytes(prior.read("M81-synthetic-seed.zip"))
            info = json.loads(prior.read("M81-synthetic-seed.receipt.json"))
        restored = temp/"original"
        portable.verified_restore(seed, restored, info)
        with closing(kernel.connect(restored/"state.sqlite")) as db:
            for bearer, item, slot, binding in (
                    ("hero","item.work_tunic","torso","enchant.steady_heart"),
                    ("courier","item.work_gloves","gloves","enchant.deflection_band"),
                    ("keeper","item.travel_cloak","shoulders","enchant.ward_of_the_last_breath")):
                actor = characters.load(db, bearer)
                lot = dict(lot="item-consumer-"+bearer, entry=ref(item), count=1, location=slot, enchants=[ref(binding)])
                if binding != "enchant.steady_heart":
                    lot["energy"] = {binding: bindings.new_state(db)}
                actor["gear"].append(lot)
                actor["carried_g"] = equipment.mass(db, actor)
                encounter.save(db, bearer, actor)
            place = characters.load(db,"hero")["place"]
            revision = kernel.state(db)["revision"]
            kernel.transact(db, dict(id="item-kit-wight", expected_revision=revision, actions=[
                dict(op="spawn_creature", actor="item-wight", creature=ref("creature.wight"), place=place,
                     name="Synthetic wight")]), dm=True)
            projection = views.view(db,dict(view="sheet",viewer="hero"))["text"]
            seed = temp/SEED
            receipt = portable.export(db, seed)
        archive = out/ARTIFACT
        meta = dict(engine=pin, base_fixture_sha256=BASE_SHA, seed=receipt)
        with ZipFile(archive,"x",ZIP_DEFLATED) as outer, ZipFile(seed) as inner:
            outer.write(DOC,"START-HERE.md")
            outer.write(seed,SEED)
            outer.write(seed.with_suffix(".receipt.json"),seed.with_suffix(".receipt.json").name)
            outer.writestr("PLAYER-SHEET.txt", projection+"\n")
            outer.writestr("SOURCE.json",json.dumps(meta,sort_keys=True))
            for key in inner.namelist():
                if key not in {"manifest.json","resume.json","state.sqlite"}:
                    data = inner.read(key)
                    require((runtime/key).read_bytes() == data, "reader differs at "+key)
                    outer.writestr("reader/"+key,data)
        digest = sha(archive)
        (out/(ARTIFACT+".sha256")).write_text(f"{digest}  {ARTIFACT}\n")
        write(out/"receipt.json",dict(archive=ARTIFACT,sha256=digest,**meta))


def run_cli(directory,*args,expected=0):
    result = subprocess.run([sys.executable,"-B",str(directory/"caldris.py"),*args], cwd=directory,
                            capture_output=True,text=True,timeout=30)
    require(result.returncode == expected, result.stderr or result.stdout)
    return json.loads(result.stdout or result.stderr)


def verify(runtime, pin, archive, digest, out):
    require(sha(archive) == digest, "wrong item kit digest")
    with TemporaryDirectory(dir=out) as folder:
        temp = Path(folder)
        with ZipFile(archive) as packet:
            require(packet.testzip() is None,"invalid ZIP")
            packet.extractall(temp)  # The separately supplied digest pins these bytes.
        source = json.loads((temp/"SOURCE.json").read_text())
        require(source["engine"] == pin,"wrong runtime commit")
        reader = temp/"reader"
        seed = temp/SEED
        with ZipFile(seed) as native:
            for name in native.namelist():
                if name not in {"manifest.json","resume.json","state.sqlite"}:
                    require(native.read(name) == (reader/name).read_bytes() == (runtime/name).read_bytes(),
                            "reader drift: "+name)
        slot = temp/"native-slot"
        receipt = run_cli(reader,"verify-restore",str(seed),str(slot),source["seed"]["sha256"])
        require(receipt["runtime"] == source["seed"]["runtime"],"fingerprint drift")

        def check_player():
            text = run_cli(slot,"view",'{"viewer":"hero","view":"sheet"}')["text"]
            require("Dwarf" in text and "QA_PRIVATE_COUNTERSIGN" not in text,"player view")
        check_player()

        def turn(key, action, dm=False, previous=None, expected=0):
            look = run_cli(slot,"look",'{"viewer":"hero"}')
            q = previous or dict(id=key,guard=look["context"]["guard"],viewer="hero",
                                 actions=[action],adjudicate=dm)
            return run_cli(slot,"turn",json.dumps(q),expected=expected),q

        for i in range(8):
            now = run_cli(slot,"status")["seconds"]
            if now == 86400:
                break
            wait,_ = turn(f"charge-{i}",dict(op="advance",seconds=86400-now))
            for task in wait["next"].get("pending",[]):
                guard = run_cli(slot,"look",'{"viewer":"hero"}')["context"]["guard"]
                turn(f"pending-{i}-{task['id']}",dict(op="settle_pending",id=task["id"],guard=guard,
                    basis="Synthetic relay inspection",effect=dict(feature="notice",value="posted")),dm=True)
        require(run_cli(slot,"status")["seconds"] == 86400,"charge interval did not complete")
        turn("encounter",dict(op="encounter",actor="hero",active=True))
        fear = dict(op="creature_ability",actor="item-wight",target="hero",ability="fear",distance_m=5,visible=True,
                    reason="Synthetic fear",public=True)
        ordinary,_ = turn("unclaimed",fear,dm=True)
        claim = dict(source=ref("enchant.steady_heart"),purpose="resist_supernatural_fear",lot="item-consumer-hero")
        untrusted,_ = turn("untrusted",dict(fear,resistance=dict(trait_scopes=[claim])),expected=1)
        require("DM adjudication required" in untrusted["error"],"untrusted fear claim")
        scoped,_ = turn("claimed",dict(fear,resistance=dict(trait_scopes=[claim])),dm=True)
        def outcome(response):
            return response["receipt"]["outcomes"][0]
        baseline = next(r for r in outcome(ordinary)["rolls"] if r["reason"]=="Resist fear")
        fortified = next(r for r in outcome(scoped)["rolls"] if r["reason"]=="Resist fear")
        require(fortified["modifier"]-baseline["modifier"] == 2,"trusted fear bonus")
        harm = dict(dr=0,penetration=0,susceptibility="ordinary",wound="acute",lethal=True,
                    injury_dc=14,binary="threshold")
        attack = dict(op="attack",actor="hero",target="courier",reason="Synthetic controlled attack",weapon=None,
                      skill="Unarmed",attribute="STR",modifier=0,advantage=False,disadvantage=False,
                      harm=dict(harm,lethal=False),public=True,
                      reaction_item=dict(lot="item-consumer-courier",binding=ref("enchant.deflection_band")))
        strike,_ = turn("deflection",attack)
        require(outcome(strike)["reaction"]["defense"] == 2,"deflection did not resolve")
        trauma = dict(op="trauma",actor="courier",target="keeper",reason="Synthetic lethal injury",
                      category="traumatic",count=0,sides=6,flat=100,harm=harm,public=True)
        terminal,request = turn("ward",trauma,dm=True)
        assert_json = temp/"progress.zip"
        saved = run_cli(slot,"export",str(assert_json))
        slot = temp/"fresh-slot"
        run_cli(reader,"verify-restore",str(assert_json),str(slot),saved["sha256"])
        replay,_ = turn("unused",{},previous=request)
        require(replay["retry"] and replay["receipt"] == terminal["receipt"],"ward exact replay")
        require(sha(archive) == digest,"fixture changed during play")
        # Assert the saved life and charge on the exact portable snapshot using read-only DB access.
        import sqlite3
        with closing(sqlite3.connect((slot/"state.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
            keeper = json.loads(db.execute("select document from actor where id='keeper'").fetchone()[0])
            courier = json.loads(db.execute("select document from actor where id='courier'").fetchone()[0])
            ward = next(row for row in keeper["gear"] if row.get("lot")=="item-consumer-keeper")
            band = next(row for row in courier["gear"] if row.get("lot")=="item-consumer-courier")
            require(keeper["life"]=="stable" and keeper["resources"]["hp"]==0,"ward life state")
            require(not db.execute("select 1 from survival where actor='keeper'").fetchone(),"ward timer")
            require(ward["energy"]["enchant.ward_of_the_last_breath"]["charges"]==0,"ward charge")
            require(band["energy"]["enchant.deflection_band"]["charges"]==2,"deflection charge")
        check_player()
        for ident, creature in (("item-wolf", "wolf"), ("item-flame", "flame_elemental")):
            turn("spawn-"+ident,dict(op="spawn_creature",actor=ident,creature=ref("creature."+creature),
                                    place=ref("a"),name="Synthetic "+creature),dm=True)
        natural,_ = turn("natural-attack",dict(attack,actor="item-wolf"))
        require(outcome(natural)["reaction"]["defense"] == 2,"natural physical attack did not accept deflection")
        rejected,_ = turn("innate-magical-attack",dict(op="creature_ability",actor="item-flame",
            target="courier",ability="natural",distance_m=2,reason="Synthetic magical control",
            public=True,harm=harm,reaction_item=attack["reaction_item"]),dm=True,expected=1)
        require("not a physical attack" in rejected["error"],"innate magical attack accepted deflection")
        write(out/"verified.json",dict(sha256=digest, python=sys.version.split()[0],runtime=receipt["runtime"],
              fear_delta=fortified["modifier"]-baseline["modifier"],deflection=outcome(strike)["reaction"],
              ward_life=keeper["life"],ward_hp=keeper["resources"]["hp"],ward_charges=0,exact_retry=True,natural_deflection=2,innate_magical_refused=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("build","verify"))
    parser.add_argument("--engine",type=Path,required=True)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--digest")
    parser.add_argument("--out",type=Path,required=True)
    a = parser.parse_args()
    runtime = a.engine.resolve()
    require(subprocess.check_output(["git","-C",runtime,"rev-parse","HEAD"],text=True).strip()==a.pin,
            "wrong candidate checkout")
    require(not subprocess.check_output(["git","-C",runtime,"status","--porcelain"],text=True),
            "candidate checkout must be clean")
    sys.path.insert(0,str(runtime))
    out = a.out.resolve()
    out.mkdir(parents=True)
    if a.mode == "build":
        build(runtime,a.pin,a.archive.resolve(),out)
    else:
        verify(runtime,a.pin,a.archive.resolve(),a.digest,out)


if __name__ == "__main__":
    main()
