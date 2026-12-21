"""Observations of unchanged M6. Run from the root of the pinned archive with Python 3.12.
This diagnostic deliberately asserts defective behavior. It is not an acceptance suite.
"""
import hashlib
import json
from pathlib import Path
import platform
import sqlite3
import sys
from contextlib import contextmanager
from copy import deepcopy
from tempfile import TemporaryDirectory

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from engine import atlas, author, characters, kernel, portable, social, stories, world
from test_m4 import draft, ref
from test_m5 import Fixture
from test_m6 import pack


@contextmanager
def fixture(data=None):
    f = Fixture()
    try:
        f.setUp()
        world.install(f.db, data if data is not None else pack())
        yield f
        portable.validate(f.db)
    finally:
        f.doCleanups()


def reject(fn):
    try:
        fn()
    except (ValueError, sqlite3.IntegrityError) as e:
        return type(e).__name__ + ": " + str(e)
    raise AssertionError("Unexpected success")


def one(db, sql):
    return db.execute(sql).fetchone()[0]


def tick(f, seconds):
    return f.tx("advance", actor=None, public=None, seconds=seconds)


def place(f, actor="pc", key="a"):
    f.dm("locate_fixture", actor=actor, place=key)


def depart(f, background=True):
    return f.dm("travel", actor="pc", route="ab", mode="walk", background=background)


def places():
    with fixture() as f:
        db = f.db
        f.make("npc")
        f.tx("enter", actor=None, public=None, place="fixture.place")
        f.dm("register_property", id="old", owner="pc", kind="commercial", place=ref("place"))
        f.offer(id="old")
        place(f)
        place(f, "npc")
        canon = f.worker()["place"]
        assert characters.record(db, canon, {"place"})["id"] == "a"
        origin = kernel.lookup(db, "fixture.origin")
        origin["id"] = "new.origin"
        origin["data"]["places"] = [canon]
        rev = kernel.state(db)["revision"]
        errors = {
            "property": reject(lambda: f.dm("register_property", id="here", owner="pc",
                                              kind="commercial", place=canon)),
            "offer": reject(lambda: f.offer(id="here")),
            "origin": reject(lambda: author.author_import(db, [origin])),
            "enter": reject(lambda: f.tx("enter", actor=None, public=None, place="a")),
            "canonical_npc_at_creation": reject(lambda: characters.starting_actor(
                db, dict(draft(), relationships=[dict(npc=dict(id="n", version=1), connection="test")]))),
        }
        assert rev == kernel.state(db)["revision"]
        assert all("FOREIGN KEY" in errors[k] for k in ("offer","property"))
        assert not one(db, "SELECT count(*) FROM head WHERE id='new.origin'")
        wrong = [reject(lambda: characters.record(db, r, {"place"})) for r in
                 (dict(id="a",version=2),dict(id="n",version=1),dict(id="absent",version=1))]
        assert kernel.context(db, {"scope":"a","audience":"dm"})["location"] is None
        f.dm("journal_entry", viewer="pc", id="a", observed="Test", basis="Test")
        assert stories.journal(db,"pc")[0]["observed"] == "Test"
        assert depart(f,False)["arrived"]
        f.restore()
        assert f.worker()["place"]["id"] == "b"
        assert kernel.state(f.db)["scene"] == "fixture.place"
        return dict(canonical_lookup=canon, legacy_offer_and_property=True, failures=errors,
                    rejected_invalid_place_refs=wrong, failed_operations_rolled_back=True,
                    journal_success=True, restored_actor_at="b", restored_scene="fixture.place",
                    dm_location_at_a=None)


