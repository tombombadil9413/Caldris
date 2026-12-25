"""M2 performance through the sheet, dispatcher, and subprocess CLI."""
import json
import platform
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from benchmark import sample
from authoring.character_example import content,draft
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import author,characters,kernel

ROOT=Path(__file__).resolve().parents[1]


def measure(folder, unrelated):
    path=folder/f"characters-{unrelated}.sqlite"
    kernel.init(path,True)
    db=kernel.connect(path)
    try:
        author.author_import(db,content())
        revision=0
        def tx(a):
            nonlocal revision
            result=kernel.transact(db,dict(id=f"sample-{revision}",expected_revision=revision,actions=[{**a,"actor":"active"}]))
            revision+=1
            return result
        tx(dict(op="edit_draft",changes=draft()))
        tx(dict(op="confirm_draft",confirm=True,draft_revision=1))
        # Bulk-load unrelated identical synthetic sheets. They have no active hooks.
        doc=db.execute("select document from actor where id='active'").fetchone()[0]
        db.execute("begin")
        db.executemany("insert into actor values(?,?)",((f"bg-{i}",doc) for i in range(unrelated)))
        db.commit()
        metrics={}
        metrics["sheet"]=sample(lambda _:characters.sheet(db,"active"),120)
        metrics["check_including_commit"]=sample(lambda _:tx(dict(op="character_check",attribute="INT",skill="Lore",modifier=0,dc=15,stakes="Identify fixture",public=True)),120)
        metrics["award_including_commit"]=sample(lambda i:tx(dict(op="award_skill",skill="Lore",source=f"source-{i}",reason="Distinct synthetic event",difficulty="routine")),120)
        metrics["quote"]=sample(lambda _:characters.respec_plan(db,characters.load(db,"active"),{"mode":"perks"}),120)
        metrics["cold_cli_sheet"]=sample(lambda _:json.loads(subprocess.check_output([sys.executable,str(ROOT/"caldris.py"),"--db",str(path),"sheet","active"])),24)
        unchanged=db.execute("select count(*) from actor where id!='active' and document=?",(doc,)).fetchone()[0]
        assert unchanged==unrelated
        return {"unrelated_actors":unrelated,"unchanged":unchanged,"database_bytes":path.stat().st_size,"metrics":metrics,
                "sheet_plan":[r[3] for r in db.execute("explain query plan select document from actor where id=?",("active",))]}
    finally:
        db.close()


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as directory:
        result={"python":platform.python_version(),"sqlite":sqlite3.sqlite_version,"platform":platform.platform(),
                "fixtures":[measure(Path(directory),n) for n in (20,10000)]}
        print(json.dumps(result,indent=2))
