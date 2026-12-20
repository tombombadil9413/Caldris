"""Build and package the verified controlled alpha A0.1 kit: seed, exact M8 reader, console and guides; then smoke-test it."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import io
import json
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED
import build
from engine import portable

HERE=Path(__file__).resolve().parent
NAME="Caldris-Controlled-Alpha-A0.1"
FILES=("seed.zip","seed.receipt.json","creation.json","rowan.json")
GUIDES=("pg.py","START-HERE.md","QUICKSTART.md","INIT-PROMPT.md","COMMANDS.md","DM-PROTOCOL.md","DM-HANDOFF.md","ROWAN.md",
        "AVAILABILITY.md","availability.json","new-character.json")


def bootstrap(archive,expected,target):
    """The trusted bootstrap from START-HERE.md, standard library only: digest first, then extract."""
    data=Path(archive).read_bytes()
    assert hashlib.sha256(data).hexdigest()==expected
    with ZipFile(io.BytesIO(data)) as z:
        assert all(not n.startswith(("/","\\")) and ".." not in n.split("/") for n in z.namelist())
        z.extractall(target)
    for line in (Path(target)/"SHA256SUMS").read_text().splitlines():
        digest,name=line.split("  ",1)
        assert hashlib.sha256((Path(target)/name).read_bytes()).hexdigest()==digest,name


def package(out,existing=None):
    import availability
    assert not availability.main(check=True),"regenerate availability.py output first"
    out.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        src=existing or root/"source"
        if not existing:
            build.build(src)
        receipt=json.loads((src/"seed.receipt.json").read_text())
        proof=json.loads((src/"creation.json").read_text())
        assert portable.sha((src/"seed.zip").read_bytes())==receipt["sha256"]==proof["sha256"]
        seed=portable.verified_restore(src/"seed.zip",root/"verified",receipt)
        assert seed["build"]==portable.BUILD and not seed["legacy"]
        data={k:(src/k).read_bytes() for k in FILES}
        data.update({k:(HERE/k).read_bytes() for k in GUIDES})
        with ZipFile(src/"seed.zip") as z:
            manifest=json.loads(z.read("manifest.json"))
            for name in z.namelist():
                if name in ("manifest.json","resume.json","state.sqlite"):
                    continue
                if name.startswith(("engine/","dm/")) or name=="caldris.py":
                    assert z.read(name)==(build.ROOT/name).read_bytes(),name
                data["reader/"+name]=z.read(name)
        # The kit's reader is exactly the runtime the seed fingerprints.
        reader={k[7:]:portable.sha(v) for k,v in data.items() if k.startswith("reader/")}
        assert portable.fingerprint(reader)==manifest["runtime"]==receipt["runtime"]
        data["SHA256SUMS"]="".join(f"{portable.sha(data[k])}  {k}\n" for k in sorted(data)).encode()
        archive=out/(NAME+".zip")
        with ZipFile(archive,"x",compression=ZIP_DEFLATED) as z:
            for name,body in data.items():
                z.writestr(name,body)
        digest=portable.sha(archive.read_bytes())
        kit=root/"kit"
        bootstrap(archive,digest,kit)

        def run(*args,ok=True):
            p=subprocess.run([sys.executable,"-B","pg.py",*map(str,args)],cwd=kit,capture_output=True,text=True)
            assert (p.returncode==0)==ok,(args,p.stdout[-400:],p.stderr[-400:])
            return p.stdout if "--text" in args else json.loads(p.stdout or p.stderr)
        start=run("start")
        assert start["verified"]["verified"]=="trusted-digest" and start["session"]==receipt["resume"]
        assert start["next"]["required"] is None and run("sheet")==json.loads(data["rowan.json"])
        assert run("--text","show","map").strip()=="Place: The Bent Reed"
        # The engine's own map view, through the bundled native CLI, gives the same text and no SVG yet.
        native=[sys.executable,"-B","run/caldris.py","--db","run/state.sqlite"]
        q=json.dumps(dict(view="map",viewer="pg.rowan",args=dict(layer="pg.map",items=["pg.inn","pg.square","pg.r-square-inn"])))
        assert subprocess.check_output(native+["--text","view",q],cwd=kit,text=True).strip()=="Place: The Bent Reed"
        assert json.loads(subprocess.check_output(native+["view",q],cwd=kit,text=True))["data"]["svg"] is None
        bought=run("turn","sale",start["stamp"],"buy","1","3")
        assert bought["committed"] and bought["player"]["copper"]==start["player"]["copper"]-3 and bought["context"]["guard"]
        stale=run("turn","late",start["stamp"],"wait","5",ok=False)
        assert stale["rejected"]=="stale" and stale["readjudicate"] and stale["context"]
        saved=run("save","progress.zip")
        run("--slot","bad","restore","progress.zip","0"*64,ok=False)
        restored=run("--slot","continued","restore","progress.zip",saved["sha256"])
        assert restored["player"]==bought["player"] and restored["session"]==saved["resume"]
        again=run("--slot","continued","turn","sale",start["stamp"],"buy","1","3")
        assert again["committed"] and again["retry"] and again["receipt"]==bought["receipt"]
        archive.with_suffix(".sha256.txt").write_text(f"{digest}  {archive.name}\n")
        return dict(archive=archive.name,sha256=digest,archive_bytes=archive.stat().st_size,entries=len(data),
                    seed_sha256=receipt["sha256"],seed_resume=receipt["resume"],runtime=manifest["runtime"],
                    build=manifest["build"],python=sys.version.split()[0],
                    checks=["outer digest before extraction","member digests","reader fingerprint equals seed",
                            "verified seed restore","sheet equals rowan.json","map text (console and native CLI, no SVG yet)","one-call turn",
                            "stale rejection with fresh context","wrong save digest refused",
                            "verified restore in new slot","exact retry after restore returns original receipt"])


if __name__=="__main__":
    print(json.dumps(package(Path(sys.argv[1]).resolve(),Path(sys.argv[2]) if len(sys.argv)>2 else None),indent=2))