def events():
    data = pack()
    data["milestone"][0].update(condition="Unconditional", consequences="Set feature test at a to closed")
    with fixture(data) as f:
        db = f.db
        assert not one(db,"SELECT count(*) FROM scheduled")
        tick(f,86400)
        assert stories.arc(db,"q")["status"] == "dormant" and not one(db,"SELECT count(*) FROM chronicle")
        late = reject(lambda:f.dm("milestone",id="meeting",basis="test"))
        f.dm("deadline",id="q")
        arc = stories.arc(db,"q")
        assert arc["ending"] == "late" and arc["due"] == 60 and kernel.state(db)["seconds"] == 86400
        logged = one(db,"SELECT at FROM chronicle WHERE kind='resolved'")
        revision = kernel.state(db)["revision"]
        data["revision"] = 2
        data["milestone"].append(dict(data["milestone"][0],id="second",at=86430))
        world.install(db,data)
        world.install(db,data)
        assert kernel.state(db)["revision"] == revision
        tick(f,60)
        assert not one(db,"SELECT count(*) FROM milestone")
    with fixture() as f:
        db = f.db
        f.dm("story",id="q",transition="discover",basis="test")
        assert not one(db,"SELECT count(*) FROM scheduled")
        f.dm("story",id="q",transition="accept",participates=True,basis="test")
        assert stories.arc(db,"q")["due"] == 60
    with fixture(data) as f:
        db = f.db
        req = dict(id="register",expected_revision=kernel.state(db)["revision"],
                   actions=[dict(op="deadline",id="q"),dict(op="milestone",id="meeting",basis="test",prompt="Pause")])
        result = kernel.transact(db,req,dm=True)
        assert result == kernel.transact(db,req,dm=True)
        duplicate = reject(lambda:f.dm("milestone",id="meeting",basis="new action"))
        assert one(db,"SELECT count(*) FROM scheduled") == 2
        out = tick(f,86400)
        assert out["decision_required"] and out["seconds"] == 60 and stories.arc(db,"q")["ending"] == "late"
        assert one(db,"SELECT count(*) FROM chronicle WHERE kind='milestone'") == 1
        assert one(db,"SELECT resolved FROM scheduled JOIN milestone ON scheduled.id=milestone.event") == 1
        assert not one(db,"SELECT count(*) FROM local_state")
        f.restore()
        f.tx("answer",actor=None,public=None,id=kernel.state(f.db)["waiting"],choice="acknowledge")
        assert not one(f.db,"SELECT count(*) FROM local_state")
        return dict(automatic_registrations=0, untouched_at_86400="dormant", late_milestone=late,
                    manually_armed_after_due=dict(due=60,logged_at=logged,ending="late"),
                    appended_edition_scheduled=0, edition_changed_gameplay_revision=False,
                    accepted_deadline=60, identical_retry_safe=True, new_action_duplicate=duplicate,
                    explicit_auto_before_decision_at=60, milestone_log_entries=1,
                    scheduled_parent_resolved=True, feature_changes_after_answer_and_restore=0)


def journeys():
    with fixture() as f:
        f.make("npc")
        place(f)
        place(f,"npc")
        f.tx("move_item",lot="fixture.shield",count=1,location="residence/a")
        depart(f)
        tick(f,43200)
        before = dict(f.db.execute("SELECT * FROM journey").fetchone())
        f.tx("transfer_item",lot="fixture.material",count=1,target="npc",new_lot="given")
        f.tx("transfer_item",actor="npc",lot="fixture.material",count=1,target="pc",new_lot="received")
        f.tx("move_item",lot="fixture.shield",count=1,location="carried")
        f.tx("learn_recipe",source="test",recipe=ref("recipe"))
        f.tx("start_project",project="p",recipe=ref("recipe"),station="fixture.equipment",batch=1,quality="standard")
        blocked = reject(lambda:f.tx("work_project",project="p",seconds=1))
        f.tx("queue_project",project="p",seconds=60)
        tick(f,60)
        assert f.worker()["projects"]["p"]["worked"] == 60
        assert one(f.db,"SELECT count(*) FROM journey") == 1
        combat = f.tx("start_battle", actor=None, actors=["pc","npc"], faces=[18,2])
        assert len(combat["order"]) == 2
    with fixture() as f:
        place(f)
        f.dm("milestone",id="meeting",basis="test",prompt="Pause")
        out = depart(f,False)
        assert out["decision_required"] and not out["arrived"]
        f.restore()
        f.tx("answer",actor=None,public=None,id=kernel.state(f.db)["waiting"],choice="stop walking")
        tick(f,86340)
        assert f.worker()["place"]["id"] == "b"
    outcomes = {}
    for life in ("stable","dead"):
        with fixture() as f:
            f.make("npc")
            place(f)
            place(f,"npc")
            depart(f)
            tick(f,43200)
            f.tx("decisive",actor="npc",target="pc",reason="synthetic",defenseless=True,feasible=True,
                 unprotected=True,uncertainty=False,outcome=life)
            assert f.worker()["life"] == life
            tick(f,43200)
            f.restore()
            assert not one(f.db,"SELECT count(*) FROM journey")
            assert f.worker()["place"]["id"] == "a"
            outcomes[life] = dict(sheet="a",journeys=0,arrival_logs=one(f.db,"SELECT count(*) FROM chronicle WHERE kind='arrival'"))
    with fixture() as f:
        f.make("npc")
        place(f)
        place(f,"npc","b")
        separate = f.tx("start_battle",actor=None,actors=["pc","npc"],faces=[17,5])
    return dict(mid_leg_columns=sorted(before), direct_work=blocked, transfers_both_directions=True,
                origin_storage_retrieved=True, queued_seconds_credited=60, in_transit_combat=combat["order"],
                different_settlements_combat=separate["order"], interrupted_at=out["seconds"],
                after_free_text_stop_and_advance="b", after_due_and_restore=outcomes)


