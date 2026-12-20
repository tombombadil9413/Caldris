"""Synthetic domain fixture. Reuse data factories only, never upstream assertion logic."""
import json
import random
import time
from run import check, digest, encode, sha
from engine import kernel, characters, host, scope, author, world, spells, portable
from test_m3 import fixture_records, MEND, WARD, DART, HARM
from test_m4 import records, draft, ref
from test_m61 import ready


def semantic(db, omit=("session_info",)):
    result = {}
    for name, in db.execute("select name from sqlite_master where type='table' order by name"):
        if name in omit:
            continue
        rows = sorted(encode(tuple(r)) for r in db.execute('SELECT * FROM "' + name + '"'))
        result[name] = digest(rows)
    return result


def action(op, actor="hero", **kw):
    return dict(op=op, actor=actor, public=True, **kw)


def tick(seconds):
    return dict(op="advance",seconds=seconds)


def test_check():
    return action("character_check",attribute="INT",skill="Lore",modifier=0,dc=12,stakes="Recall workshop procedure")


def contract(key="pay",debit="cash",credit="till",due=60,amount=2,periods=1,interval=0):
    return dict(op="contract",id=key,debit=debit,credit=credit,amount=amount,category="wages",
                due=due,interval=interval,periods=periods,consequence="synthetic shortfall")


def doc(level=1, **overrides):
    base = dict(draft(),origin=dict(id="fixture.origin",version=2),place=dict(id="a",version=1),
                level=level, relationships=[dict(npc=dict(id="n",version=1),connection="known")],
                spells=[MEND,WARD,DART],skill_ranks={"Medicine":1,"Arcane":1,"Smithing":1},
                gear=[dict(entry=ref(k),count=n) for k,n in
                      [("equipment",1),("material",15),("weapon",1),("shield",1)]])
    return base | overrides


