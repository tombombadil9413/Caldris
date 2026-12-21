"""Two targeted pre-M7 review checks, using the original M6 reader for schema 7."""
import json
import subprocess
import sys
from test_m5 import Fixture, ROOT
from test_m6 import pack
from engine import atlas, characters, kernel, portable, stories, world


class Review(Fixture):
    def test_delivery_without_application(self):
        old=self.root/"old"
        portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M6-staging.zip",old)
        x=pack()
        x["milestone"][0]["consequences"]="Mandatory closure of the gate"
        subprocess.run([sys.executable,"-B","-c","""
from pathlib import Path
import sys,json
from engine import kernel,world,portable
p=Path("fixture.sqlite")
kernel.init(p,True)
db=kernel.connect(p)
world.install(db,json.load(sys.stdin))
for i,a in enumerate([dict(op="milestone",id="meeting",basis="test"),dict(op="advance",seconds=90)]):
    kernel.transact(db,dict(id="t"+str(i),expected_revision=i,actions=[a]),dm=True)
portable.validate(db)
"""],input=json.dumps(x),cwd=old,text=True,check=True)
        src=old/"fixture.sqlite"
        before=src.read_bytes()
        characters.migrate(src,self.root/"up",7)
        self.assertEqual(before,src.read_bytes())
        prev=kernel.connect(src,7)
        db=kernel.connect(self.root/"up")
        self.addCleanup(db.close)
        self.addCleanup(prev.close)
        for table in ("state","chronicle","transaction_log","local_state","scheduled"):
            self.assertEqual(list(prev.execute("SELECT * FROM "+table)),list(db.execute("SELECT * FROM "+table)))
        self.assertEqual(kernel.state(db)["seconds"],90)
        self.assertTrue(atlas.accessible(db,"a"))
        row=db.execute("SELECT status,at,settled FROM occurrence WHERE id='meeting'").fetchone()
        self.assertEqual(tuple(row),("delivered",60,None))
        self.assertEqual(stories.context(db,"meeting")["occurrence"]["status"],"delivered")
        portable.validate(db)

    def test_survey_without_path(self):
        x=pack()
        x["route"][0].pop("geometry",None)
        world.install(self.db,x)
        for key in ("grid","a","b","ab"):
            self.dm("discover",viewer="pc",id=key,degree="surveyed",basis="survey")
        self.assertEqual(atlas.routes(self.db,"a","pc")[0]["distance_m"],30000)
        endpoints=atlas.render(self.db,"grid",["a","b"],"pc")
        self.assertEqual(atlas.render(self.db,"grid",["a","b","ab"],"pc"),endpoints)
        self.assertFalse(atlas.fact(self.db,"pc","ab","geometry"))
        with self.assertRaises(ValueError):
            self.dm("discover",viewer="pc",id="ab",degree="documented",facts=["geometry"],basis="unsupported")
        self.restore()
        self.assertEqual(atlas.render(self.db,"grid",["a","b","ab"],"pc"),endpoints)

