"""Standalone game loop over the frozen engine's guarded turn interface."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from typing import Protocol
from uuid import UUID

from engine import host, kernel


class Provider(Protocol):
    def propose(self, intent: str, state: dict) -> dict: ...
    def narrate(self, receipt: dict) -> dict: ...


class MockProvider:
    def propose(self, intent, state):
        if intent.strip().casefold() == "wait one minute":
            return {"op": "advance", "seconds": 60}
        return {"op": "unsupported"}

    def narrate(self, receipt):
        return {"phrase": "time_passed", "seconds": receipt["outcomes"][0]["seconds"]}


class Game:
    def __init__(self, save, provider=None):
        self.save = Path(save).resolve()
        self.journal = self.save.with_name(self.save.name + ".requests.sqlite")
        self.provider = provider if provider is not None else MockProvider()

    def state(self):
        with closing(kernel.connect(self.save)) as db:
            return kernel.state(db)

    def screen_state(self):
        """Read the clock and the last ten application turns from one snapshot."""
        with closing(kernel.connect(self.save)) as db:
            db.execute("BEGIN")
            state = kernel.state(db)
            rows = db.execute("""SELECT id, result FROM transaction_log
                                 WHERE id LIKE 'cai-%' ORDER BY revision DESC LIMIT 10""")
            history = [dict(id=row["id"], **json.loads(row["result"])) for row in rows]
            return state, history

    def _reserve(self, db, log, key, intent, revision):
        # Reserve the exact envelope durably before calling the engine.
        with log:
            log.execute("BEGIN IMMEDIATE")
            db.execute("BEGIN")
            snapshot = host.look(db, {})
            db.commit()
            state = snapshot["session"]
            identity = (state["save_uid"], key)
            previous = log.execute(
                "SELECT intent,revision,turn,error FROM request WHERE campaign=? AND id=?",
                identity).fetchone()
            if previous:
                old_intent, old_revision, turn, error = previous
                if (old_intent, old_revision) != (intent, revision):
                    return identity, None, "Request ID already used"
            else:
                turn, error = None, None
                if revision != state["revision"]:
                    error = "Campaign changed. Read the current state first."
                else:
                    proposal = self.provider.propose(intent, deepcopy(state))
                    if (type(proposal) is dict and set(proposal) == {"op", "seconds"}
                            and proposal["op"] == "advance" and type(proposal["seconds"]) is int
                            and proposal["seconds"] == 60):
                        turn = kernel.encode(dict(id="cai-" + key, actions=[proposal],
                                                  guard=snapshot["context"]["guard"]))
                    else:
                        error = "Unsupported proposal"
                log.execute("INSERT INTO request VALUES(?,?,?,?,?,?)",
                            (*identity, intent, revision, turn, error))
        return identity, turn, error

    def submit(self, key, intent, revision):
        """A UUID identifies one player intention across retries and restarts."""
        key = str(UUID(key))
        if not isinstance(intent, str) or len(intent) > 500 or type(revision) is not int:
            raise ValueError("Invalid request")
        with closing(kernel.connect(self.save)) as db, closing(sqlite3.connect(self.journal)) as log:
            log.execute("""CREATE TABLE IF NOT EXISTS request (
                campaign TEXT, id TEXT, intent TEXT, revision INTEGER,
                turn TEXT, error TEXT, PRIMARY KEY(campaign,id))""")
            identity, turn, error = self._reserve(db, log, key, intent, revision)
            if error:
                return {"status": "rejected", "error": error}
            envelope = json.loads(turn)
            result = host.turn(db, envelope)
            if not result["committed"]:
                error = result["error"]
                with log:
                    log.execute("UPDATE request SET error=? WHERE campaign=? AND id=?", (error, *identity))
                return {"status": "rejected", "error": error}

            row = db.execute("SELECT result FROM transaction_log WHERE id=?", (envelope["id"],)).fetchone()
            if row is None:
                raise RuntimeError("Missing engine receipt")
            receipt = dict(id=envelope["id"], **json.loads(row[0]))
            if receipt != result.get("receipt"):
                raise RuntimeError("Inconsistent engine receipt")
            response = {"status": "committed", "receipt": receipt}
            seconds = receipt["outcomes"][0]["seconds"]
            try:
                story = self.provider.narrate(deepcopy(receipt))
                verified = kernel.encode(story) == kernel.encode({"phrase": "time_passed", "seconds": seconds})
            except Exception:
                verified = False
            if verified:
                response["narration"] = f"{seconds} seconds passed."
            else:
                response["narration_error"] = "Narration unavailable or inconsistent with the receipt"
            return response