class Session:
    def __init__(self,lab,name="setup",events=True,actors=True,customize=None,gear=(),customize_world=None):
        self.lab, self.name = lab,name
        self.path = lab.tmp/(name+".sqlite")
        kernel.init(self.path,True)
        self.db = kernel.connect(self.path)
        self.lab.fixture = kernel.state(self.db)["save_uid"]
        self.rng = random.Random(lab.seed)
        self.n = self.actions = 0
        spells.import_dm(self.db,lab.src/"dm/Caldris-v0.2.zip")
        pack = records()
        pack.extend(r for r in fixture_records() if r["id"] == WARD["id"])
        if customize:
            customize(pack)
        author.author_import(self.db,pack)
        x=ready()
        if not events:
            x["milestone"]=[]
            x["quest"][0]["deadline"]=dict(kind="none")
        x["route"][0]["distance_m"]=100
        if customize_world:
            customize_world(x)
        origin=kernel.lookup(self.db,"fixture.origin")
        origin["version"]=2
        if gear:
            from engine import equipment
            equipment.import_equipment(self.db,lab.src/"review/Caldris-Equipment-Materials-v0.1.zip")
            origin["data"]["gear"].extend(dict(id=k,version=1) for k in gear)
        origin["data"].update(places=[dict(id="a",version=1)],spells=[MEND,WARD,DART])
        world.install(self.db,x,catalogue=[origin])
        self.lab.emit("fixture","native import",source="test_m3.fixture_records + test_m4.records + test_m61.ready",
                      events=events, inputs=digest([x,pack,origin]), db=digest(semantic(self.db)))
        if actors:
            self.create("hero",doc())
            self.create("seller",doc())
            self.turn(dict(op="introduce",id="n",sheet="seller"),dm=True)

    def create(self,who,document):
        self.turn(dict(op="edit_draft",actor=who,changes=document))
        self.turn(dict(op="confirm_draft",actor=who,draft_revision=kernel.state(self.db)["revision"],confirm=True))

    def person(self,who="hero"):
        return characters.load(self.db,who)

    def cast(self,spell=MEND,target="hero",vitality=False,**extra):
        spec=characters.record(self.db,spell,{"spell"})
        return action("cast",spell=spell,target=target,requirements=spec["program"]["requirements"],
                      distance_m=0,vitality=vitality,**extra)

    def turn(self,*actions,dm=False,refuse=None,retry=None,guard=None,viewer=None):
        db=self.db
        self.n+=1
        q=dict(id=f"{self.name}-{self.n}",guard=guard or scope.guard(db),actions=list(actions),adjudicate=dm)
        if viewer:
            q["viewer"]=viewer
        if retry:
            q=retry
        self.last=q
        pre=kernel.state(db)
        prior=semantic(db) if refuse or retry else None
        start=time.perf_counter_ns()
        result=host.turn(db,q,self.rng)
        us=(time.perf_counter_ns()-start)//1000
        post=kernel.state(db)
        verdict="refused" if refuse else ("retry" if retry else "commit")
        ok = result["committed"] == (not refuse) and result.get("context",{}) is not None
        if refuse:
            ok &= result.get("rejected")==refuse
        elif result["committed"]:
            ok &= result["retry"]==bool(retry)
        if prior is not None:
            ok &= prior == semantic(db)
        ok &= post["revision"]==pre["revision"]+int(not (retry or refuse))
        rolls=[tuple(r) for r in db.execute("select slot,terms,result from dice where action=? order by slot",(q["id"],))]
        self.lab.emit(q["id"],verdict,verdict if ok else "failure",before=pre["revision"],after=post["revision"],
                      args=q, us=us, seconds=post["seconds"], rng=rolls, response_sha=digest(result),
                      request_bytes=len(encode(q).encode()),response_bytes=len(kernel.encode(result).encode()),
                      error=result.get("error"),boundary=result.get("next",{}).get("required"))
        check(ok, f"{q['id']} expected {verdict}: {str(result)[:400]}")
        if not refuse and not retry:
            self.actions+=len(actions)
        self.result=result
        if refuse:
            return result["error"]
        return result["receipt"]["outcomes"][0]

    def snapshot(self,tag):
        start=time.perf_counter()
        path=self.lab.tmp/(tag+".zip")
        before=semantic(self.db)
        info=portable.export(self.db,path)
        exported=time.perf_counter()
        slot=self.lab.tmp/tag
        portable.verified_restore(path,slot,info)
        restored=time.perf_counter()
        fresh=kernel.connect(slot/"state.sqlite")
        check(before==semantic(fresh), "restore changed authoritative tables")
        check(scope.guard(self.db)!=scope.guard(fresh),"restore epoch did not rotate")
        self.db.close()
        self.db=fresh
        self.path=slot/"state.sqlite"
        self.lab.emit("snapshot","all tables except session metadata identical",tag=tag,
                      state=digest(before),receipt=info,size=path.stat().st_size,
                      export_ms=1000*(exported-start),restore_ms=1000*(restored-exported))
        return path,info

    def accounts(self,amount=100):
        for owner,key in [("hero","cash"),("seller","till")]:
            self.turn(dict(op="open_account",id=key,owner=owner,kind="business",region="port",policy="test"),dm=True)
        self.turn(dict(op="deposit",actor="hero",account="cash",amount=amount))

    def pending(self,**terms):
        row=self.db.execute("SELECT id FROM pending ORDER BY at,id LIMIT 1").fetchone()
        check(row,"expected pending barrier")
        return self.turn(dict(op="settle_pending",id=row[0],basis="verified synthetic decision",
                              guard=scope.guard(self.db),**terms),dm=True)

    def bounds(self):
        for who in ("hero","seller"):
            a=self.person(who)
            for k,maximum in characters.derived(self.db,a)["maxima"].items():
                current=a["resources"][k]
                check((maximum is None and current is None) or 0<=current<=maximum, "resource bounds")
            check(a["copper"]>=0,"negative purse")
        return kernel.state(self.db)

    def close(self):
        portable.validate(self.db)
        self.db.close()
