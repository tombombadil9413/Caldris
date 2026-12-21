"""M7 persistence and interface: migration review, verified restore, host adapter and player views."""
import io
import json
import shutil
import sqlite3
import subprocess
import sys
from zipfile import ZipFile
from test_m4 import draft, ref
from test_m5 import Fixture, ROOT
from test_m6 import pack
from test_m61 import origin
from engine import characters, host, kernel, portable, scope, views, world
from engine.kernel import encode

LEGACY = """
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
"""
CHECKPOINT = ROOT/"checkpoint/Caldris-6.0-master-M6.1-staging-643a632.zip"


def rewrite(src, dst, member=None, data=None, manifest=lambda m: m, extra=None):
    with ZipFile(src) as a, ZipFile(dst, "x") as b:
        m = json.loads(a.read("manifest.json"))
        for n in a.namelist():
            if n not in ("manifest.json", member):
                b.writestr(n, a.read(n))
        if member:
            b.writestr(member, data)
            m["digests"][member] = portable.sha(data)
        if extra:
            b.writestr(*extra)
        b.writestr("manifest.json", encode(manifest(m)))


class MigrationBase(Fixture):
    def legacy(self):
        old = self.root/"old"
        portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M6-staging.zip", old)
        x = pack()
        x["milestone"][0]["consequences"] = "Mandatory closure of the gate"
        subprocess.run([sys.executable, "-B", "-c", LEGACY], input=json.dumps(x), cwd=old, text=True, check=True)
        return old/"fixture.sqlite"

    def open(self, path, version=11):
        db = kernel.connect(path, version)
        self.addCleanup(db.close)
        return db

    def request(self, db, key, **choice):
        action = dict(op="settle_pending", id="migration/meeting", guard=scope.guard(db), basis="review", **choice)
        return dict(id=key, expected_revision=kernel.state(db)["revision"], actions=[action])

    def settle(self, db, key, **choice):
        return kernel.transact(db, self.request(db, key, **choice), dm=True)

