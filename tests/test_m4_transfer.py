"""Build a populated M3 source using the archived M3 engine, then copy-upgrade twice."""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from engine import characters as c,kernel as k,portable
from test_m3 import fixture_records,draft,MEND,DART,HYBRID

ROOT=Path(__file__).resolve().parents[1]

class M4Transfer(unittest.TestCase):
    def test_copy_from_archived_engine_preserves_events_awards_and_replay(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);old=root/"m3"
            portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M3-staging.zip",old)
            args={"content":fixture_records(),"draft":{**draft(),"gear":[],"spells":[HYBRID,MEND,DART]}}
            script="""
import json,sys
from engine import characters as c,kernel as k,author,encounter as e
inputs=json.load(sys.stdin);k.init('synthetic.db',True);db=k.connect('synthetic.db')
from engine import spells
spells.import_dm(db,sys.argv[1]);author.author_import(db,inputs['content'])
def tx(a):
    rev=k.state(db)['revision']
    return k.transact(db,dict(id='old-'+str(rev),expected_revision=rev,actions=[a]))
for who in ('pc','source','patient'):
    tx(dict(op='edit_draft',actor=who,changes=inputs['draft']))
    tx(dict(op='confirm_draft',actor=who,draft_revision=k.state(db)['revision'],confirm=True))
tx(dict(op='practice_spell',actor='pc',spell=inputs['draft']['spells'][0],reason='practice',source='one',seconds=1800,public=True))
tx(dict(op='award_xp',actor='pc',amount=71,source='test',reason='synthetic achievement'))
actor=c.load(db,'pc');actor['combat_conditions']={'restrained':'source'}
actor['pending_learning_awards']=[dict(spell=inputs['draft']['spells'][0],degree='extraordinary success')]
actor['wounds']=['structural'];e.save(db,'pc',actor)
patient=c.load(db,'patient');e.set_life(db,'patient',patient,'dying');e.save(db,'patient',patient)
"""
            subprocess.run([sys.executable,"-c",script,str(ROOT/"dm/Caldris-v0.2.zip")],input=json.dumps(args),text=True,cwd=old,check=True)
            src=old/"synthetic.db"
            before=hashlib.sha256(src.read_bytes()).digest()
            for i in range(2):
                dest=root/f"copy-{i}.sqlite";c.migrate(src,dest,3)
                db=k.connect(dest)
                try:
                    actor=c.load(db,"pc")
                    self.assertEqual((actor["xp"],actor["mastery"][HYBRID["id"]]),(71,3600))
                    self.assertEqual([actor["skills"][x]["earned_units"] for x in ("Arcane","Frost")],[9000,9000])
                    self.assertNotIn("pending_learning_awards",actor)
                    self.assertEqual(actor["injuries"][0]["location"],"unspecified")
                    self.assertEqual(tuple(db.execute("select source,target,cause from condition_instance").fetchone()),("source","pc","grapple"))
                    req,res=db.execute("select request,result from transaction_log order by revision desc limit 1").fetchone()
                    self.assertEqual(k.transact(db,json.loads(req)),json.loads(res))
                    due=db.execute("select due from survival join scheduled on deadline=id").fetchone()[0]
                    self.assertEqual(due,1818)
                    snap=root/f"copy-{i}.zip";portable.export(db,snap);portable.restore(snap,root/f"restored-{i}")
                    k.transact(db,dict(id="advance",expected_revision=k.state(db)["revision"],actions=[dict(op="advance",seconds=18)]))
                    self.assertEqual(c.load(db,"patient")["life"],"dead")
                finally: db.close()
            self.assertEqual(before,hashlib.sha256(src.read_bytes()).digest())
            for index,change in enumerate(("update actor set document=json_set(document,'$.resources.hp',0) where id='pc'",
                                          "update scheduled set resolved=1 where id in (select deadline from survival)",
                                          "delete from survival")):
                bad=root/f"bad-{index}.sqlite";bad.write_bytes(src.read_bytes())
                with sqlite3.connect(bad) as conn: conn.execute(change)
                with self.assertRaises(ValueError): c.migrate(bad,root/f"rejected-{index}",3)
                self.assertFalse((root/f"rejected-{index}").exists())
