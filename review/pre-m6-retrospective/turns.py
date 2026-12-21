"""Offline review of the schema 7 CLI. Run from the pinned tree. No gameplay API."""
# Fresh-interpreter path loads only CLI dependencies and a fixed fixture dice source.
import sys
if __name__=="__main__" and sys.argv[1:2]==["one"]:
    import json
    sys.path.insert(0,sys.argv[2])
    import caldris
    class Fixed:
        faces = iter(json.loads(sys.argv[3]))
        def randint(self,lo,hi):
            value = next(self.faces)
            assert lo <= value <= hi
            return value
    caldris.kernel.secrets.SystemRandom = Fixed
    sys.argv = ["caldris.py"] + sys.argv[4:]
    print(caldris.kernel.encode(caldris.main()))
    raise SystemExit

from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import json
import math
import platform
import shutil
import sqlite3
import subprocess

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import caldris
from engine import atlas, author, characters, encounter, equipment, kernel, portable, spells, stories, world
from test_m3 import Faces, HARM
from test_m4 import records, ref
from test_m5 import Fixture
from test_m6 import pack

encode = kernel.encode
DAY = 86400
WEEK = 7*DAY
FACT = ("The witness signed the receipt for the test parcel after the clerk verified its seal, "
        "checked the reference against the duplicate invoice and recorded the time of arrival. "
        "The parcel was empty.")
MEM = dict(participants=["hero","witness"],fact=FACT,certainty="firsthand",source="meeting",
           significance="test",consequences="test",confidential=True)
CHECK = dict(op="character_check",actor="pc",attribute="INT",skill="Lore",modifier=0,dc=15,
             stakes="Identify sample",public=True)
CAST = dict(op="cast",actor="pc",target="npc",spell=ref("spell"),distance_m=1,requirements=[],
            vitality=False,public=True,harm=HARM)
ATTACK = dict(op="attack",actor="pc",target="npc",reason="synthetic sparring",weapon=None,
              skill="Unarmed",attribute="STR",modifier=0,advantage=False,disadvantage=False,harm=HARM,public=True)
TRAVEL = dict(op="travel",actor="pc",route="ab",mode="walk")


class Lab(Fixture):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        kernel.init(self.root/"db",True)
        self.db = kernel.connect(self.root/"db")
        self.addCleanup(self.db.close)
        docs = records()
        spell = next(r["data"] for r in docs if r["kind"]=="spell")
        effect = spells.program_effect("damage",flat=5,channel="physical")
        spell["program"] = dict(resolve="automatic",range_m=10,requirements=[],effect=effect,
                                modifications={"test":dict(degree="minor",effect=dict(effect,flat=6),failure_mp="quoted")})
        author.author_import(self.db,docs)
        self.make("pc")
        self.books()
        self.offer(modifier=100)
        data = pack()
        data["route"][0]["distance_m"] = 100
        world.install(self.db,data)
        for actor in (() if getattr(self,"legacy",False) else ("pc","npc")):
            self.dm("locate_fixture",actor=actor,place="a")
        for key in (() if getattr(self,"legacy",False) else ("ab","b")):
            self.dm("discover",viewer="pc",id=key,degree="surveyed",basis="test")
        self.dm("persona",id="hero",sheet="pc",profile=dict(name="Hero"))
        self.dm("persona",id="witness",profile=dict(name="Witness"))
        self.dm("persona",id="other",profile=dict(name="Other"))
        self.dm("remember",observer="witness",event="a",memory=MEM)


@contextmanager
def lab(cls=Lab):
    f = cls()
    try:
        f.setUp()
        yield f
    finally:
        f.doCleanups()


def request(rev, *actions, key="probe"):
    return dict(id=key,expected_revision=rev,actions=list(actions))


