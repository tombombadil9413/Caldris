"""M7 DM operational workload: the M6.1 command pattern versus the M7 adapter, both on the M7 runtime.

This compares call patterns, not engine versions. Two controls are reported separately:
* CLI timing runs use real system dice, so only dice-independent state is compared across paths.
* An in-process matched-draw control replays identical seeded draws through both patterns and compares
  every table (except the per-session cache stamp) and the receipts. Seeding is a test device only.

    python -B review/m7/workload.py WORKDIR [REPEATS]

Every engine call is a fresh CLI process, as a host would run it. Measures calls, request and response
bytes and local wall time per scenario. It does not measure model reasoning, transport or prose, and
it is not a ChatGPT host trial. Only synthetic fixtures are used.
"""
from pathlib import Path
import json, platform, sqlite3, statistics, subprocess, sys, time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/"tests")]
from engine import kernel, portable, author, world  # noqa: E402
from engine.kernel import encode  # noqa: E402
from test_m4 import records, draft, ref  # noqa: E402
from test_m6 import pack  # noqa: E402
from test_m61 import origin  # noqa: E402

CHECK = dict(op="character_check", actor="hero", attribute="INT", skill="Lore", modifier=0, dc=12,
             stakes="Recall the mill's history", public=True)
SOCIAL = dict(op="social_request", actor="hero", target="n", public=True, reason="Ask for directions",
              feasibility="acceptable")
SCENARIOS = {  # name: (actions, adjudicate)
    "skill_check": ([CHECK], False),
    "social_request": ([SOCIAL], True),
    "wait_minute": ([dict(op="advance", seconds=60)], False),
    "routine_day": ([dict(op="advance", seconds=86400)], False),
    "routine_week": ([dict(op="advance", seconds=604800)], False),
}


def fixture(work):
    db_path = work/"build.sqlite"
    kernel.init(db_path, True)
    db = kernel.connect(db_path)
    author.author_import(db, records())
    x = pack()
    x["route"][0]["direction"] = "both"
    world.install(db, x, catalogue=[origin(db)])

    def tx(action, dm=False):
        rev = kernel.state(db)["revision"]
        kernel.transact(db, dict(id=f"setup-{rev}", expected_revision=rev, actions=[action]), dm=dm)
    doc = dict(draft(), origin=dict(id="fixture.origin", version=2), place=dict(id="a", version=1), spells=[],
               gear=[dict(entry=ref("equipment"), count=1)])
    tx(dict(op="edit_draft", actor="hero", changes=doc))
    tx(dict(op="confirm_draft", actor="hero", draft_revision=kernel.state(db)["revision"], confirm=True))
    tx(dict(op="introduce", id="n"), True)
    tx(dict(op="attend", id="n", place="a", basis="Present at the square"), True)
    receipt = portable.export(db, work/"seed.zip")
    db.close()
    return work/"seed.zip", receipt


class Session:
    def __init__(self, slot):
        self.cli = [sys.executable, "-B", str(slot/"caldris.py"), "--db", str(slot/"state.sqlite")]
        self.calls = []

    def call(self, *args, ok=True, cli=None):
        argv = (cli or self.cli) + [a if isinstance(a, str) else encode(a) for a in args]
        start = time.perf_counter()
        p = subprocess.run(argv, capture_output=True, text=True)
        ms = 1000*(time.perf_counter()-start)
        out = p.stdout or p.stderr
        self.calls.append(dict(cmd=args[0], request_bytes=sum(len(a) for a in argv[len(cli or self.cli):]),
                               response_bytes=len(out), ms=ms, exit=p.returncode))
        assert (p.returncode == 0) == ok, (args[0], out[-300:])
        return json.loads(out)


def restore(seed, receipt, slot, verified):
    s = Session(slot)
    base = [sys.executable, "-B", str(ROOT/"caldris.py")]
    if verified:
        s.call("verify-restore", str(seed), str(slot), receipt["sha256"], cli=base)
    else:
        s.call("restore", str(seed), str(slot), cli=base)
    return s


def legacy_turn(s, key, actions, adjudicate, guard=None):
    """M6.1 pattern: read scope for the guard, commit, read scope again for the next scene."""
    if guard is None:
        guard = s.call("dm-scope", dict(viewer="hero"))["guard"]
    s.call("adjudicate" if adjudicate else "transact",
           dict(id=key, expected_revision=guard["revision"], guard=guard, actions=actions))
    return s.call("dm-scope", dict(viewer="hero"))["guard"]


