"""Atomic snapshot publication, internal consistency checks, fresh restore."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED
from .kernel import ROOT,connect,encode,state,require

BUILD="6.0-master-M8.6"
M85_BUILD="6.0-master-M8.5"
M84_BUILD="6.0-master-M8.4"
M83_BUILD="6.0-master-M8.3"
M82_BUILD="6.0-master-M8.2"
M81_BUILD="6.0-master-M8.1"
M80_BUILD="6.0-master-M8.0"
M72_BUILD="6.0-master-M7.2"
M71_BUILD="6.0-master-M7.1"
M70_BUILD="6.0-master-M7.0"
FINGERPRINTED=(M70_BUILD,M71_BUILD,M72_BUILD,M80_BUILD,M81_BUILD,M82_BUILD,M83_BUILD,M84_BUILD,M85_BUILD,BUILD)
M8_BUILDS=(M80_BUILD,M81_BUILD,M82_BUILD,M83_BUILD,M84_BUILD,M85_BUILD,BUILD)
M8_FILES={"engine/catalogue_map.py","engine/creatures.py"}
# M8.1 layout revision: the ancestry runtime. M8.0 archives keep their exact M8.0 layout.
M81_FILES={"engine/ancestry.py"}
# M8.2 schema 9: the limited-use lifecycle. M8.0/M8.1 (schema 8) archives keep their exact layouts and are upgraded.
M82_FILES={"engine/limited.py","engine/m82-schema.sql"}
# M8.3 schema 10: bounded persistent features (R-M8-03). M8.2 (schema 9) archives keep their exact layout and are upgraded.
M83_FILES={"engine/features.py","engine/m83-schema.sql"}
# Round two schema 11: pinned opposition basis, dispel attempts and the fixed-facility relations (one revision).
# M8.3 (schema 10) archives keep their exact layout and are upgraded.
M84_FILES={"engine/antimagic.py","engine/m84-schema.sql","engine/zones.py"}
# M8.5 layout revision (schema 11 unchanged): the finished catalogues' runtime. M8.4 archives keep their exact layout.
M85_FILES={"engine/techniques.py","engine/enchanting.py","engine/workings.py"}
# M8.6 layout revision (schema 11 unchanged): people and starting packages. M8.5 archives keep their exact layout.
M86_FILES={"engine/people.py"}
M61_BUILD="6.0-master-M6.1"
FINGERPRINT_VERSION=1
# Files added after M6.1. Older archives keep their original exact layout.
M7_FILES={"engine/host.py","engine/views.py","dm/PROTOCOL.md"}
M6_BUILD="6.0-master-M6.0"
M5_BUILD="6.0-master-M5.0"
M41_BUILD="6.0-master-M4.1"
M4_BUILD="6.0-master-M4.0"
PREVIOUS_BUILD="6.0-master-M3.1"


def sha(b): return hashlib.sha256(b).hexdigest()


def runtime_member(name):
    """Behavior-affecting members: code, SQL and shipped rule data. Not the save, resume or prose."""
    return name not in ("state.sqlite","resume.json","manifest.json") and not name.endswith(".md")


def fingerprint(digests):
    members=sorted([k,v] for k,v in digests.items() if runtime_member(k))
    return dict(version=FINGERPRINT_VERSION,sha256=sha(encode(dict(version=FINGERPRINT_VERSION,members=members)).encode()),
                members=len(members))


def validate(db,migrating=False):
    require(db.execute("pragma integrity_check").fetchone()[0]=="ok" and not db.execute("pragma foreign_key_check").fetchone(),"invalid database")
    s=state(db)
    n,last=db.execute("select count(*),coalesce(max(revision),0) from transaction_log").fetchone()
    require(s["revision"]==n==last,"transaction revision mismatch")
    if s["waiting"]:
        require(db.execute("select 1 from scheduled where id=? and decision=1 and resolved=0 and due=?",(s["waiting"],s["seconds"])).fetchone(),"invalid pending decision")
    if db.execute("pragma user_version").fetchone()[0]>=2:
        from .characters import validate_saved_characters
        validate_saved_characters(db)
        from .author import audit_content
        audit_content(db)
    if db.execute("pragma user_version").fetchone()[0]>=3:
        from .encounter import audit_world
        audit_world(db)
        from .professions import QUEUE_PREFIX,queue_id
        from .characters import load
        for row in db.execute("select id from scheduled where resolved=0 and id glob 'production/*'"):
            ident,key=json.loads(row[0][len(QUEUE_PREFIX):])
            require(row[0]==queue_id(ident,key) and load(db,ident).get("assigned_work",{}).get("project")==key,"orphan production event")
    if db.execute("pragma user_version").fetchone()[0]>=5:
        require(not db.execute("select 1 from settlement_remainder where typeof(microcopper)!='integer' or microcopper not between -500000 and 500000 or low_id>=high_id limit 1").fetchone(),"invalid commercial settlement")
    if db.execute("pragma user_version").fetchone()[0] >= 6:
        from . import accounts, commerce, social, liabilities, overload
        liabilities.audit(db)
        accounts.audit(db)
        commerce.audit(db)
        social.audit(db)
        overload.audit(db)
        if db.execute("pragma user_version").fetchone()[0] >= 7:
            accounts.audit_projections(db)
            from . import world
            world.audit(db,migrating)
    if db.execute("pragma user_version").fetchone()[0] >= 9:
        from . import limited
        limited.audit(db)
    if db.execute("pragma user_version").fetchone()[0] >= 10:
        from . import features
        features.audit(db)
    if db.execute("pragma user_version").fetchone()[0] >= 11:
        from . import antimagic, zones
        antimagic.audit(db)
        zones.audit(db)
        from . import professions
        professions.audit_captured_doses(db)   # QA-P2-02: paid provenance of every captured dose, across owners
    return s


def restore(src,destination,migrating=False):
    """Internal-consistency restore for controlled tooling. Ordinary resume uses verified_restore."""
    destination=Path(destination)
    require(not destination.exists(),"restore needs new directory")
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage=Path(tmp)/"restored"
        stage.mkdir()
        with ZipFile(src) as z:
            names=z.namelist()
            require(len(names)<100 and len(set(names))==len(names) and sum(i.file_size for i in z.infolist())<=256*1024**2,"invalid inventory")
            manifest=json.loads(z.read("manifest.json"))
            require((manifest["build"],manifest["schema"]) in ((PREVIOUS_BUILD,3),(M4_BUILD,4),(M41_BUILD,5),(M5_BUILD,6),(M6_BUILD,7),(M61_BUILD,8),(M70_BUILD,8),(M71_BUILD,8),(M72_BUILD,8),(M80_BUILD,8),(M81_BUILD,8),(M82_BUILD,9),(M83_BUILD,10),(M84_BUILD,11),(M85_BUILD,11),(BUILD,11)),"incompatible version")
            require(all(not n.startswith(("/","\\")) and ".." not in n.split("/") and "\\" not in n for n in names),"invalid member path")
            require(set(manifest["digests"])==set(names)-{"manifest.json"},"manifest inventory mismatch")
            required={"DECISIONS.md","M3-REVIEW.md","state.sqlite","resume.json","caldris.py","README.md","M2-REVIEW.md","engine/schema.sql","engine/encounter.py","engine/spells.py","engine/catalogue_pins.py","engine/perk_review.py","engine/combat-schema.sql","engine/character-schema.sql","engine/characters.py","engine/kernel.py","engine/portable.py","engine/author.py","engine/resolution.py","engine/geography.py","engine/__init__.py"}
            if manifest["schema"] >= 8:
                required.update({"engine/m61-schema.sql","engine/timeline.py","engine/scope.py"})
            if manifest["build"] in FINGERPRINTED:
                required.update(M7_FILES)
                if manifest["build"] in M8_BUILDS:
                    required.update(M8_FILES)
                if manifest["build"] in (M81_BUILD,M82_BUILD,M83_BUILD,M84_BUILD,M85_BUILD,BUILD):
                    required.update(M81_FILES)
                if manifest["build"] in (M82_BUILD,M83_BUILD,M84_BUILD,M85_BUILD,BUILD):
                    required.update(M82_FILES)
                if manifest["build"] in (M83_BUILD,M84_BUILD,M85_BUILD,BUILD):
                    required.update(M83_FILES)
                if manifest["build"] in (M84_BUILD,M85_BUILD,BUILD):
                    required.update(M84_FILES)
                if manifest["build"] in (M85_BUILD,BUILD):
                    required.update(M85_FILES)
                if manifest["build"]==BUILD:
                    required.update(M86_FILES)
                require(manifest.get("runtime")==fingerprint(manifest["digests"]),"runtime fingerprint mismatch")
            else:
                require("runtime" not in manifest,"unexpected runtime field in legacy manifest")
            if manifest["schema"] >= 7:
                required.update({"catalogues/m6-pins.json","engine/m6-schema.sql","engine/world.py","engine/atlas.py","engine/stories.py"})
            if manifest["schema"] >= 6:
                required.update({"engine/accounts.py", "engine/liabilities.py", "engine/overload.py", "engine/bindings.py", "catalogues/reference-prices-v2.json", "engine/social.py", "engine/m5-schema.sql", "M5-REVIEW.md"})
            if manifest["schema"] >= 5: required.update({"CATALOGUE-INTEGRATION.md","engine/quantities.py","engine/catalogue_integration.py","engine/settlement-schema.sql","engine/commerce.py"})
            if manifest["schema"]>=4: required.update({"engine/equipment.py","engine/professions.py","engine/adjudication.py","engine/m4-schema.sql","M4-REVIEW.md"})
            require(set(manifest["digests"])==required,"unexpected bundle layout")
            for name,digest in manifest["digests"].items():
                data=z.read(name)
                require(sha(data)==digest,"file checksum mismatch")
                f=stage/name
                f.parent.mkdir(exist_ok=True)
                f.write_bytes(data)
        db=connect(stage/"state.sqlite",manifest["schema"])
        try:
            if manifest["build"]==M80_BUILD:
                from .creatures import upgrade_m80
                upgrade_m80(db)   # issue #17: early M8.0 creature records, fail closed where ambiguous
            if manifest["schema"] in (8,9,10) and manifest["build"] in FINGERPRINTED:
                validate(db,migrating)   # the exact older state first, then each upgrade in order
                if manifest["schema"]==8:
                    from .limited import upgrade
                    upgrade(db)   # schema 9 (M8.2)
                    validate(db,migrating)
                if manifest["schema"]<=9:
                    from .features import upgrade as features_upgrade
                    features_upgrade(db)   # schema 10 (M8.3)
                    validate(db,migrating)
                from .antimagic import upgrade as antimagic_upgrade
                antimagic_upgrade(db)   # schema 11 (round two)
            s=validate(db,migrating)
            require(s==json.loads((stage/"resume.json").read_text()),"resume mismatch")
            require(manifest["save_uid"]==s["save_uid"] and manifest["revision"]==s["revision"],"save identity mismatch")
            if manifest["schema"]>=8:
                db.execute("UPDATE session_info SET epoch=hex(randomblob(16))")
        finally: db.close()
        os.rename(stage,destination)
    return manifest


def export(db,path):
    path=Path(path)
    receipt=path.with_suffix(".receipt.json")
    require(not path.exists() and not receipt.exists(),"export path already used")
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        temp=Path(tmp)
        snap=sqlite3.connect(temp/"state.sqlite")
        try: db.backup(snap);snap.row_factory=sqlite3.Row;s=validate(snap)
        finally: snap.close()
        files={p.relative_to(ROOT).as_posix():p.read_bytes() for p in (ROOT/"engine").glob("*.py")}
        for name in ("dm/PROTOCOL.md","README.md","DECISIONS.md","M2-REVIEW.md","caldris.py","engine/schema.sql","engine/character-schema.sql","engine/combat-schema.sql","engine/m4-schema.sql","M3-REVIEW.md","M4-REVIEW.md","engine/settlement-schema.sql","CATALOGUE-INTEGRATION.md","engine/m5-schema.sql","catalogues/reference-prices-v2.json","M5-REVIEW.md","catalogues/m6-pins.json","engine/m6-schema.sql","engine/m61-schema.sql","engine/m82-schema.sql","engine/m83-schema.sql","engine/m84-schema.sql"): files[name]=(ROOT/name).read_bytes()
        files.update({"state.sqlite":(temp/"state.sqlite").read_bytes(),"resume.json":encode(s).encode()})
        digests={k:sha(v) for k,v in files.items()}
        manifest={"build":BUILD,"schema":11,"save_uid":s["save_uid"],"revision":s["revision"],"digests":digests,"runtime":fingerprint(digests)}
        with ZipFile(temp/"save.zip","x",ZIP_DEFLATED) as z:
            for k,v in files.items(): z.writestr(k,v)
            z.writestr("manifest.json",encode(manifest))
        restore(temp/"save.zip",temp/"verified")
        info={"build":BUILD,"file":path.name,"sha256":sha((temp/"save.zip").read_bytes()),"resume":s,"runtime":manifest["runtime"]}
        (temp/"receipt").write_text(encode(info)+"\n")
        os.link(temp/"save.zip",path)
        try: os.link(temp/"receipt",receipt)
        except BaseException: path.unlink();raise
    return info


def _trusted(src,trusted):
    import io
    receipt=trusted if isinstance(trusted,dict) else None
    expected=receipt.get("sha256") if receipt else trusted
    require(isinstance(expected,str) and len(expected)==64 and all(c in "0123456789abcdef" for c in expected),"trusted SHA-256 required")
    data=Path(src).read_bytes()
    require(sha(data)==expected,"archive does not match trusted digest")
    with ZipFile(io.BytesIO(data)) as z:
        manifest=json.loads(z.read("manifest.json"))
        resume=json.loads(z.read("resume.json"))
    if receipt:
        require(set(receipt)<={"build","file","sha256","resume","runtime"} and {"build","sha256","resume"}<=set(receipt),"malformed receipt")
        require(receipt["build"]==manifest["build"] and receipt["resume"]==resume,"receipt does not describe this archive")
        require(receipt.get("runtime")==manifest.get("runtime"),"receipt runtime mismatch")
    return io.BytesIO(data),expected,manifest,resume


def verified_restore(src,destination,trusted):
    """Restore only after the complete archive matches a separately trusted SHA-256.

    trusted is a 64-digit hex digest or a receipt dictionary. A receipt obtained from the same
    untrusted channel as the archive establishes nothing; this is integrity against a trusted
    digest, not a signature. The verified bytes are held in memory and used for extraction,
    so the checked archive cannot be swapped before use. No bundled code is executed.
    """
    data,expected,manifest,resume=_trusted(src,trusted)
    restore(data,destination)
    return dict(verified="trusted-digest",sha256=expected,build=manifest["build"],schema=manifest["schema"],
                runtime=manifest.get("runtime"),resume=resume,legacy=manifest["build"] not in FINGERPRINTED)


def verified_migrate(src,destination,trusted):
    """Trusted legacy archive (M6 schema 7 or M6.1 schema 8) to a fresh migrated database file.

    The legacy snapshot is validated in migration mode only inside a private scratch directory that is
    deleted afterwards, so no unreviewed playable copy is left behind. The destination receives the
    migrated state with its review queue; export it with this reader to obtain an M7 bundle.
    """
    from .characters import migrate
    data,expected,manifest,resume=_trusted(src,trusted)
    require((manifest["build"],manifest["schema"]) in ((M6_BUILD,7),(M61_BUILD,8)),"verify-migrate takes an M6 or M6.1 archive")
    destination=Path(destination).resolve()
    require(not destination.exists(),"migration requires a fresh destination")
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        restore(data,Path(tmp)/"legacy",migrating=True)
        report=migrate(Path(tmp)/"legacy/state.sqlite",destination,manifest["schema"])
    return dict(verified="trusted-digest",sha256=expected,source_build=manifest["build"],**report)
