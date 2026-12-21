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

Player-facing projection (fail closed): the save does not record what the player was shown for a transaction (the
host may have adjudicated it, and the log does not bind the route to the output), so a report never copies transaction
bodies or results. It identifies the last transaction exactly (revision, receipt digest, dice slots) for a developer
holding the save, and carries what the player saw only as the host-supplied `shown` text, labelled as such.

Storage is two files: the Markdown is written first and the JSON sidecar last, as the commit record. A replay verifies
both and rebuilds a missing or altered Markdown from the sidecar; it never acknowledges a report it cannot read back.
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
FORMAT = 2
COMMAND = re.compile(r"\A\s*report\s+bug\s*(?::(.*))?\Z", re.IGNORECASE | re.DOTALL)
STATUSES = ("unreviewed", "triaged", "duplicate", "resolved", "wontfix")
FIELDS = ("id", "message")
OPTIONAL = ("viewer", "inbox", "expected", "observed", "shown", "last_error", "host", "allow_ephemeral")
HOST_FIELDS = ("expected", "observed", "shown", "last_error", "host")
RUNTIME_FILES = ("caldris.py", "catalogues/reference-prices-v2.json", "catalogues/m6-pins.json")
REPORT_ID = re.compile(r"BR-[0-9a-f]{16}")


def route(message):
    """The parsed command, or None when the message is not a standalone `Report Bug` command (case-insensitive)."""
    if not isinstance(message, str):
        return None
    match = COMMAND.match(message)
    if not match:
        return None
    verbatim = match.group(1)
    text = (verbatim or "").strip()
    # The description is normalized only for routing and indexing; the player's exact words are kept separately.
    return {"description": text or None, "verbatim": verbatim if text else None}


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


def _transaction(db, row):
    """Exact identifiers of a transaction without its content. The body and result are never copied: the save does
    not record which of them the player was shown."""
    request = json.loads(row["request"])
    slots = [slot for (slot,) in db.execute("SELECT slot FROM dice WHERE action=? ORDER BY slot", (row["id"],))]
    return dict(revision=row["revision"], receipt_sha256=hashlib.sha256(row["id"].encode()).hexdigest(),
                actions=len(request.get("actions") or []), dice=[f"r{row['revision']}#{slot}" for slot in slots],
                content="withheld: the save does not record what the player was shown (see host-supplied `shown`)")


