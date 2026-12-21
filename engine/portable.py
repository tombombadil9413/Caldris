"""Atomic snapshot publication, internal consistency checks, fresh restore."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED
from .kernel import ROOT,connect,encode,state,require

BUILD="6.0-master-M6.1"
M6_BUILD="6.0-master-M6.0"
M5_BUILD="6.0-master-M5.0"
M41_BUILD="6.0-master-M4.1"
M4_BUILD="6.0-master-M4.0"
PREVIOUS_BUILD="6.0-master-M3.1"


def sha(b): return hashlib.sha256(b).hexdigest()


def validate(db):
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
            world.audit(db)
    return s


def restore(src,destination):
    destination=Path(destination)
    require(not destination.exists(),"restore needs new directory")
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage=Path(tmp)/"restored"
        stage.mkdir()
        with ZipFile(src) as z:
            names=z.namelist()
            require(len(names)<100 and len(set(names))==len(names) and sum(i.file_size for i in z.infolist())<=256*1024**2,"invalid inventory")
            manifest=json.loads(z.read("manifest.json"))
            require((manifest["build"],manifest["schema"]) in ((PREVIOUS_BUILD,3),(M4_BUILD,4),(M41_BUILD,5),(M5_BUILD,6),(M6_BUILD,7),(BUILD,8)),"incompatible version")
            require(set(manifest["digests"])==set(names)-{"manifest.json"},"manifest inventory mismatch")
            required={"DECISIONS.md","M3-REVIEW.md","state.sqlite","resume.json","caldris.py","README.md","M2-REVIEW.md","engine/schema.sql","engine/encounter.py","engine/spells.py","engine/catalogue_pins.py","engine/perk_review.py","engine/combat-schema.sql","engine/character-schema.sql","engine/characters.py","engine/kernel.py","engine/portable.py","engine/author.py","engine/resolution.py","engine/geography.py","engine/__init__.py"}
            if manifest["schema"] >= 8:
                required.update({"engine/m61-schema.sql","engine/timeline.py","engine/scope.py"})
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
            s=validate(db)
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
        for name in ("README.md","DECISIONS.md","M2-REVIEW.md","caldris.py","engine/schema.sql","engine/character-schema.sql","engine/combat-schema.sql","engine/m4-schema.sql","M3-REVIEW.md","M4-REVIEW.md","engine/settlement-schema.sql","CATALOGUE-INTEGRATION.md","engine/m5-schema.sql","catalogues/reference-prices-v2.json","M5-REVIEW.md","catalogues/m6-pins.json","engine/m6-schema.sql","engine/m61-schema.sql"): files[name]=(ROOT/name).read_bytes()
        files.update({"state.sqlite":(temp/"state.sqlite").read_bytes(),"resume.json":encode(s).encode()})
        manifest={"build":BUILD,"schema":8,"save_uid":s["save_uid"],"revision":s["revision"],"digests":{k:sha(v) for k,v in files.items()}}
        with ZipFile(temp/"save.zip","x",ZIP_DEFLATED) as z:
            for k,v in files.items(): z.writestr(k,v)
            z.writestr("manifest.json",encode(manifest))
        restore(temp/"save.zip",temp/"verified")
        info={"build":BUILD,"file":path.name,"sha256":sha((temp/"save.zip").read_bytes()),"resume":s}
        (temp/"receipt").write_text(encode(info)+"\n")
        os.link(temp/"save.zip",path)
        try: os.link(temp/"receipt",receipt)
        except BaseException: path.unlink();raise
    return info