def paths(f,name):
    """Return two ordered call lists for a single scenario, each starting at the same snapshot."""
    status = ("status",None)
    sheet = ("sheet","pc")
    here = ("dm-world",dict(key="a"))
    npc = ("dm-world",dict(key="n"))
    witness = ("dm-social",dict(observer="witness"))
    routes = ("routes",dict(origin="a",viewer="pc"))
    if name=="new_npc":
        return [npc,("adjudicate",request(rev(f),dict(op="introduce",id="n")))], [status,here,npc,("adjudicate",request(rev(f),dict(op="introduce",id="n")))]
    if name=="dialogue":
        return [],[witness]
    if name=="reconstruct":
        calls = [status,sheet,here,witness,("journal",dict(viewer="pc")),routes]
        return calls,calls
    if name=="combat":
        f.tx("start_battle",actor=None,actors=["pc","npc"],faces=[18,2])
    if name=="interrupted":
        f.dm("milestone",id="meeting",basis="test",prompt="Pause")
    if name=="busy_week":
        f.batch(f.contract(due=3600,interval=DAY,periods=7,amount=2))
        f.dm("deadline",id="q")
        f.dm("milestone",id="meeting",basis="test")
    r = rev(f)
    if name in ("walk","transition","interrupted"):
        move = ("adjudicate",request(r,TRAVEL))
        after = [] if name=="walk" else [npc if name=="interrupted" else ("dm-world",dict(key="b"))]
        return [move]+after,[status,sheet,routes,("dm-travel-quote",{k:v for k,v in TRAVEL.items() if k!="op"}),move]+after
    if name=="trade":
        query = f.trade()
        buy = ("transact",request(r,dict(op="trade",**query,accepted_copper=2,public=True)))
        return [buy],[status,("inventory","npc"),("market-quote",query),buy]
    if name=="memory":
        report = dict(MEM,certainty="reported",from_observer="witness",from_event="a",source="witness",
                      fact="The parcel arrived empty.",
                      transmission=dict(mode="faithful_paraphrase",opportunity="meeting",source_fact=FACT))
        tell = ("adjudicate",request(r,dict(op="remember",observer="other",event="b",memory=report)))
        return [tell],[status,witness,("dm-social",dict(observer="witness",event="a")),tell]
    if name in ("day","week","busy_week"):
        tick = ("transact",request(r,dict(op="advance",seconds=DAY if name=="day" else WEEK)))
        extra = [("finances","pc"),("dm-world",dict(key="q")),npc] if name=="busy_week" else []
        return [tick]+extra,[status,tick]+extra
    if name in ("spell","modified"):
        action = CAST if name=="spell" else dict(CAST,modification="test",binary="threshold")
        quote = {k:v for k,v in action.items() if k in ("actor","spell","distance_m","requirements","modification")}
        cast = ("transact",request(r,action))
        return [cast],[status,sheet,("entry","fixture.spell"),("cast-quote",quote),cast]
    if name=="combat":
        strike = ("transact",request(r,ATTACK,dict(op="end_turn",actor="pc",public=True)))
        return [strike],[status,sheet,("sheet","npc"),strike]
    turn = ("transact",request(r,CHECK))
    if name=="retry":
        kernel.transact(f.db,turn[1],Faces([12]))
        return [("restore",None),turn],[("restore",None),status,turn,("audit","probe")]
    assert name=="check"
    return [turn],[status,sheet,turn]


def rev(f):
    return kernel.state(f.db)["revision"]


NAMES = "dialogue new_npc walk transition check spell modified combat trade memory day week busy_week interrupted retry reconstruct".split()


# Exercise the published argparse surface, including connection, commit and serialization.
# A fixed source of test faces is installed only inside this diagnostic process.
def cli(args,faces):
    old = sys.argv
    original = kernel.secrets.SystemRandom
    try:
        kernel.secrets.SystemRandom = lambda: Faces(faces)
        sys.argv = ["caldris.py"] + args
        return encode(caldris.main())
    finally:
        kernel.secrets.SystemRandom = original
        sys.argv = old


def stats(times):
    return dict(n=len(times),p50_ms=round(median(times),3),
                p95_ms=round(sorted(times)[math.ceil(.95*len(times))-1],3),max_ms=round(max(times),3))


def rows(db):
    return {name:{r[0]:tuple(r[1:]) for r in db.execute(f'SELECT rowid,* FROM "{name}"')}
            for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}


def changes(a,b):
    return {name:count for name in a
            if (count:=sum(a[name].get(k)!=b[name].get(k) for k in a[name].keys()|b[name].keys()))}


def leaves(x,key=""):
    if isinstance(x,dict) and x:
        for k,v in x.items():
            yield from leaves(v,key+"."+k)
    elif isinstance(x,list) and x:
        for n,v in enumerate(x):
            yield from leaves(v,key+f"[{n}]")
    else:
        yield key.lstrip("."),encode(x)