def capture(db_path, viewer=None):
    """Player-safe context from the save, read-only. Missing facts are recorded as missing, never guessed."""
    from engine import host, kernel
    db = _readonly(db_path)
    try:
        db.execute("BEGIN")
        s = kernel.state(db)
        context = dict(save_uid=s["save_uid"], revision=s["revision"], mode=s["mode"], seconds=s["seconds"])
        row = db.execute("SELECT id,revision,request FROM transaction_log ORDER BY revision DESC LIMIT 1").fetchone()
        context["last_transaction"] = _transaction(db, row) if row else None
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
            place = sheet.get("place")
            context["viewer"] = dict(id=viewer, place=dict(id=place["id"]) if isinstance(place, dict) and "id" in place else None)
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
    if meta["description_verbatim"] is not None:
        lines += ["Player's words (verbatim; the sidecar holds the exact text):", "",
                  "> " + meta["description_verbatim"].replace("\n", "\n> ")]
    else:
        lines.append("_None supplied. The issue is inferred from the last action and is unconfirmed._")
    for key, title in (("shown", "Shown to the player for the last action (host-supplied)"),
                       ("expected", "Expected (host-supplied)"), ("observed", "Observed (host-supplied)"),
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


def _paths(folder, report_id):
    """The two files of a report, contained in the inbox folder. The canonical ID is the only file-name input."""
    require(isinstance(report_id, str) and REPORT_ID.fullmatch(report_id), "invalid report id")
    pair = dict(markdown=folder / (report_id + ".md"), metadata=folder / (report_id + ".json"))
    for path in pair.values():
        require(path.parent == folder and not path.is_symlink(), "bug report path escapes the inbox")
    return pair


def _atomic(path, text):
    temp = path.with_name("." + path.name + ".partial")
    with open(temp, "w", encoding="utf-8") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def _sidecar(meta):
    return json.dumps(meta, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def _write(folder, meta):
    """Markdown first, sidecar last (the sidecar commits the report), then read both back. Returns verified paths."""
    paths = _paths(folder, meta["report_id"])
    texts = dict(markdown=_markdown(meta), metadata=_sidecar(meta))
    for key in ("markdown", "metadata"):
        _atomic(paths[key], texts[key])
    for key in ("markdown", "metadata"):
        require(paths[key].read_text(encoding="utf-8") == texts[key], "bug report read-back mismatch")
    return {k: str(v) for k, v in paths.items()}


def _reconcile(folder, meta):
    """Verify a stored report's two files; rebuild the Markdown from the sidecar when it is missing or differs.
    Returns (verified paths, whether a repair was made). Raises when the report cannot be verified."""
    paths = _paths(folder, meta["report_id"])
    require(paths["metadata"].read_text(encoding="utf-8") == _sidecar(meta), "bug report sidecar is not canonical")
    expected = _markdown(meta)
    present = paths["markdown"].read_text(encoding="utf-8") if paths["markdown"].is_file() else None
    if present == expected:
        return {k: str(v) for k, v in paths.items()}, False
    _atomic(paths["markdown"], expected)
    require(paths["markdown"].read_text(encoding="utf-8") == expected, "bug report read-back mismatch")
    return {k: str(v) for k, v in paths.items()}, True


def _text(value, limit=None):
    return isinstance(value, str) and (limit is None or len(value) <= limit)


def validate(meta):
    """Schema and canonical identity of a report, checked before any file is opened for it."""
    require(isinstance(meta, dict) and meta.get("format") == FORMAT, "not a Caldris bug report (format %d)" % FORMAT)
    keys = {"format", "report_id", "request_id", "request_digest", "status", "reported_at", "description",
            "description_verbatim", "description_inferred", "host_supplied", "runtime", "context", "clarifications",
            "triage"}
    require(keys <= set(meta) <= keys | {"storage"}, "bug report fields do not match the schema")
    require(_text(meta["request_id"], 200) and meta["request_id"], "invalid report request id")
    ctx = meta["context"]
    require(isinstance(ctx, dict) and _text(ctx.get("save_uid")) and isinstance(ctx.get("revision"), int),
            "invalid report context")
    require(meta["report_id"] == canonical_id(ctx["save_uid"], meta["request_id"]), "report id is not canonical")
    require(_text(meta["request_digest"]) and re.fullmatch(r"[0-9a-f]{64}", meta["request_digest"]), "invalid digest")
    require(meta["status"] in STATUSES and _text(meta["reported_at"]), "invalid report status")
    require(meta["description"] is None or _text(meta["description"]), "invalid description")
    require(meta["description_verbatim"] is None or _text(meta["description_verbatim"]), "invalid description")
    require(meta["description_inferred"] is (meta["description"] is None)
            and (meta["description"] is None) == (meta["description_verbatim"] is None), "inconsistent description")
    hs = meta["host_supplied"]
    require(isinstance(hs, dict) and set(hs) <= set(HOST_FIELDS) and all(_text(v) for v in hs.values()),
            "invalid host-supplied fields")
    rt = meta["runtime"]
    require(isinstance(rt, dict) and set(rt) == {"build", "schema", "fingerprint", "python"}, "invalid runtime")
    require(isinstance(meta["clarifications"], list) and all(
        isinstance(c, dict) and set(c) == {"id", "at", "text"} and all(_text(v) for v in c.values())
        for c in meta["clarifications"]), "invalid clarifications")
    require(isinstance(meta["triage"], list) and all(
        isinstance(t, dict) and set(t) == {"at", "status", "note"} and t["status"] in STATUSES
        and all(_text(v) for v in t.values()) for t in meta["triage"]), "invalid triage")
    require("storage" not in meta or _text(meta["storage"]), "invalid storage note")
    return meta


def canonical_id(save_uid, request_id):
    return "BR-" + hashlib.sha256(f"{save_uid}\0{request_id}".encode()).hexdigest()[:16]


def _load(folder, report_id):
    paths = _paths(folder, report_id)
    require(paths["metadata"].is_file(), "unknown bug report")
    meta = validate(json.loads(paths["metadata"].read_text(encoding="utf-8")))
    require(meta["report_id"] == report_id, "bug report sidecar names another report")
    return meta


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def report(db_path, q):
    """Capture and persist one report. Exact replay of the same request returns the same report, never a new one."""
    require(isinstance(q, dict) and set(FIELDS) <= set(q) and set(q) <= set(FIELDS) | set(OPTIONAL),
            "report-bug needs id and message (optional: " + ", ".join(OPTIONAL) + ")")
    require(isinstance(q["id"], str) and 0 < len(q["id"]) <= 200, "report request id required")
    parsed = route(q["message"])
    require(parsed is not None, "not a Report Bug command")
    host_supplied = {k: q[k] for k in HOST_FIELDS if k in q}
    require(all(isinstance(v, str) for v in host_supplied.values()), "host-supplied fields must be text")
    context = capture(db_path, q.get("viewer"))
    report_id = canonical_id(context["save_uid"], q["id"])
    request_digest = hashlib.sha256(_encode({k: v for k, v in q.items() if k != "inbox"}).encode()).hexdigest()
    folder, refusal = inbox_for(q, db_path)
    if folder is not None and _paths(folder, report_id)["metadata"].exists():
        meta = _load(folder, report_id)
        require(meta["request_digest"] == request_digest, "conflicting bug report retry")
        try:
            destination, repaired = _reconcile(folder, meta)
        except (OSError, ValueError) as exc:
            return _unsaved(meta, f"the stored report could not be verified: {exc}")
        return dict(saved=True, replay=True, repaired=repaired, report_id=report_id, status=meta["status"],
                    destination=destination,
                    message=f"Bug report {report_id} was already saved" + (" (its Markdown file was restored)" if repaired
                            else "") + "; no duplicate was created.")
    meta = dict(format=FORMAT, report_id=report_id, request_id=q["id"], request_digest=request_digest,
                status="unreviewed", reported_at=_now(), description=parsed["description"],
                description_verbatim=parsed["verbatim"], description_inferred=parsed["description"] is None, host_supplied=host_supplied,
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
    meta = validate(_portable_meta(q))
    folder, refusal = inbox_for(q, None)
    require(folder is not None, refusal or "no folder")
    if _paths(folder, meta["report_id"])["metadata"].exists():
        stored = _load(folder, meta["report_id"])
        require(stored["request_digest"] == meta["request_digest"], "conflicting bug report")
        destination, repaired = _reconcile(folder, stored)
        return dict(saved=True, replay=True, repaired=repaired, report_id=meta["report_id"], destination=destination)
    return dict(saved=True, replay=False, report_id=meta["report_id"], destination=_write(folder, meta))


def _portable_meta(q):
    """The metadata of a portable report; its Markdown is never trusted, only regenerated from validated metadata."""
    portable = q["portable"]
    return portable["metadata"] if isinstance(portable, dict) and "metadata" in portable else portable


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
    rows, invalid = [], []
    for path in sorted(folder.glob("BR-*.json")):
        try:
            meta = _load(folder, path.stem)
        except (OSError, ValueError, KeyError, TypeError) as exc:   # listed, never silently skipped or trusted
            invalid.append(dict(file=path.name, reason=str(exc)))
            continue
        if status in ("all", meta["status"]):
            rows.append(dict(report_id=meta["report_id"], status=meta["status"], reported_at=meta["reported_at"],
                             description=meta["description"], inferred=meta["description_inferred"],
                             save_uid=meta["context"]["save_uid"], revision=meta["context"]["revision"],
                             build=meta["runtime"]["build"], markdown=str(path.with_suffix(".md"))))
    rows.sort(key=lambda r: (r["reported_at"], r["report_id"]))
    return dict(folder=str(folder), status=status, count=len(rows), reports=rows, invalid=invalid)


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
    meta = validate(_portable_meta(q))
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
