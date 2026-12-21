"""Transcript comparisons only. Short forms are not executable requests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from turns import (ROOT,Fixture,Lab,MarketLab,FACT,HARM,encode,json,kernel,lab,
                   paths,perf_counter,portable,stats)
from engine import commerce,social


def comparison(name):
    with lab(MarketLab if name=="trade" else Lab) as f:
        _,long = paths(f,name)
        original = long[-1][1]
        short = json.loads(encode(original))
        action = short["actions"][0]
        fragments = {}
        if name in ("spell","modified","combat"):
            # Only if the exact reviewed harm terms have been confirmed and version-pinned.
            fragments["harm"] = HARM
        if name=="memory":
            action = action["memory"]["transmission"]
            fragments["source_fact"] = social.dm_context(f.db,dict(observer="witness",event="a"))["memory"]["fact"]
        if name=="trade":
            q = long[-2][1]
            assert commerce.market_quote(f.db,q)["settled_copper"]==action["accepted_copper"]
            fragments["lines"] = q["lines"]
        if fragments:
            for k,v in fragments.items():
                assert action.pop(k)==v
            action["basis"] = "0123456789abcdef0123456789abcdef"
        size = len(encode(short).encode())
        if fragments:
            del action["basis"]
            action.update(fragments)
        assert encode(short)==encode(original)
        return dict(full_commit_bytes=len(encode(original).encode()),short_commit_bytes=size,
                    referenced_fields=list(fragments),reconstructed_identical=True)


def checkpoint(db):
    exports,restores=[],[]
    with TemporaryDirectory() as tmp:
        for i in range(20):
            path = Path(tmp)/f"checkpoint{i}.zip"
            start = perf_counter()
            portable.export(db,path)
            written = perf_counter()
            portable.restore(path,Path(tmp)/f"resumed{i}")
            restored = perf_counter()
            exports.append((written-start)*1000)
            restores.append((restored-written)*1000)
        return dict(archive_bytes=path.stat().st_size,export_with_verification=stats(exports),
                    separate_restore=stats(restores))


if __name__=="__main__":
    results = {n:comparison(n) for n in ("check","walk","combat","modified","spell","memory","trade")}
    with lab() as f:
        small = checkpoint(f.db)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)/"copy"
        portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M6-staging.zip",folder)
        db = kernel.connect(folder/"state.sqlite")
        try:
            assert kernel.state(db)["mode"]=="staging"
            staging = checkpoint(db)
        finally:
            db.close()
    print(json.dumps(dict(transcripts=results,synthetic=small,inactive_staging=staging),indent=2))