def people():
    data = pack()
    data["npc"].append(dict(data["npc"][0],id="peer"))
    data["npc"][0]["relationships"] = [dict(subject="peer",basis="test")]
    with fixture(data) as f:
        db = f.db
        f.dm("introduce",id="n")
        raw = stories.context(db,"n")["record"]
        view = social.dm_context(db,dict(observer="n",subject="peer"))
        missing = sorted(k for k in ("home","knowledge","relationships","factions") if k in raw and k not in view["profile"])
        assert len(missing)==4 and not view["recent"] and view["relationship"] is None
        assert view["profile"]["secrets"] == "hidden-secret"
        absent = reject(lambda:social.dm_context(db,dict(faction="group",member="n")))
        repeat = reject(lambda:f.dm("introduce",id="n"))
        assert not social.relationships(db,"pc")["observations"]
        assert one(db,"SELECT count(*) FROM actor")==1 and one(db,"SELECT count(*) FROM persona")==1
        f.dm("milestone",id="meeting",basis="test")
        assert len(stories.context(db,"n")["scheduled"])==1
        cached = social.dm_context(db,dict(observer="n",subject="peer",cached=view["cache"]))
        assert cached["unchanged"]
        place(f)
        depart(f)
        tick(f,30)
        unlinked = f.dm("social_request",actor="pc",target="n",reason="test",feasibility="acceptable",public=True)
        assert unlinked["accepted"]
        f.make("npc")
        place(f,"npc")
        f.dm("persona",id="n",sheet="npc",profile=dict(occupation="changed"))
        linked = reject(lambda:f.dm("social_request",actor="pc",target="n",reason="test",
                                     feasibility="acceptable",public=True))
        f.restore()
        assert social.dm_context(f.db,dict(observer="n"))["profile"]["occupation"]=="changed"
        assert stories.context(f.db,"n")["record"]["occupation"]!="changed"
        plan = [r[3] for r in f.db.execute(
            "EXPLAIN QUERY PLAN SELECT s.due,m.data FROM milestone m JOIN scheduled s ON m.event=s.id "
            "WHERE m.item='n' AND s.resolved=0 ORDER BY s.due LIMIT 10")]
    with fixture() as f:
        f.dm("persona",id="n",profile=dict(name="Different test identity"))
        collision = reject(lambda:f.dm("introduce",id="n"))
    return dict(agenda_work=[agenda_work(n) for n in (10, 1000)],
                missing_from_profile=missing, memory_excerpts=0, directed_score=None, faction_lookup=absent,
                repeated_introduction=repeat, preserved_in_canon=True, extra_actors_at_introduction=0,
                observer_disclosures=0, agenda_visible_to_world_query=True, social_cache_unchanged=True,
                agenda_query_plan=plan, present_during_transit_unlinked=unlinked, linked=linked,
                promoted_sheet_and_change_restored=True, preexisting_persona_collision=collision)


def agenda_work(n):
    """Count SQLite instructions over the full context read, avoiding any latency claim."""
    data = pack()
    event = data["milestone"][0]
    data["milestone"] = [dict(event,id=f"appt{i}",at=i+1) for i in range(n+10)]
    with fixture(data) as f:
        db = f.db
        registrations = [dict(op="milestone",id=x["id"],basis="test") for x in data["milestone"]]
        for i in range(0,len(registrations),50):
            f.batch(*registrations[i:i+50])
        tick(f,n)
        steps = 0
        def count():
            nonlocal steps
            steps += 1
            return 0
        db.set_progress_handler(count,1)
        try:
            view = stories.context(db,"n")
        finally:
            db.set_progress_handler(None,0)
        assert len(view["scheduled"]) == 10 and len(view["history"]) == 10
        return dict(resolved=n, pending=10, sqlite_vm_steps=steps)


def reveal(f,key,degree):
    f.dm("discover",viewer="pc",id=key,degree=degree,basis="synthetic")


