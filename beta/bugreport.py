"""Beta 0.1 in-game bug reporting (issue #19). A host-level support feature, independent of gameplay.

It lives outside engine/ on purpose: it is not part of the mechanical runtime, its runtime fingerprint, or any save
archive, so adding it changes no save layout and no rule.

`Report Bug` (or `Report Bug: <description>`) captures the most recent gameplay context into one uniquely identified
Markdown report with a JSON sidecar, in a configured persistent inbox folder. Reporting never touches the save: the
database is opened read-only, no dice are drawn, no time passes, no turn is consumed and a pending decision or
settlement is left exactly as it was. Nothing here triages, fixes or publishes anything.

Inbox resolution, first match wins (the folder must already exist; nothing is created silently):
  1. the request's `inbox` (a host folder mapping, e.g. a ChatGPT Library or other persistent folder);
  2. the CALDRIS_BUG_INBOX environment variable;
  3. CALDRIS_BETA_WORKSPACE/bug-reports (the private Beta 0.1 campaign workspace; the canonical location).
Refused destinations: none configured, the source tree, the save's own folder, or temporary storage unless the request
explicitly sets `allow_ephemeral` (for tests; the report then says so). On any refusal or write failure the response
says the report was NOT saved and returns a portable report that `report-bug-file` can persist later.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sqlite3
import tempfile

from engine.resolution import require

ROOT = Path(__file__).resolve().parents[1]
FORMAT = 1
COMMAND = re.compile(r"\A\s*report\s+bug\s*(?::(.*))?\Z", re.IGNORECASE | re.DOTALL)
STATUSES = ("unreviewed", "triaged", "duplicate", "resolved", "wontfix")
FIELDS = ("id", "message")
OPTIONAL = ("viewer", "inbox", "expected", "observed", "last_error", "host", "allow_ephemeral")
RUNTIME_FILES = ("caldris.py", "catalogues/reference-prices-v2.json", "catalogues/m6-pins.json")
SCAN = 50   # transactions searched back for the latest fully public player action


def route(message):
    """The parsed command, or None when the message is not a standalone `Report Bug` command (case-insensitive)."""
    if not isinstance(message, str):
        return None
    match = COMMAND.match(message)
    if not match:
        return None
    text = (match.group(1) or "").strip()
    return {"description": text or None}


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def runtime():
    """Build, schema and runtime fingerprint of the running code (the same members a save export fingerprints)."""
    from engine import portable
    files = sorted((ROOT / "engine").glob("*.py")) + sorted((ROOT / "engine").glob("*.sql")) + [ROOT / n for n in RUNTIME_FILES]
    digests = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.exists()}
    return dict(build=portable.BUILD, schema=11, fingerprint=portable.fingerprint(digests)["sha256"],
                python=platform.python_version())


def _readonly(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=8, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("pragma query_only=on")
    return db


def _public(request):
    """A transaction whose every action is a player action marked public: what the player was shown."""
    from engine.kernel import dm_actions
    dm = dm_actions()
    actions = request.get("actions") or []
    return bool(actions) and all(isinstance(a, dict) and a.get("public") is True and a.get("op") not in dm
                                 for a in actions)


def _transaction(db, row):
    request = json.loads(row["request"])
    dice = [f"{row['id']}#{slot}" for (slot,) in db.execute("SELECT slot FROM dice WHERE action=? ORDER BY slot", (row["id"],))]
    out = dict(receipt=row["id"], revision=row["revision"], dice=dice)
    if _public(request):
        out.update(visibility="public", actions=request["actions"], result=json.loads(row["result"]))
    else:
        out.update(visibility="withheld (DM adjudication or a non-public action)")
    return out


def capture(db_path, viewer=None):
    """Player-safe context from the save, read-only. Missing facts are recorded as missing, never guessed."""
    from engine import host, kernel
    db = _readonly(db_path)
    try:
        db.execute("BEGIN")
        s = kernel.state(db)
        context = dict(save_uid=s["save_uid"], revision=s["revision"], mode=s["mode"], seconds=s["seconds"])
        rows = db.execute("SELECT id,revision,request,result FROM transaction_log ORDER BY revision DESC LIMIT ?",
                          (SCAN,)).fetchall()
        context["last_transaction"] = _transaction(db, rows[0]) if rows else None
        public = next((r for r in rows if _public(json.loads(r["request"]))), None)
        context["last_public_action"] = _transaction(db, public) if public else None
        step = host.next_step(db)
        boundary = {"required": step.get("required")}
        if step.get("required") == "answer":
            boundary["decision"] = step.get("decision")
            if "prompt" in step:
                boundary["prompt"] = step["prompt"]
        elif step.get("required") == "settle_pending":
            boundary["note"] = "a private settlement is pending (details withheld)"
        context["pending_boundary"] = boundary
        if viewer is not None:
            from engine import characters
            sheet = characters.load(db, viewer)
            context["viewer"] = dict(id=viewer, place=sheet.get("place"))
        db.execute("ROLLBACK")
    finally:
        db.close()
    return context


def inbox_for(q, db_path):
    """The verified persistent inbox folder, or a refusal reason."""
    chosen = q.get("inbox") or os.environ.get("CALDRIS_BUG_INBOX")
    if not chosen and os.environ.get("CALDRIS_BETA_WORKSPACE"):
        chosen = str(Path(os.environ["CALDRIS_BETA_WORKSPACE"]) / "bug-reports")
    if not chosen:
        return None, "no persistent bug-report folder is configured"
    folder = Path(chosen).expanduser().resolve()
    if not folder.is_dir():
        return None, f"configured bug-report folder does not exist: {folder}"
    if folder == ROOT or ROOT in folder.parents:
        return None, "the bug-report folder must be outside the Caldris source tree"
    if db_path is not None and folder == Path(db_path).resolve().parent:
        return None, "the bug-report folder must be separate from the save's folder"
    if ephemeral(folder) and q.get("allow_ephemeral") is not True:
        return None, "the configured folder is temporary storage, which does not persist"
    return folder, None


def ephemeral_roots():
    """Folders known not to persist: the system temporary folder and, on a ChatGPT host, the per-chat sandbox folder
    /mnt/data (cleared when the chat's sandbox expires). CALDRIS_EPHEMERAL_ROOTS adds more (os.pathsep-separated)."""
    roots = [Path(tempfile.gettempdir()), Path("/mnt/data")]
    roots += [Path(p) for p in os.environ.get("CALDRIS_EPHEMERAL_ROOTS", "").split(os.pathsep) if p]
    return [r.resolve() for r in roots]


def ephemeral(folder):
    folder = Path(folder).resolve()
    return any(folder == r or r in folder.parents for r in ephemeral_roots())


def _markdown(meta):
    lines = [f"# Bug report {meta['report_id']}", "",
             f"- Status: {meta['status']}", f"- Reported (UTC): {meta['reported_at']}",
             f"- Build: {meta['runtime']['build']} · schema {meta['runtime']['schema']} · runtime "
             f"`{meta['runtime']['fingerprint'][:16]}` · Python {meta['runtime']['python']}",
             f"- Save: `{meta['context']['save_uid']}` at revision {meta['context']['revision']} "
             f"({meta['context']['mode']}), in-world second {meta['context']['seconds']}"]
    if meta.get("storage"):
        lines.append(f"- Storage: {meta['storage']}")
    lines += ["", "## Description", ""]
    if meta["description"] is not None:
        lines += ["Player's words (verbatim):", "", "> " + meta["description"].replace("\n", "\n> ")]
    else:
        lines.append("_None supplied. The issue is inferred from the last action and is unconfirmed._")
    for key, title in (("expected", "Expected (host-supplied)"), ("observed", "Observed (host-supplied)"),
                       ("last_error", "Last rejected request error (host-supplied)")):
        if key in meta["host_supplied"]:
            lines += ["", f"## {title}", "", str(meta["host_supplied"][key])]
    ctx = meta["context"]
    lines += ["", "## Context", "", "```json", json.dumps(ctx, indent=1, sort_keys=True, ensure_ascii=False), "```"]
    for c in meta["clarifications"]:
        lines += ["", f"## Clarification {c['id']} ({c['at']})", "", "> " + c["text"].replace("\n", "\n> ")]
    for t in meta["triage"]:
        lines += ["", f"## Triage ({t['at']}): {t['status']}", "", t["note"]]
    lines += ["", "_Reporting changed nothing in the save. Facts not listed above were not available._", ""]
    return "\n".join(lines)


def _write(folder, meta):
    """Atomic write of the sidecar and Markdown, then read back and compare. Returns the verified paths."""
    base = folder / meta["report_id"]
    pairs = ((base.with_suffix(".json"), json.dumps(meta, indent=1, sort_keys=True, ensure_ascii=False) + "\n"),
             (base.with_suffix(".md"), _markdown(meta)))
    for path, text in pairs:
        temp = path.with_name("." + path.name + ".partial")
        with open(temp, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    for path, text in pairs:
        require(path.read_text(encoding="utf-8") == text, "bug report read-back mismatch")
    return dict(markdown=str(pairs[1][0]), metadata=str(pairs[0][0]))


def _load(folder, report_id):
    require(isinstance(report_id, str) and re.fullmatch(r"BR-[0-9a-f]{16}", report_id), "invalid report id")
    path = folder / (report_id + ".json")
    require(path.is_file(), "unknown bug report")
    return json.loads(path.read_text(encoding="utf-8"))


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def report(db_path, q):
    """Capture and persist one report. Exact replay of the same request returns the same report, never a new one."""
    require(isinstance(q, dict) and set(FIELDS) <= set(q) and set(q) <= set(FIELDS) | set(OPTIONAL),
            "report-bug needs id and message (optional: " + ", ".join(OPTIONAL) + ")")
    require(isinstance(q["id"], str) and 0 < len(q["id"]) <= 200, "report request id required")
    parsed = route(q["message"])
    require(parsed is not None, "not a Report Bug command")
    host_supplied = {k: q[k] for k in ("expected", "observed", "last_error", "host") if k in q}
    require(all(isinstance(v, str) for v in host_supplied.values()), "host-supplied fields must be text")
    context = capture(db_path, q.get("viewer"))
    report_id = "BR-" + hashlib.sha256(f"{context['save_uid']}\0{q['id']}".encode()).hexdigest()[:16]
    request_digest = hashlib.sha256(_encode({k: v for k, v in q.items() if k != "inbox"}).encode()).hexdigest()
    folder, refusal = inbox_for(q, db_path)
    if folder is not None and (folder / (report_id + ".json")).exists():
        meta = _load(folder, report_id)
        require(meta["request_digest"] == request_digest, "conflicting bug report retry")
        return dict(saved=True, replay=True, report_id=report_id, status=meta["status"],
                    destination=dict(markdown=str(folder / (report_id + ".md")), metadata=str(folder / (report_id + ".json"))),
                    message=f"Bug report {report_id} was already saved; no duplicate was created.")
    meta = dict(format=FORMAT, report_id=report_id, request_id=q["id"], request_digest=request_digest,
                status="unreviewed", reported_at=_now(), description=parsed["description"],
                description_inferred=parsed["description"] is None, host_supplied=host_supplied,
                runtime=runtime(), context=context, clarifications=[], triage=[])
    if folder is not None and q.get("allow_ephemeral") is True:
        if ephemeral(folder):
            meta["storage"] = "temporary folder, explicitly allowed (not persistent)"
    if folder is None:
        return _unsaved(meta, refusal)
    try:
        destination = _write(folder, meta)
    except (OSError, ValueError) as exc:
        return _unsaved(meta, f"could not write the bug-report folder: {exc}")
    return dict(saved=True, replay=False, report_id=report_id, status="unreviewed", destination=destination,
                message=f"Bug report {report_id} saved to {destination['markdown']}. Play can continue.")


def _unsaved(meta, reason):
    return dict(saved=False, report_id=meta["report_id"], reason=reason,
                message=f"Bug report {meta['report_id']} was NOT saved: {reason}. Keep the portable report below "
                        "and file it with report-bug-file once a persistent folder is available.",
                portable=dict(metadata=meta, markdown=_markdown(meta)))


def file_portable(q):
    """Persist a portable report returned by a failed report-bug. Idempotent; refuses a changed report."""
    require(isinstance(q, dict) and "portable" in q, "portable report required")
    meta = q["portable"]["metadata"] if isinstance(q["portable"], dict) and "metadata" in q["portable"] else q["portable"]
    require(isinstance(meta, dict) and meta.get("format") == FORMAT, "not a Caldris bug report")
    folder, refusal = inbox_for(q, None)
    require(folder is not None, refusal or "no folder")
    existing = folder / (meta["report_id"] + ".json")
    if existing.exists():
        require(_load(folder, meta["report_id"])["request_digest"] == meta["request_digest"], "conflicting bug report")
        return dict(saved=True, replay=True, report_id=meta["report_id"])
    return dict(saved=True, replay=False, report_id=meta["report_id"], destination=_write(folder, meta))


def clarify(q):
    """Append a later player clarification, verbatim, to an existing report. Idempotent by clarification id."""
    require(isinstance(q, dict) and {"report", "id", "text"} <= set(q), "report, id and text required")
    folder, refusal = inbox_for(q, None)
    require(folder is not None, refusal or "no folder")
    meta = _load(folder, q["report"])
    require(isinstance(q["text"], str) and q["text"].strip(), "clarification text required")
    for c in meta["clarifications"]:
        if c["id"] == q["id"]:
            require(c["text"] == q["text"], "conflicting clarification retry")
            return dict(saved=True, replay=True, report_id=meta["report_id"])
    meta["clarifications"].append(dict(id=str(q["id"]), at=_now(), text=q["text"]))
    return dict(saved=True, replay=False, report_id=meta["report_id"], destination=_write(folder, meta))


def index(q):
    """List reports for review, oldest first; filter by status (default: unreviewed). Read-only."""
    q = q or {}
    folder, refusal = inbox_for(q, None)
    require(folder is not None, refusal or "no folder")
    status = q.get("status", "unreviewed")
    require(status == "all" or status in STATUSES, "unknown status")
    rows = []
    for path in sorted(folder.glob("BR-*.json")):
        meta = json.loads(path.read_text(encoding="utf-8"))
        if status in ("all", meta["status"]):
            rows.append(dict(report_id=meta["report_id"], status=meta["status"], reported_at=meta["reported_at"],
                             description=meta["description"], inferred=meta["description_inferred"],
                             save_uid=meta["context"]["save_uid"], revision=meta["context"]["revision"],
                             build=meta["runtime"]["build"], markdown=str(path.with_suffix(".md"))))
    rows.sort(key=lambda r: (r["reported_at"], r["report_id"]))
    return dict(folder=str(folder), status=status, count=len(rows), reports=rows)


def mark(q):
    """Reviewer triage, separate from reporting: record a status change with a note."""
    require(isinstance(q, dict) and {"report", "status", "note"} <= set(q), "report, status and note required")
    require(q["status"] in STATUSES, "unknown status")
    folder, refusal = inbox_for(q, None)
    require(folder is not None, refusal or "no folder")
    meta = _load(folder, q["report"])
    meta["status"] = q["status"]
    meta["triage"].append(dict(at=_now(), status=q["status"], note=str(q["note"])))
    return dict(report_id=meta["report_id"], status=meta["status"], destination=_write(folder, meta))


def export_portable(q):
    """Write a portable report to a folder for the player to download (the fallback where no persistent folder is
    writable, e.g. a ChatGPT chat). This is an export, not persistence, and says so."""
    require(isinstance(q, dict) and {"portable", "folder"} <= set(q), "portable report and folder required")
    meta = q["portable"]["metadata"] if isinstance(q["portable"], dict) and "metadata" in q["portable"] else q["portable"]
    require(isinstance(meta, dict) and meta.get("format") == FORMAT, "not a Caldris bug report")
    folder = Path(q["folder"]).expanduser().resolve()
    require(folder.is_dir(), "export folder does not exist")
    require(not (folder == ROOT or ROOT in folder.parents), "the export folder must be outside the Caldris source tree")
    paths = _write(folder, meta)
    return dict(exported=True, persisted=False, report_id=meta["report_id"], files=paths,
                message=f"Bug report {meta['report_id']} was exported for download. It is NOT stored persistently: "
                        "download both files and keep them in your own persistent storage.")


def host_check(q):
    """Show the inbox this host would use and demonstrate one write and read-back there. A local write proves only that
    this folder is writable now; persistence across chats or sessions depends on the host and is not claimed."""
    q = q or {}
    chosen = q.get("inbox") or os.environ.get("CALDRIS_BUG_INBOX") or (
        str(Path(os.environ["CALDRIS_BETA_WORKSPACE"]) / "bug-reports") if os.environ.get("CALDRIS_BETA_WORKSPACE") else None)
    folder, refusal = inbox_for(q, q.get("db"))
    out = dict(configured=chosen, usable=folder is not None, reason=refusal,
               ephemeral=bool(chosen) and ephemeral(chosen), runtime=runtime(),
               note="A local write proves only that this folder is writable now. Persistence across chats, sessions "
                    "or restores depends on the host and must be shown by reading a report back in a new session.")
    if folder is None:
        out["fallback"] = "report-bug returns a portable report; use report-bug-export to give the player the files"
        return out
    probe = folder / f".caldris-host-check-{os.getpid()}"
    text = "caldris host check " + _now()
    try:
        probe.write_text(text, encoding="utf-8")
        out["write_verified"] = probe.read_text(encoding="utf-8") == text
    except OSError as exc:
        out.update(usable=False, write_verified=False, reason=f"write failed: {exc}")
    finally:
        try:
            probe.unlink()
        except OSError:
            pass
    out["existing_reports"] = len(list(folder.glob("BR-*.json"))) if out["usable"] else 0
    return out
