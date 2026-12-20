"""Build or package a verified disposable seed, including its exact reader and DM console."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED
import build
from engine import portable

HERE=Path(__file__).resolve().parent
NAME="Caldris-Proving-Grounds-PG-0.2"
FILES=("seed.zip","seed.receipt.json","creation.json","rowan.json")
GUIDES=("pg.py","INIT-PROMPT.md","COMMANDS.md","DM-HANDOFF.md","ROWAN.md","START-HERE.md")


def package(out,existing=None):
    out.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        src=existing or root/"source"
        if not existing:
            build.build(src)
        receipt=json.loads((src/"seed.receipt.json").read_text())
        proof=json.loads((src/"creation.json").read_text())
        assert portable.sha((src/"seed.zip").read_bytes())==receipt["sha256"]==proof["sha256"]
        portable.restore(src/"seed.zip",root/"verified")
        data={k:(src/k).read_bytes() for k in FILES}
        data.update({k:(HERE/k).read_bytes() for k in GUIDES})
        with ZipFile(src/"seed.zip") as z:
            for name in z.namelist():
                if name in ("manifest.json","resume.json","state.sqlite"):
                    continue
                if name.startswith("engine/") or name=="caldris.py":
                    assert z.read(name)==(build.ROOT/name).read_bytes(),name
                data["reader/"+name]=z.read(name)
        data["SHA256SUMS"]="".join(f"{portable.sha(data[k])}  {k}\n" for k in sorted(data)).encode()
        archive=out/(NAME+".zip")
        with ZipFile(archive,"x",compression=ZIP_DEFLATED) as z:
            for name,body in data.items():
                z.writestr(name,body)
        fresh=root/"kit"
        with ZipFile(archive) as z:
            assert z.testzip() is None
            z.extractall(fresh)
        for line in (fresh/"SHA256SUMS").read_text().splitlines():
            digest,name=line.split("  ",1)
            assert portable.sha((fresh/name).read_bytes())==digest
        def run(*args):
            return json.loads(subprocess.check_output([sys.executable,"-B","pg.py",*args],cwd=fresh))
        start=run("start")
        assert run("sheet")==json.loads(data["rowan.json"])
        assert run("verify")==receipt["resume"]
        bought=run("turn","sale",start["stamp"],"buy","1","3")
        assert bought["player"]["copper"]==4755
        run("save","progress.zip")
        restored=run("--slot","continued","restore","progress.zip")
        assert restored["player"]==bought["player"]
        assert run("--slot","continued","turn","sale",start["stamp"],"buy","1","3")["replayed"]
        digest=portable.sha(archive.read_bytes())
        archive.with_suffix(".sha256.txt").write_text(f"{digest}  {archive.name}\n")
        return dict(archive=archive.name,sha256=digest,seed_sha256=receipt["sha256"],entries=len(data),
                    archive_bytes=archive.stat().st_size,verified=True,verified_sheet=True,
                    fresh_restore=True,committed_trade=True,retry_after_restore=True)


if __name__=="__main__":
    print(json.dumps(package(Path(sys.argv[1]).resolve(),Path(sys.argv[2]) if len(sys.argv)>2 else None),indent=2))