class Migration(MigrationBase):
    def test_review_queue_blocks_until_explicit_classification(self):
        src = self.legacy()
        before = src.read_bytes()
        report = characters.migrate(src, self.root/"up.sqlite", 7)
        self.assertEqual(report["migration_review"], 1)
        self.assertEqual(src.read_bytes(), before)
        db = self.open(self.root/"up.sqlite")
        row = db.execute("SELECT kind,at,scope,body FROM pending").fetchone()
        self.assertEqual((row["kind"], row["at"], row["scope"]), ("migration", 90, "a"))
        self.assertEqual(json.loads(row["body"]), dict(id="meeting", event=json.loads(row["body"])["event"], delivered_at=60))
        self.assertEqual(host.next_step(db)["required"], "settle_pending")
        with self.assertRaisesRegex(ValueError, "pending private settlement"):
            kernel.transact(db, dict(id="x", expected_revision=2, actions=[dict(op="advance", seconds=1)]), dm=True)
        for bad in (dict(classification="informational"),
                    dict(classification="guess", evidence="e", reviewer="dm"),
                    dict(classification="remediate", evidence="e", reviewer="dm"),
                    dict(classification="informational", evidence="e", reviewer="dm", effect=dict(feature="access", value="closed")),
                    dict(classification="informational", evidence="", reviewer="dm")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.settle(db, "bad", **bad)
        self.assertEqual(db.execute("SELECT count(*) FROM pending").fetchone()[0], 1)
        portable.export(db, self.root/"queued.zip")
        outcomes = {}
        for i, choice in enumerate((dict(classification="informational", evidence="Notice only", reviewer="dm"),
                                    dict(classification="previously_applied", evidence="Gate closure logged in session 4", reviewer="dm"),
                                    dict(classification="remediate", evidence="No evidence of closure", reviewer="dm",
                                         effect=dict(feature="access", value="closed")))):
            portable.restore(self.root/"queued.zip", self.root/f"fork{i}")
            fork = self.open(self.root/f"fork{i}/state.sqlite")
            request = self.request(fork, "review", **choice)
            first = kernel.transact(fork, request, dm=True)
            self.assertEqual(kernel.transact(fork, request, dm=True), first)
            self.assertEqual(tuple(fork.execute("SELECT status,at,settled FROM occurrence WHERE id='meeting'").fetchone()),
                             ("delivered", 60, None))
            log = fork.execute("SELECT at,decision FROM resolution_log WHERE id='migration/meeting'").fetchone()
            self.assertEqual(log["at"], 90)
            self.assertEqual(json.loads(log["decision"])["reviewer"], "dm")
            self.assertFalse(fork.execute("SELECT 1 FROM pending").fetchone())
            from engine import atlas
            outcomes[choice["classification"]] = atlas.accessible(fork, "a")
            portable.validate(fork)
            self.assertEqual(kernel.state(fork)["revision"], 3)
            self.assertEqual(kernel.transact(fork, dict(id="go", expected_revision=3, actions=[dict(op="advance", seconds=1)]),
                                             dm=True)["revision"], 4)
        self.assertEqual(outcomes, dict(informational=True, previously_applied=True, remediate=False))

    def test_m61_save_without_review_requires_fresh_migration(self):
        characters.migrate(self.legacy(), self.root/"up.sqlite", 7)
        plain = sqlite3.connect(self.root/"up.sqlite")
        plain.execute("DELETE FROM pending")  # The 643a632 migration result
        for table in ("zone_hit", "zone", "facility_claim", "facility_grant", "fixed_facility", "dispel_attempt", "effect_basis",
                      "feature", "perk_use", "defeat", "rest_cycle", "scope_serial"):   # which predates M8.2/M8.3/M8.4
            plain.execute(f"DROP TABLE {table}")
        plain.execute("PRAGMA user_version=8")
        plain.commit()
        plain.close()
        db = self.open(self.root/"up.sqlite", 8)
        with self.assertRaisesRegex(ValueError, "migrate-m61"):
            portable.validate(db)
        before = (self.root/"up.sqlite").read_bytes()
        out = subprocess.run([sys.executable, "-B", str(ROOT/"caldris.py"), "--db", str(self.root/"up.sqlite"), "migrate-m61",
                              str(self.root/"m7.sqlite")], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(out.stdout)["migration_review"], 1)
        self.assertEqual((self.root/"up.sqlite").read_bytes(), before)
        portable.validate(self.open(self.root/"m7.sqlite"))
        with self.assertRaises(ValueError):
            characters.migrate(self.root/"m7.sqlite", self.root/"m7.sqlite", 8)

    def test_staging_without_deliveries_is_unchanged(self):
        portable.restore(CHECKPOINT, self.root/"s")
        report = characters.migrate(self.root/"s/state.sqlite", self.root/"s8.sqlite", 8)
        self.assertEqual(report["migration_review"], 0)
        db = self.open(self.root/"s8.sqlite")
        self.assertFalse(db.execute("SELECT 1 FROM pending").fetchone())
        self.assertEqual(kernel.state(db)["mode"], "staging")


class Transfer(Fixture):
    def exported(self):
        self.tx("advance", actor=None, public=None, seconds=5)
        receipt = portable.export(self.db, self.root/"save.zip")
        return self.root/"save.zip", receipt

    def test_runtime_fingerprint_covers_behavior_members(self):
        path, receipt = self.exported()
        with ZipFile(path) as z:
            manifest = json.loads(z.read("manifest.json"))
            names = set(z.namelist())
        self.assertEqual(manifest["build"], portable.BUILD)
        self.assertEqual(receipt["runtime"], manifest["runtime"])
        self.assertEqual(manifest["runtime"], portable.fingerprint(manifest["digests"]))
        covered = {n for n in manifest["digests"] if portable.runtime_member(n)}
        self.assertTrue({"caldris.py", "engine/host.py", "engine/m61-schema.sql", "catalogues/m6-pins.json"} <= covered)
        self.assertFalse({"state.sqlite", "resume.json", "README.md", "dm/PROTOCOL.md"} & covered)
        self.assertEqual(covered, {n for n in names - {"manifest.json"} if portable.runtime_member(n)})
        self.assertEqual(manifest["runtime"]["members"], len(covered))
        changed = dict(manifest["digests"], **{"engine/m61-schema.sql": "0"*64})
        self.assertNotEqual(portable.fingerprint(changed), manifest["runtime"])

    def test_verified_restore_requires_trusted_digest(self):
        path, receipt = self.exported()
        good = portable.verified_restore(path, self.root/"a", receipt["sha256"])
        self.assertEqual((good["verified"], good["legacy"], good["resume"]), ("trusted-digest", False, receipt["resume"]))
        self.assertEqual(portable.verified_restore(path, self.root/"b", receipt)["runtime"], receipt["runtime"])
        cases = {
            "missing": None, "short": "ab", "wrong": "0"*64, "upper": receipt["sha256"].upper(),
            "malformed receipt": dict(receipt, extra=1),
            "receipt without resume": {k: v for k, v in receipt.items() if k != "resume"},
            "wrong resume": dict(receipt, resume=dict(receipt["resume"], seconds=9)),
            "wrong build": dict(receipt, build=portable.M61_BUILD),
            "wrong runtime": dict(receipt, runtime=dict(receipt["runtime"], sha256="0"*64)),
        }
        for name, trusted in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                portable.verified_restore(path, self.root/name, trusted)
            self.assertFalse((self.root/name).exists())
        with self.assertRaises(ValueError):
            portable.verified_restore(path, self.root/"a", receipt["sha256"])

    def test_altered_members_need_more_than_internal_consistency(self):
        path, receipt = self.exported()
        with ZipFile(path) as z:
            code = z.read("engine/timeline.py") + b"\n# altered\n"
        cases = {
            "redigested": dict(member="engine/timeline.py", data=code),
            "refingerprinted": dict(member="engine/timeline.py", data=code,
                                    manifest=lambda m: dict(m, runtime=portable.fingerprint(m["digests"]))),
            "traversal": dict(extra=("../escape.py", "x"), manifest=lambda m: dict(m, digests=dict(m["digests"], **{"../escape.py": portable.sha(b"x")}))),
            "legacy label": dict(manifest=lambda m: dict(m, build=portable.M61_BUILD)),
            "no fingerprint": dict(manifest=lambda m: {k: v for k, v in m.items() if k != "runtime"}),
        }
        for name, change in cases.items():
            bad = self.root/f"{name}.zip"
            rewrite(path, bad, **change)
            with self.subTest(name):
                with self.assertRaises(ValueError):
                    portable.verified_restore(bad, self.root/(name+"-1"), receipt["sha256"])
                if name != "refingerprinted":
                    # Even a digest taken from the altered archive itself is refused by the layout checks.
                    with self.assertRaises(ValueError):
                        portable.verified_restore(bad, self.root/(name+"-2"), portable.sha(bad.read_bytes()))
                self.assertFalse((self.root/(name+"-1")).exists() or (self.root/(name+"-2")).exists())
        # A self-consistent replacement passes only when its own digest is trusted. Trust is the caller's channel.
        alt = self.root/"refingerprinted.zip"
        self.assertEqual(portable.verified_restore(alt, self.root/"alt", portable.sha(alt.read_bytes()))["verified"], "trusted-digest")

    def test_verified_bytes_are_the_restored_bytes(self):
        path, receipt = self.exported()
        original = path.read_bytes()
        calls = []
        real = portable.restore

        def swap(src, destination):
            calls.append(type(src))
            path.write_bytes(b"replaced")  # A change on disk after the check cannot affect extraction.
            return real(src, destination)
        portable.restore = swap
        try:
            portable.verified_restore(path, self.root/"r", receipt["sha256"])
        finally:
            portable.restore = real
        self.assertEqual(calls, [io.BytesIO])
        db = kernel.connect(self.root/"r/state.sqlite")
        self.addCleanup(db.close)
        self.assertEqual(portable.validate(db), receipt["resume"])
        self.assertNotEqual(original, path.read_bytes())

    def test_legacy_checkpoint_and_no_activation(self):
        receipt = json.loads(CHECKPOINT.with_suffix(".receipt.json").read_text())
        out = subprocess.run([sys.executable, "-B", str(ROOT/"caldris.py"), "verify-restore", str(CHECKPOINT), str(self.root/"c"),
                              "@"+str(CHECKPOINT.with_suffix(".receipt.json"))], capture_output=True, text=True, check=True)
        result = json.loads(out.stdout)
        self.assertEqual((result["legacy"], result["runtime"], result["build"]), (True, None, portable.M61_BUILD))
        with self.assertRaisesRegex(ValueError, "incompatible foundation database"):
            kernel.connect(self.root/"c/state.sqlite")            # M8.2: a legacy schema 8 file needs migrate-m61
        db = kernel.connect(self.root/"c/state.sqlite", 8)
        self.addCleanup(db.close)
        with self.assertRaisesRegex(ValueError, "staging is paused"):
            kernel.transact(db, dict(id="go", expected_revision=0, actions=[dict(op="advance", seconds=1)]))
        self.assertEqual(kernel.state(db), receipt["resume"])
        low = json.loads(subprocess.run([sys.executable, "-B", str(ROOT/"caldris.py"), "restore", str(CHECKPOINT),
                                         str(self.root/"d")], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(low["verified"], "internal-consistency-only")


class HostBase(Fixture):
    def setUp(self):
        super().setUp()
        x = pack()
        x["route"][0]["direction"] = "both"
        world.install(self.db, x, catalogue=[origin(self.db)])
        doc = dict(draft(), origin=dict(id="fixture.origin", version=2), place=dict(id="a", version=1), spells=[],
                   gear=[dict(entry=ref("equipment"), count=1)])
        self.tx("edit_draft", actor="hero", changes=doc, public=None)
        self.tx("confirm_draft", actor="hero", draft_revision=kernel.state(self.db)["revision"], confirm=True, public=None)

class Host(HostBase):
    def test_one_call_turns_chain_on_returned_guard(self):
        opened = host.look(self.db, dict(viewer="hero"))
        self.assertEqual((opened["next"]["required"], opened["session"]["mode"]), (None, "synthetic"))
        guard = opened["context"]["guard"]
        seconds = opened["session"]["seconds"]
        for i in range(3):
            out = host.turn(self.db, dict(id=f"t{i}", guard=guard, viewer="hero", actions=[dict(op="advance", seconds=10)]))
            self.assertTrue(out["committed"] and not out["retry"])
            self.assertEqual(out["context"]["time"], seconds+10*(i+1))
            self.assertNotEqual(out["context"]["guard"], guard)
            guard = out["context"]["guard"]

    def test_retry_stale_and_permissions(self):
        guard = host.look(self.db, dict(viewer="hero"))["context"]["guard"]
        request = dict(id="walk", guard=guard, viewer="hero", actions=[dict(op="advance", seconds=7)])
        first = host.turn(self.db, request)
        state = kernel.state(self.db)
        retry = host.turn(self.db, request)
        self.assertTrue(retry["retry"])
        self.assertEqual(retry["receipt"], first["receipt"])
        self.assertEqual(kernel.state(self.db), state)
        stale = host.turn(self.db, dict(request, id="late"))
        self.assertFalse(stale["committed"])
        self.assertEqual(stale["guard"], scope.guard(self.db))
        conflict = host.turn(self.db, dict(request, guard=stale["guard"]))
        self.assertIn("conflicting retry", conflict["error"])
        dm = dict(op="milestone", id="meeting", basis="test")
        refused = host.turn(self.db, dict(id="m", guard=stale["guard"], actions=[dm]))
        self.assertIn("DM adjudication required", refused["error"])
        self.assertEqual(kernel.state(self.db), state)
        done = host.turn(self.db, dict(id="m", guard=stale["guard"], actions=[dm], adjudicate=True))
        self.assertTrue(done["committed"])
        self.assertTrue(self.db.execute("SELECT 1 FROM occurrence WHERE id='meeting'").fetchone())
        for bad in (dict(id="b", guard=None, actions=[]), dict(id="b", guard=scope.guard(self.db), actions=[], adjudicate="yes")):
            with self.assertRaises(ValueError):
                host.turn(self.db, bad)

    def test_pending_boundary_is_returned_without_extra_read(self):
        self.db.execute("INSERT INTO pending VALUES('continuation/x','continuation',?,NULL,?)",
                        (kernel.state(self.db)["seconds"], encode(dict(at=kernel.state(self.db)["seconds"]))))
        self.db.commit()
        out = host.turn(self.db, dict(id="go", guard=scope.guard(self.db), actions=[dict(op="advance", seconds=1)]))
        self.assertFalse(out["committed"])
        self.assertEqual(out["next"], dict(required="settle_pending", pending=[dict(id="continuation/x", kind="continuation")], more=False))

    def test_cli_turn_and_cold_look(self):
        portable.export(self.db, self.root/"s.zip")
        receipt = json.loads((self.root/"s.receipt.json").read_text())
        portable.verified_restore(self.root/"s.zip", self.root/"cold", receipt["sha256"])
        cli = [sys.executable, "-B", str(ROOT/"caldris.py"), "--db", str(self.root/"cold/state.sqlite")]
        opened = json.loads(subprocess.check_output(cli+["look", encode(dict(viewer="hero"))]))
        self.assertEqual(opened["session"], receipt["resume"])
        request = dict(id="c1", guard=opened["context"]["guard"], viewer="hero", actions=[dict(op="advance", seconds=3)])
        out = json.loads(subprocess.check_output(cli+["turn", encode(request)]))
        self.assertTrue(out["committed"])
        bad = subprocess.run(cli+["turn", encode(dict(request, id="c2"))], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertFalse(json.loads(bad.stdout)["committed"])


class Views(HostBase):
    def test_every_view_is_player_safe_with_text(self):
        for name, args in (("sheet", {}), ("spellbook", {}), ("inventory", {}), ("journal", {}), ("relationships", {}),
                           ("finances", {}), ("routes", {}), ("calendar", dict(calendar=pack()["calendar"][0]["id"]))):
            with self.subTest(name):
                out = views.view(self.db, dict(view=name, viewer="hero", args=args))
                self.assertEqual((out["audience"], out["view"], out["contract"]), ("player", name, 1))
                self.assertTrue(isinstance(out["text"], str) and out["text"])
                blob = encode(out)
                for secret in ("hidden", "truth", "motive"):
                    self.assertNotIn(secret, blob)
        self.assertIn("Level", views.view(self.db, dict(view="sheet", viewer="hero"))["text"])
        tree = views.view(self.db, dict(view="perk_tree", viewer="hero"))     # M8C: supported; tested in test_m8_perks
        self.assertEqual(tree["audience"], "player")
        self.assertTrue(tree["text"].startswith("Perk points available"))
        with self.assertRaisesRegex(ValueError, "Queued work"):
            views.view(self.db, dict(view="crafting_queues", viewer="hero"))
        with self.assertRaises(ValueError):
            views.view(self.db, dict(view="sheet", viewer="nobody"))
        self.assertEqual(set(views.catalogue()["views"]), set(views.VIEWS))

    def test_map_view_uses_viewer_disclosure(self):
        here = views.view(self.db, dict(view="map", viewer="hero", args=dict(layer="grid", items=["a"])))
        self.assertEqual((here["data"]["svg"], here["text"]), (None, "Place: " + world.item(self.db, "a")["name"]))
        blank = views.view(self.db, dict(view="map", viewer="hero", args=dict(layer="grid", items=["b"])))
        self.assertEqual((blank["data"]["svg"], blank["text"]), (None, "Nothing on this map is known yet."))
        with self.assertRaisesRegex(ValueError, "500"):
            views.view(self.db, dict(view="map", viewer="hero", args=dict(layer="grid", items=["a"] * 501)))
        for key in ("grid", "a"):
            self.dm("discover", viewer="hero", id=key, degree="surveyed", basis="survey")
        out = views.view(self.db, dict(view="map", viewer="hero", args=dict(layer="grid", items=["a"])))
        self.assertTrue(out["data"]["svg"].startswith("<svg"))
        self.assertEqual(out["text"], "Place: " + world.item(self.db, "a")["name"] + " (marked on the map)")

    def test_cli_text_fallback_and_read_only(self):
        cli = [sys.executable, "-B", str(ROOT/"caldris.py"), "--db", str(self.root/"db")]
        self.db.commit()
        before = kernel.state(self.db)
        text = subprocess.check_output(cli+["--text", "view", encode(dict(view="sheet", viewer="hero"))], text=True)
        self.assertIn("Level", text)
        self.assertFalse(text.lstrip().startswith("{"))
        self.assertEqual(kernel.state(self.db), before)


def legacy_pair(root):
    """A populated schema-7 save with two delivered milestones and a waiting decision, from the M6 reader."""
    old = root/"old"
    portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M6-staging.zip", old)
    x = pack()
    second = dict(x["milestone"][0], id="second", development="A second synthetic notice")
    x["milestone"].append(second)
    script = LEGACY.replace('[dict(op="milestone",id="meeting",basis="test"),dict(op="advance",seconds=90)]',
                            '[dict(op="milestone",id="meeting",basis="test"),dict(op="milestone",id="second",basis="test",prompt="Decide"),dict(op="advance",seconds=90)]')
    script = script.replace("portable.validate(db)", "assert kernel.state(db)['waiting'];portable.validate(db)")
    subprocess.run([sys.executable, "-B", "-c", script], input=json.dumps(x), cwd=old, text=True, check=True)
    return old/"fixture.sqlite"


class Corrective(HostBase):
    def review(self, db, key, rid, **extra):
        action = dict(op="settle_pending", id=rid, guard=scope.guard(db), basis="review",
                      classification="informational", evidence="Notice only", reviewer="dm", **extra)
        return dict(id=key, expected_revision=kernel.state(db)["revision"], actions=[action])

    def test_stale_rejection_returns_fresh_evidence_without_rebasing(self):
        self.dm("introduce", id="n")
        self.dm("attend", id="n", place="a", basis="At the square")
        opened = host.look(self.db, dict(viewer="hero"))
        self.assertEqual([p["id"] for p in opened["context"]["people"]], ["n"])
        old = opened["context"]["guard"]
        self.dm("attend", id="n", place="b", basis="Left for the other place")  # A material intervening change
        ask = dict(op="social_request", actor="hero", target="n", public=True, reason="Ask for directions", feasibility="acceptable")
        before = kernel.state(self.db)
        stale = host.turn(self.db, dict(id="ask", guard=old, viewer="hero", actions=[ask], adjudicate=True))
        self.assertEqual((stale["committed"], stale["rejected"], stale["readjudicate"]), (False, "stale", True))
        self.assertEqual(stale["context"]["people"], [])
        self.assertEqual(stale["context"]["guard"], stale["guard"])
        self.assertEqual(kernel.state(self.db), before)
        self.assertFalse(self.db.execute("SELECT 1 FROM transaction_log WHERE id='ask'").fetchone())
        invalid = host.turn(self.db, dict(id="ask2", guard=stale["guard"], viewer="hero", actions=[dict(op="no_such_op")]))
        self.assertEqual(invalid["rejected"], "invalid")
        self.assertNotIn("context", invalid)
        self.assertEqual(kernel.state(self.db), before)

    def test_unknown_viewer_rejected_before_mutation(self):
        before = kernel.state(self.db)
        with self.assertRaises(ValueError):
            host.turn(self.db, dict(id="x", guard=scope.guard(self.db), viewer="ghost", actions=[dict(op="advance", seconds=5)]))
        self.assertEqual(kernel.state(self.db), before)
        self.assertFalse(self.db.execute("SELECT 1 FROM transaction_log WHERE id='x'").fetchone())

    def test_post_commit_projection_failure_reports_the_commit(self):
        request = dict(id="w", guard=scope.guard(self.db), viewer="hero", actions=[dict(op="advance", seconds=5)])
        real = host._context

        def broken(*a):
            raise RuntimeError("projection unavailable")
        host._context = broken
        try:
            out = host.turn(self.db, request)
        finally:
            host._context = real
        self.assertEqual((out["committed"], out["context"], out["reconstruct"]), (True, None, "look"))
        self.assertEqual(out["context_error"], "projection unavailable")
        self.assertEqual(out["receipt"]["revision"], kernel.state(self.db)["revision"])
        again = host.turn(self.db, request)
        self.assertTrue(again["retry"])
        self.assertEqual(again["receipt"], out["receipt"])
        self.assertEqual(again["session"], kernel.state(self.db))
        self.assertIsNotNone(again["context"])

    def test_no_viewer_turn_reports_session(self):
        out = host.turn(self.db, dict(id="n0", guard=scope.guard(self.db), actions=[dict(op="advance", seconds=2)]))
        self.assertEqual(out["session"], kernel.state(self.db))
        self.assertEqual(out["context"], dict(guard=scope.guard(self.db)))

    def test_creator_view_before_confirmation(self):
        doc = dict(draft(), origin=dict(id="fixture.origin", version=2), place=dict(id="a", version=1), spells=[])
        self.tx("edit_draft", actor="newbie", changes=doc, public=None)
        self.db.commit()
        out = views.view(self.db, dict(view="creator", viewer="newbie"))
        self.assertEqual(out["data"]["draft_revision"], kernel.state(self.db)["revision"])
        self.assertTrue(out["text"])
        with self.assertRaises(ValueError):
            views.view(self.db, dict(view="sheet", viewer="newbie"))
        with self.assertRaises(ValueError):
            views.view(self.db, dict(view="creator", viewer="hero"))  # Confirmed: no open draft
        text = subprocess.check_output([sys.executable, "-B", str(ROOT/"caldris.py"), "--db", str(self.root/"db"), "--text", "view",
                                        encode(dict(view="creator", viewer="newbie"))], text=True)
        self.assertIn("draft", text.lower())

    def test_map_text_follows_disclosure(self):
        names = {k: world.item(self.db, k).get("name") for k in ("a", "b", "ab")}
        for key in ("grid", "a"):
            self.dm("discover", viewer="hero", id=key, degree="surveyed", basis="survey")
        self.dm("discover", viewer="hero", id="ab", degree="documented", facts=["connection"], basis="hearsay")
        partial = views.view(self.db, dict(view="map", viewer="hero", args=dict(layer="grid", items=["a", "b", "ab"])))
        self.assertIn(f"Route: {names['a']} to an unnamed place, distance unknown", partial["text"])
        self.assertNotIn(names["b"], encode(partial))
        for key in ("b", "ab"):
            self.dm("discover", viewer="hero", id=key, degree="surveyed", basis="survey")
        full = views.view(self.db, dict(view="map", viewer="hero", args=dict(layer="grid", items=["a", "b", "ab"])))
        route = world.item(self.db, "ab", "route")
        self.assertIn(f"{names['a']} to {names['b']}", full["text"])
        self.assertIn(f"{route['distance_m']:,} m", full["text"])
        self.assertNotIn("point", encode(full["data"]["known"]))
        self.assertNotIn("geometry", encode(full["data"]["known"]))


class MapWithoutGeometry(HostBase):
    """M7.2: names known but nothing drawable (the PG-0.3 opening state) yields text, not a refusal."""
    def test_names_without_positions_give_text(self):
        name = world.item(self.db, "a")["name"]  # The hero stands at a: name known, no surveyed position.
        for layer in ("grid", "no-such-layer"):
            out = views.view(self.db, dict(view="map", viewer="hero", args=dict(layer=layer, items=["a", "b", "ab"])))
            self.assertIsNone(out["data"]["svg"])
            self.assertEqual(out["text"], "Place: " + name)
            self.assertNotIn(world.item(self.db, "b")["name"], encode(out))
            self.assertNotIn("point", encode(out["data"]["known"]))

    def test_native_cli_map_names_only_and_drawable(self):
        cli = [sys.executable, "-B", str(ROOT/"caldris.py"), "--db", str(self.root/"db")]
        q = encode(dict(view="map", viewer="hero", args=dict(layer="grid", items=["a", "b", "ab"])))
        name = world.item(self.db, "a")["name"]
        self.db.commit()
        self.assertEqual(subprocess.check_output(cli+["--text", "view", q], text=True).strip(), "Place: " + name)
        self.assertIsNone(json.loads(subprocess.check_output(cli+["view", q], text=True))["data"]["svg"])
        bad = subprocess.run(cli+["view", encode(dict(view="map", viewer="hero", args=dict(layer="grid")))],
                             capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)  # Invalid input is still refused, not turned into an empty map.
        for key in ("grid", "a"):
            self.dm("discover", viewer="hero", id=key, degree="surveyed", basis="survey")
        self.db.commit()
        drawn = json.loads(subprocess.check_output(cli+["view", q], text=True))
        self.assertTrue(drawn["data"]["svg"].startswith("<svg"))
        self.assertEqual(drawn["text"], "Place: " + name + " (marked on the map)")


class LegacyOrdering(MigrationBase):
    def test_reviews_precede_waiting_decision_in_order(self):
        report = characters.migrate(legacy_pair(self.root), self.root/"up.sqlite", 7)
        self.assertEqual(report["migration_review"], 2)
        db = self.open(self.root/"up.sqlite")
        waiting, seconds = kernel.state(db)["waiting"], kernel.state(db)["seconds"]
        step = host.next_step(db)
        self.assertEqual((step["required"], step["then"], step["decision"]), ("settle_pending", "answer", waiting))
        self.assertEqual([r["id"] for r in step["pending"]], ["migration/meeting", "migration/second"])
        with self.assertRaisesRegex(ValueError, "pending private settlement"):
            kernel.transact(db, dict(id="a", expected_revision=kernel.state(db)["revision"],
                                     actions=[dict(op="answer", id=waiting, choice="x")]), dm=True)
        first = Corrective.review(self, db, "r1", "migration/meeting")
        out = kernel.transact(db, first, dm=True)
        self.assertEqual(kernel.transact(db, first, dm=True), out)
        self.assertEqual((kernel.state(db)["waiting"], kernel.state(db)["seconds"]), (waiting, seconds))
        self.assertEqual([r["id"] for r in host.next_step(db)["pending"]], ["migration/second"])
        portable.export(db, self.root/"mid.zip")
        portable.restore(self.root/"mid.zip", self.root/"mid")
        db = self.open(self.root/"mid/state.sqlite")
        kernel.transact(db, Corrective.review(self, db, "r2", "migration/second"), dm=True)
        self.assertEqual(host.next_step(db), dict(required="answer", decision=waiting, prompt="Decide"))   # QA-P2-11
        self.assertEqual(kernel.state(db)["seconds"], seconds)
        kernel.transact(db, dict(id="ans", expected_revision=kernel.state(db)["revision"],
                                 actions=[dict(op="answer", id=waiting, choice="x")]), dm=True)
        self.assertIsNone(kernel.state(db)["waiting"])
        portable.validate(db)

    def test_populated_m61_archive_verified_migration(self):
        legacy = self.root/"legacy.sqlite"
        src = self.legacy()
        reader = self.root/"m61"
        portable.restore(CHECKPOINT, reader)  # The M6.1 reader at 643a632, not this runtime
        subprocess.run([sys.executable, "-B", "caldris.py", "--db", str(src), "migrate-m6", str(legacy)], cwd=reader, check=True,
                       capture_output=True)
        subprocess.run([sys.executable, "-B", "caldris.py", "--db", str(legacy), "export", str(self.root/"old61.zip")],
                       cwd=reader, check=True, capture_output=True)
        archive, receipt_path = self.root/"old61.zip", self.root/"old61.receipt.json"
        receipt = json.loads(receipt_path.read_text())
        self.assertEqual(receipt["build"], portable.M61_BUILD)
        before = archive.read_bytes()
        with self.assertRaisesRegex(ValueError, "verify-migrate"):
            portable.verified_restore(archive, self.root/"plain", receipt)
        self.assertFalse((self.root/"plain").exists())
        for trusted in ("0"*64, dict(receipt, resume=dict(receipt["resume"], seconds=0))):
            with self.assertRaises(ValueError):
                portable.verified_migrate(archive, self.root/"bad.sqlite", trusted)
        self.assertFalse((self.root/"bad.sqlite").exists())
        out = json.loads(subprocess.check_output([sys.executable, "-B", str(ROOT/"caldris.py"), "verify-migrate", str(archive),
                                                  str(self.root/"m7.sqlite"), "@"+str(receipt_path)]))
        self.assertEqual((out["verified"], out["source_build"], out["migration_review"]), ("trusted-digest", portable.M61_BUILD, 1))
        self.assertEqual(archive.read_bytes(), before)
        self.assertEqual([p.name for p in self.root.iterdir() if p.name.startswith("tmp")], [])
        db = self.open(self.root/"m7.sqlite")
        kernel.transact(db, Corrective.review(self, db, "r", "migration/meeting"), dm=True)
        new = portable.export(db, self.root/"m7.zip")
        self.assertEqual(new["build"], portable.BUILD)
        self.assertFalse(portable.verified_restore(self.root/"m7.zip", self.root/"resumed", new)["legacy"])
        with self.assertRaisesRegex(ValueError, "M6 or M6.1"):
            portable.verified_migrate(self.root/"m7.zip", self.root/"again.sqlite", new)