def m7_turn(s, key, actions, adjudicate, guard):
    q = dict(id=key, guard=guard, viewer="hero", actions=actions)
    if adjudicate:
        q["adjudicate"] = True
    out = s.call("turn", q)
    return out["context"]["guard"]


DICE_DEPENDENT = {"dice", "transaction_log"}  # Rolled faces and the receipts that quote them


def dump(db, skip=()):
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: sorted(repr(tuple(r)) for r in db.execute(f"SELECT * FROM {t}")) for t in tables if t not in skip}


def state(slot, skip=("session_info",) + tuple(DICE_DEPENDENT)):
    db = sqlite3.connect(slot/"state.sqlite")
    try:
        import hashlib
        d = dump(db, skip)
        return (db.execute("SELECT revision,seconds FROM state").fetchone(),
                hashlib.sha256(repr(sorted(d.items())).encode()).hexdigest()[:16])
    finally:
        db.close()


def matched_draws(work, seed_zip, receipt):
    """Identical seeded draws through kernel.transact + scope.context versus host.turn; compare all state."""
    import random
    from engine import host, scope
    results = {}
    for name, (actions, adjudicate) in SCENARIOS.items():
        dumps, receipts = [], []
        base = work/f"matched-{name}"
        portable.verified_restore(seed_zip, base, receipt)  # One restore: both copies share the session epoch
        import shutil
        for path in ("m61_pattern", "m7_adapter"):
            slot = work/f"matched-{name}-{path}"
            shutil.copytree(base, slot)
            db = kernel.connect(slot/"state.sqlite")
            try:
                guard = scope.guard(db)
                rng = random.Random(7)
                if path == "m61_pattern":
                    out = kernel.transact(db, dict(id="t1", expected_revision=guard["revision"], guard=guard, actions=actions), rng, dm=adjudicate)
                    scope.context(db, "hero")
                else:
                    out = host.turn(db, dict(id="t1", guard=guard, viewer="hero", actions=actions, adjudicate=adjudicate), rng)["receipt"]
                    out = {k: v for k, v in out.items() if k != "id"}
                receipts.append(out)
                dumps.append(dump(db, ("session_info",)))
            finally:
                db.close()
        results[name] = dict(identical_tables=dumps[0] == dumps[1], identical_receipts=receipts[0] == receipts[1],
                             tables_compared=len(dumps[0]))
        assert results[name]["identical_tables"] and results[name]["identical_receipts"], name
    return results


