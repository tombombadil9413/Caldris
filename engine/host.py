"""M7 compact guarded host adapter. One read opens a session; one call commits a turn and returns its context.

This is a trusted DM interface over the existing transaction and projection code. It adds no game rules:
validation, dice, costs, time, scheduling and persistence remain in kernel.transact. Lower-level commands
stay available for unusual adjudication and debugging.
"""
import sqlite3

from . import kernel, scope, characters
from .resolution import fields, identifier, label, require

CONTRACT = 2
MALFORMED = (ValueError, LookupError, TypeError, AttributeError, ArithmeticError,
             sqlite3.IntegrityError, sqlite3.ProgrammingError, sqlite3.InterfaceError)
STALE = ("stale context", "stale revision", "stale private choice")
MIGRATION_NOTE = ("Remediation applies local features only. A still-owed consequence of another kind keeps this "
                  "save blocked; do not substitute a feature effect.")


def next_step(db):
    """The single legally actionable boundary before ordinary play can continue, if any."""
    s = kernel.state(db)
    if s["waiting"]:
        # QA-P2-11: the waiting decision's own player-visible prompt, read from its scheduled row, so a timed completion,
        # an exact retry and a cold look all carry it. A decision without a visible prompt projects only its ID.
        row = db.execute("SELECT prompt FROM scheduled WHERE id=? AND decision=1 AND visible=1", (s["waiting"],)).fetchone()
        prompt = {"prompt": row[0]} if row else {}
        # Only a migration review may precede a waiting legacy decision (M7 ordering exception).
        rows = [dict(id=r[0], kind=r[1]) for r in db.execute(
            "SELECT id,kind FROM pending WHERE kind='migration' ORDER BY at,id LIMIT 9")]
        if rows:
            return dict(required="settle_pending", pending=rows[:8], more=len(rows) > 8, then="answer",
                        decision=s["waiting"], **prompt, note=MIGRATION_NOTE)
        return dict(required="answer", decision=s["waiting"], **prompt)
    rows = [dict(id=r[0], kind=r[1]) for r in db.execute("SELECT id,kind FROM pending ORDER BY at,id LIMIT 9")]
    if rows:
        out = dict(required="settle_pending", pending=rows[:8], more=len(rows) > 8)
        if any(r["kind"] == "migration" for r in rows):
            out["note"] = MIGRATION_NOTE
        return out
    if db.execute("SELECT 1 FROM battle WHERE singleton=1 AND boundary_pending=1").fetchone():
        return dict(required="finish_round")
    return dict(required=None)


def _context(db, viewer, cached):
    if viewer is None:
        return dict(guard=scope.guard(db))
    return scope.context(db, viewer, cached)


def look(db, q):
    """Bounded cold or warm reconstruction: save identity, clock, scoped scene, guard and next boundary."""
    fields(q, (), ("viewer", "cached"))
    viewer = identifier(q["viewer"]) if "viewer" in q else None
    if viewer is not None:
        characters.load(db, viewer)
    return dict(contract=CONTRACT, session=kernel.state(db), context=_context(db, viewer, q.get("cached")),
                next=next_step(db))


def turn(db, q, rng=None):
    """Commit one intention and return outcome, changed context and next boundary in one round trip.

    The guard comes from the latest look or turn and supplies the expected revision. An exact retry of a
    committed request returns its original receipt with fresh context, never a new roll.

    Results are distinguished explicitly:
    * committed: the receipt is immutable. If the follow-up projection fails, context is null and
      reconstruct says to call look; the commit stands.
    * rejected "stale": the world changed since the guard. Fresh context is returned as evidence. The old
      intention is not rebased: re-adjudicate against the new context and send a new request id.
    * rejected "invalid": the request itself was refused. Nothing changed; correct it.
    """
    fields(q, ("id", "guard", "actions"), ("viewer", "adjudicate", "cached"))
    key = label(q["id"])
    require(isinstance(q["guard"], dict) and isinstance(q["guard"].get("revision"), int), "guard from look or turn required")
    adjudicate = q.get("adjudicate", False)
    require(adjudicate in (True, False), "adjudicate must be boolean")
    viewer = identifier(q["viewer"]) if "viewer" in q else None
    if viewer is not None:
        characters.load(db, viewer)  # Output-shaping inputs are validated before any mutation.
    request = dict(id=key, expected_revision=q["guard"]["revision"], guard=q["guard"], actions=q["actions"])
    prior = db.execute("SELECT revision FROM transaction_log WHERE id=?", (key,)).fetchone()
    try:
        result = kernel.transact(db, request, rng, dm=adjudicate)
    except MALFORMED as exc:   # rolled back in transact; a busy or damaged database is not the request's fault and still raises
        stale = str(exc) in STALE
        error = str(exc)
        if type(exc) is KeyError: error = f"missing field or unknown name: {exc.args[0]}"
        elif isinstance(exc, sqlite3.IntegrityError): error = f"an identifier is unknown or already used ({exc})"
        elif not isinstance(exc, ValueError): error = f"a value has the wrong type or form ({type(exc).__name__}: {exc})"
        out = dict(contract=CONTRACT, committed=False, rejected="stale" if stale else "invalid", error=error,
                   session=kernel.state(db), guard=scope.guard(db), next=next_step(db))
        if stale:
            out["readjudicate"] = True
            out["context"] = _context(db, viewer, None)
        return out
    out = dict(contract=CONTRACT, committed=True, retry=prior is not None, receipt=dict(id=key, **result))
    try:
        out.update(session=kernel.state(db), context=_context(db, viewer, q.get("cached")), next=next_step(db))
    except Exception as exc:  # The commit already happened. Never report it as rejected.
        out.update(context=None, context_error=str(exc) or type(exc).__name__, reconstruct="look")
    return out