def projections():
    data = pack()
    data["layer"].append(dict(data["layer"][0],id="unseen"))
    with fixture(data) as f:
        db = f.db
        reveal(f,"a","rumored")
        assert not atlas.routes(db,"a","pc")
        reveal(f,"ab","rumored")
        assert not atlas.routes(db,"a","pc")
        query = ["a","b","ab","area"]
        assert "polyline" not in atlas.render(db,"grid",query,"pc")
        levels = {}
        for degree in world.DEGREES[1:]:
            for key in query:
                reveal(f,key,degree)
            row = atlas.routes(db,"a","pc")[0]
            svg = atlas.render(db,"grid",query,"pc")
            assert "<polyline" in svg and "<polygon" in svg
            levels[degree] = dict(distance_m=row["distance_m"],svg_sha256=hashlib.sha256(svg.encode()).hexdigest())
        assert len({r["svg_sha256"] for r in levels.values()}) == 1
        assert not atlas.known(db,"pc","unseen")
        oracle = {key:reject(lambda:atlas.render(db,key,query,"pc")) for key in ("unseen","missing")}
    data = pack()
    data["trade"][0]["routes"] = ["r100"]
    data["route"] = [dict(data["route"][0],id=f"r{i:03}") for i in range(101)]
    with fixture(data) as f:
        db = f.db
        for key in ("a","b","r100"):
            reveal(f,key,"surveyed")
        def sample():
            calls = []
            db.set_trace_callback(calls.append)
            try:
                page = atlas.routes(db,"a","pc",limit=100)
            finally:
                db.set_trace_callback(None)
            return len(page), len(calls)
        hidden = sample()
        known = atlas.routes(db,"a","pc",after="r099",limit=100)
        assert hidden[0] == 0 and known[0]["id"] == "r100"
        assert len(atlas.routes(db,"a",limit=100)) == 100
        for i in range(100):
            reveal(f,f"r{i:03}","discovered")
        visible = sample()
        assert visible[0]==100
    return dict(unknown_endpoint_suppressed=True, stages=levels, distinct_layer_errors=oracle,
                dm_first_page=100,hidden_prefix=dict(rows=hidden[0],sql_statements=hidden[1],cursor=None),
                after_private_key=known,visible_prefix=dict(rows=visible[0],sql_statements=visible[1]))


def calendar():
    data = pack()
    data["calendar"][0]["epoch_year"] = 412
    data["calendar"].append(dict(data["calendar"][0],id="alternate",epoch_year=42))
    diagnostics = {}
    for kind,field,value in (("calendar","start_month",2),("calendar","start_day",2),
                             ("calendar","start_second",123),("calendar","weekdays",["X","Y"]),
                             ("place","category","district"),("place","parent","b"),
                             ("milestone","trigger","independent"),("quest","clock_basis","participation"),
                             (None,"origin",[])):
        changed = deepcopy(data)
        target = changed[kind][0] if kind else changed
        target[field] = value
        diagnostics[field] = reject(lambda:world.validate(changed))
    assert "origin" not in world.CONTRACT["properties"]
    with fixture(data) as f:
        db = f.db
        start = atlas.calendar(db,"clock")
        alternate = atlas.calendar(db,"alternate")
        tick(f,86400)
        next_day = atlas.calendar(db,"clock")
        tick(f,29*86400)
        rollover = atlas.calendar(db,"clock")
        assert start["day"]==1 and start["seconds"]==0 and start["year"]==412
        assert next_day["festivals"]==["F1"] and rollover["year"]==413
        # Revision 1 pre-dates this conventional catalogue record.
        late = kernel.lookup(db,"fixture.equipment")
        late["id"] = "late.test.item"
        author.author_import(db,[late])
        dest = f.root/"rebuilt"
        state = world.branch(db,dest,1)
        baseline = kernel.connect(dest)
        try:
            assert state["seconds"]==0 and one(baseline,"SELECT count(*) FROM actor")==0
            assert kernel.lookup(baseline,"late.test.item")["version"]==1
        finally:
            baseline.close()
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"world"
        kernel.init(path,True)
        db = kernel.connect(path)
        try:
            world.install(db,data)
            no_origin = one(db,"SELECT count(*) FROM content WHERE kind='origin'")
            assert no_origin==0
            portable.validate(db)
        finally:
            db.close()
    return dict(rejected_fields=diagnostics, reviewed_edition_without_origin_passed=True,
                primary_start=start, second_calendar_view=alternate, next_day=next_day, rollover=rollover,
                clean_baseline_copied_post_edition_item=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    print(json.dumps(dict(build=portable.BUILD, python=platform.python_version(),sqlite=sqlite3.sqlite_version,
                          **{f"M6-{n:02}":fn() for n,fn in enumerate(
                              (places,events,journeys,people,projections,calendar),1)}),indent=2))