def run(work, repeats):
    work = Path(work)
    assert not work.exists()
    work.mkdir(parents=True)
    seed, receipt = fixture(work)
    rows = {}

    def record(name, path, s, slot):
        rows.setdefault(name, {}).setdefault(path, []).append(dict(calls=len(s.calls), request_bytes=sum(c["request_bytes"] for c in s.calls),
                                                                     response_bytes=sum(c["response_bytes"] for c in s.calls),
                                                                     ms=sum(c["ms"] for c in s.calls), commands=[c["cmd"] for c in s.calls],
                                                                     end=state(slot)))
    for i in range(repeats):
        # Cold reconstruction in a new chat.
        for path, verified in (("m61", False), ("m7", True)):
            slot = work/f"cold-{path}-{i}"
            s = restore(seed, receipt, slot, verified)
            s.call("dm-scope" if path == "m61" else "look", dict(viewer="hero"))
            record("cold_resume", path, s, slot)
        for name, (actions, adjudicate) in SCENARIOS.items():
            for path in ("m61", "m7"):
                slot = work/f"{name}-{path}-{i}"
                warm = restore(seed, receipt, slot, path == "m7")
                guard = (warm.call("dm-scope", dict(viewer="hero")) if path == "m61" else warm.call("look", dict(viewer="hero"))["context"])["guard"]
                s = Session(slot)  # Count the steady-state turn only: the previous turn supplied the scene.
                if path == "m61":
                    legacy_turn(s, "t1", actions, adjudicate, guard)
                else:
                    m7_turn(s, "t1", actions, adjudicate, guard)
                record(name, path, s, slot)
        # Lost result, then exact retry.
        for path in ("m61", "m7"):
            slot = work/f"retry-{path}-{i}"
            warm = restore(seed, receipt, slot, path == "m7")
            guard = warm.call("dm-scope", dict(viewer="hero"))["guard"]
            s = Session(slot)
            q = dict(id="lost", guard=guard, actions=[CHECK])
            if path == "m61":
                q = dict(q, expected_revision=guard["revision"])
                s.call("transact", q)
                s.call("transact", q)
                s.call("dm-scope", dict(viewer="hero"))
            else:
                q["viewer"] = "hero"
                first = s.call("turn", q)
                again = s.call("turn", q)
                assert again["retry"] and again["receipt"] == first["receipt"]
            record("lost_result_retry", path, s, slot)
        # Stale guard: recover and commit.
        for path in ("m61", "m7"):
            slot = work/f"stale-{path}-{i}"
            warm = restore(seed, receipt, slot, path == "m7")
            guard = warm.call("dm-scope", dict(viewer="hero"))["guard"]
            warm.call("transact", dict(id="other", expected_revision=guard["revision"], guard=guard, actions=[dict(op="advance", seconds=1)]))
            s = Session(slot)
            if path == "m61":
                s.call("transact", dict(id="t", expected_revision=guard["revision"], guard=guard, actions=[CHECK]), ok=False)
                fresh = s.call("dm-scope", dict(viewer="hero"))["guard"]
                s.call("transact", dict(id="t2", expected_revision=fresh["revision"], guard=fresh, actions=[CHECK]))
                s.call("dm-scope", dict(viewer="hero"))
            else:
                out = s.call("turn", dict(id="t", guard=guard, viewer="hero", actions=[CHECK]), ok=False)
                assert out["rejected"] == "stale" and out["context"]["guard"] == out["guard"]
                # Re-adjudicated from the returned context under a new id; the old intention is not rebased.
                s.call("turn", dict(id="t2", guard=out["context"]["guard"], viewer="hero", actions=[CHECK]))
            record("stale_guard_recovery", path, s, slot)
        # Stable dialogue: confirm cached scene is current.
        for path in ("m61", "m7"):
            slot = work/f"dialogue-{path}-{i}"
            warm = restore(seed, receipt, slot, path == "m7")
            ctx = warm.call("dm-scope", dict(viewer="hero"))
            s = Session(slot)
            if path == "m61":
                s.call("dm-scope", dict(viewer="hero", cached=ctx["cache"]))
            else:
                s.call("look", dict(viewer="hero", cached=ctx["cache"]))
            record("stable_dialogue_check", path, s, slot)
        # A whole short session: cold resume plus three ordinary turns, every call counted.
        for path in ("m61", "m7"):
            slot = work/f"session-{path}-{i}"
            s = restore(seed, receipt, slot, path == "m7")
            if path == "m61":
                guard = s.call("dm-scope", dict(viewer="hero"))["guard"]
                for n, a in enumerate((CHECK, dict(op="advance", seconds=60), CHECK)):
                    guard = legacy_turn(s, f"s{n}", [a], False, guard)
            else:
                guard = s.call("look", dict(viewer="hero"))["context"]["guard"]
                for n, a in enumerate((CHECK, dict(op="advance", seconds=60), CHECK)):
                    guard = m7_turn(s, f"s{n}", [a], False, guard)
            record("session_resume_and_three_turns", path, s, slot)
        slot = work/f"view-{i}"
        warm = restore(seed, receipt, slot, True)
        s = Session(slot)
        s.call("view", dict(view="sheet", viewer="hero"))
        record("player_sheet_view", "m7", s, slot)

    def summary(samples):
        ms = sorted(x["ms"] for x in samples)
        p95 = ms[min(len(ms)-1, int(round(0.95*(len(ms)-1))))]
        first = samples[0]
        assert all(x["calls"] == first["calls"] and x["commands"] == first["commands"] for x in samples)
        return dict(n=len(samples), calls=first["calls"], commands=first["commands"],
                    request_bytes=statistics.median(x["request_bytes"] for x in samples),
                    response_bytes=statistics.median(x["response_bytes"] for x in samples),
                    median_ms=round(statistics.median(ms), 1), p95_ms=round(p95, 1), end_state=sorted({tuple(x["end"]) for x in samples}))
    result = {name: {path: summary(v) for path, v in paths.items()} for name, paths in rows.items()}
    for name, paths in result.items():
        if len(paths) == 2:
            paths["same_revision_clock_and_dice_independent_state"] = paths["m61"]["end_state"] == paths["m7"]["end_state"]
            assert paths["same_revision_clock_and_dice_independent_state"], name
    return dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version, platform=platform.platform(),
                repeats=repeats, seed_sha256=receipt["sha256"], runtime=receipt["runtime"],
                measures="cold CLI process per call, M7 runtime for both command patterns; local only",
                end_state="(revision, seconds) and a digest of every table except session_info, dice and transaction_log",
                scenarios=result, matched_draw_control=matched_draws(work, seed, receipt))


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10), indent=2))
