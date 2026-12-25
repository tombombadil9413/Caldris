"""Build a fresh paused M6.1 checkpoint from the pinned M6 archive. Never overwrite output."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
from time import perf_counter
import json
import subprocess
import sys
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import kernel, characters, portable

ROOT = kernel.ROOT


def checkpoint(destination):
    source = ROOT/"checkpoint/Caldris-6.0-master-M6-staging.zip"
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    assert digest == "79f4e5621ad6c9a392535cf635c31786c07da981cc88a0a16ca8411ec5cf2bb0"
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        portable.restore(source,p/"prior")
        old = p/"prior/state.sqlite"
        before = old.read_bytes()
        db = kernel.connect(old,7)
        original = set(map(tuple,db.execute("SELECT * FROM content")))
        resume = kernel.state(db)
        db.close()
        assert len(original)==1426
        start=perf_counter()
        migration = characters.migrate(old,p/"new",7)
        migration_ms=1000*(perf_counter()-start)
        assert old.read_bytes()==before
        db = kernel.connect(p/"new")
        start=perf_counter()
        receipt = portable.export(db,destination)
        db.close()
        export_ms=1000*(perf_counter()-start)
        start=perf_counter()
        portable.restore(destination,p/"fresh")
        restore_ms=1000*(perf_counter()-start)
        bundled = json.loads(subprocess.check_output([sys.executable,"caldris.py","verify"],cwd=p/"fresh"))
        db = kernel.connect(p/"fresh/state.sqlite")
        assert resume == bundled == portable.validate(db)
        assert resume["mode"]=="staging" and resume["revision"]==resume["seconds"]==0
        counts = {name:db.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
                  for name in ("actor","creator_draft","scheduled","edition","canon","arc","journal","transaction_log","occurrence","pending","journey","persona")}
        assert not any(counts.values())
        counts.update({name:db.execute(f"SELECT count(*) FROM {name}").fetchone()[0] for name in ("head","content")})
        assert counts["head"]==1420 and counts["content"]==1426
        assert original == set(map(tuple,db.execute("SELECT * FROM content")))
        try:
            kernel.transact(db,dict(id="blocked",expected_revision=0,actions=[dict(op="advance",seconds=1)]))
        except ValueError as exc:
            assert "staging is paused" in str(exc)
        else:
            raise AssertionError("staging accepted gameplay")
        assert kernel.state(db)==resume
        db.close()
        return dict(m6_sha256=digest,migration=migration,source_unchanged=True,unchanged_rows=len(original),
                    migration_ms=migration_ms,verified_export_ms=export_ms,restore_ms=restore_ms,counts=counts,bundled_verify=bundled,gameplay_refused=True,receipt=receipt)


if __name__=="__main__":
    print(json.dumps(checkpoint(Path(sys.argv[1])),indent=2))