def measure(name,f,calls,expected,warm,cold):
    dest = f.root/"run"
    seed = f.root/"db"
    faces = {"combat":[15,4],"modified":[1],"check":[12],"retry":[12]}.get(name,[])
    args = []
    for cmd,q in calls:
        if cmd=="restore":
            args.append(["restore","base.zip","resume"])
        else:
            args.append(["--db","resume/state.sqlite" if name=="retry" else "state.sqlite",cmd]+
                        ([] if q is None else [q if isinstance(q,str) else encode(q)]))
    def run(child):
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir()
        if name=="retry":
            shutil.copyfile(f.root/"base.zip",dest/"base.zip")
        else:
            shutil.copyfile(seed,dest/"state.sqlite")
        import os
        os.chdir(dest)
        try:
            start = perf_counter()
            if child:
                outputs = [subprocess.check_output([sys.executable,"-B",str(Path(__file__).resolve()),
                            "one",str(ROOT),encode(faces),*a],text=True).strip() for a in args]
            else:
                outputs = [cli(a,faces) for a in args]
            elapsed = (perf_counter()-start)*1000
            return elapsed,outputs
        finally:
            os.chdir(ROOT)

    _,outputs = run(False)
    path = dest/("resume/state.sqlite" if name=="retry" else "state.sqlite")
    db = kernel.connect(path)
    try:
        portable.validate(db)
        final = rows(db)
        if expected is not None:
            assert final==expected,(name,changes(final,expected))
        state = kernel.state(db)
        if name=="modified":
            outcome = json.loads(next(s for s in outputs if '"outcomes"' in s))["outcomes"][0]
            assert not outcome["applied"] and outcome["payment"]==dict(mp=2,hp=0)
        if name=="interrupted":
            assert state["seconds"]==60 and state["waiting"]
            assert not any("hidden-development" in o for o in outputs if '"outcomes"' in o)
        if name=="busy_week":
            assert stories.arc(db,"q")["ending"]=="late" and state["seconds"]==WEEK
            assert int(db.execute("SELECT balance FROM account WHERE id='bank'").fetchone()[0])==14
        if name=="retry":
            assert final==rows(f.db)
        if name in ("walk","transition"):
            assert characters.load(db,"pc")["place"]["id"]=="b"
    finally:
        db.close()
    payloads = []
    strings = Counter()
    for (cmd,q),out,a in zip(calls,outputs,args):
        request_data = a[1:] if cmd=="restore" else q
        terms = list(leaves(request_data)) if request_data is not None else []
        strings.update(v for k,v in terms if v.startswith('"'))
        payloads.append(dict(command=cmd,fields=[k for k,v in terms],
                             input_bytes=sum(len(s.encode()) for s in (a[1:] if cmd=="restore" else a[3:])),
                             output_bytes=len(out.encode())))
    result = dict(calls=len(calls),steps=payloads,fields=sum(len(p["fields"]) for p in payloads),
                  repeated_string_values=sum(n-1 for n in strings.values()),retry_calls=int(name=="retry"),
                  input_bytes=sum(p["input_bytes"] for p in payloads),output_bytes=sum(p["output_bytes"] for p in payloads),
                  context_bytes=sum(p["output_bytes"] for p in payloads if p["command"] not in ("transact","adjudicate","restore")),
                  changed_rows=changes(rows(f.db),final))
    if calls:
        for label,child,n in [("warm",False,warm),("fresh_process",True,cold)]:
            times = []
            for i in range(n):
                elapsed,sample = run(child)
                assert sample==outputs,(name,label)
                times.append(elapsed)
            if times:
                result[label]=stats(times)
    return result,final


class MarketLab(Lab):
    legacy = True


def trials(warm,cold):
    results = {}
    for name in NAMES:
        with lab(MarketLab if name=="trade" else Lab) as f:
            short,long = paths(f,name)
            portable.validate(f.db)
            if name=="retry":
                portable.export(f.db,f.root/"base.zip")
            assert f.db.execute("PRAGMA journal_mode").fetchone()[0]!="wal"
            a,final = measure(name,f,short,None,warm,cold)
            b,_ = measure(name,f,long,final,warm,cold)
            results[name] = dict(prepared=a,lookup=b,identical_final_rows=True)
            print(name,a.get("warm"),b.get("fresh_process"),file=sys.stderr,flush=True)
    return results


if __name__=="__main__":
    if sys.argv[1]=="fixture":
        with lab() as f:
            print(encode(portable.export(f.db,Path(sys.argv[2]))))
    else:
        print(json.dumps(dict(python=platform.python_version(),sqlite=sqlite3.sqlite_version,platform=platform.platform(),
                              trials=trials(int(sys.argv[1]),int(sys.argv[2]))),indent=2))
