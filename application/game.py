"""Standalone game loop over the frozen engine's guarded turn interface."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from typing import Protocol
from uuid import UUID

from engine import host, kernel, world
from application import evening, exploration, journey, language, opening, play_view, scene_actions
from application.luna import Luna, LunaTurn
from application.decision import narration, player_actions


REQUEST_SCHEMA = """CREATE TABLE IF NOT EXISTS request (
                campaign TEXT, id TEXT, intent TEXT, revision INTEGER,
                turn TEXT, error TEXT, PRIMARY KEY(campaign,id))"""


class Provider(Protocol):
    def propose(self, intent: str, state: dict) -> dict: ...
    def narrate(self, receipt: dict) -> dict: ...


class MockProvider:
    def propose(self, intent, state):
        actions = player_actions(intent, state)
        return actions[0] if actions else {"op": "unsupported"}

    def narrate(self, receipt):
        return narration(receipt)[0]


class Game:
    def __init__(self, save, provider=None, *, hollow=False, session_play=False, interpreter: language.Interpreter | Luna | None = None):
        self.interpreter = interpreter
        self.hollow = hollow
        self.session_play = session_play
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
            if self.hollow:
                state["opening"] = opening.project(db, language=self.interpreter is not None, evening=self.session_play)
                if isinstance(self.interpreter, Luna):
                    state["opening"]["hosted_model"] = "GPT-6 Luna · High"
            state["next"] = host.next_step(db)
            rows = db.execute("""SELECT id, request, result FROM transaction_log
                                 WHERE id LIKE 'cai-%' ORDER BY revision DESC LIMIT 10""")
            history = []
            observations = {}
            for row in rows:
                first = json.loads(row["request"])["actions"][0]
                if first["op"] == "journal_entry" and first.get("viewer") == "pc":
                    observations[row["id"]] = first["observed"]
                title = opening.action_title(first)
                if self.interpreter is not None and first["op"] == "travel":
                    title = world.item(db, first["route"], "route")["name"]
                history.append((title, dict(id=row["id"], **json.loads(row["result"]))))
            if self.hollow:
                scene = state["opening"]
                if scene["stage"] == "play":
                    state["character_view"] = play_view.character(db, scene)
                    record = exploration.site_record(db, scene["place_id"])
                    if record and not scene["blocked"]:
                        state["resident"] = exploration.resident_card(db, record)
                state["chat"] = play_view.transcript(self.journal, state["save_uid"], history, observations)
            return state, history

    def _propose(self, db, intent, state, key):
        scene = state.get("opening", {})
        choices = scene.get("case", {}).get("choices", [])
        if intent in choices:
            return evening.actions(db, intent), None
        if self.interpreter is not None and intent.startswith(language.TEXT_PREFIX):
            text = intent.removeprefix(language.TEXT_PREFIX)
            if scene.get("place") == "The Square" and language.normalized_travel(text)[1] in language.ALIASES[language.SQUARE]:
                return [], "You are already in the market square."
            interpreter = self.interpreter
            if isinstance(interpreter, Luna):
                interpreter = LunaTurn(interpreter, state["save_uid"], key)
            if self.session_play and scene.get("stage") == "play":
                return scene_actions.resolve(db, interpreter, text, scene)
            choice, error = language.resolve(interpreter, text, [*scene.get("roads", {}), *choices])
            if choice in choices:
                return evening.actions(db, choice), None
            return ([], error) if error else (opening.actions(choice, scene), None)
        actions = player_actions(intent, state)
        try:
            proposal = self.provider.propose(intent, deepcopy(state))
            if actions and kernel.encode(proposal) == kernel.encode(actions[0]):
                return actions, None
        except Exception:
            return [], language.UNAVAILABLE
        return [], "Unsupported proposal"

    def _reserve(self, db, log, key, intent, revision):
        # Reserve the exact envelope durably before calling the engine.
        with log:
            log.execute("BEGIN IMMEDIATE")
            db.execute("BEGIN")
            snapshot = host.look(db, {})
            state = snapshot["session"]
            if self.hollow:
                state["opening"] = opening.project(db, language=self.interpreter is not None, evening=self.session_play)
            db.commit()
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
                elif self.hollow and state["opening"]["stage"] == "activate":
                    envelope = opening.activation_envelope(intent, state, snapshot["context"]["guard"])
                    if envelope:
                        turn = kernel.encode(envelope)
                    else:
                        error = "Confirm the activation statement to start this save."
                else:
                    actions, error = self._propose(db, intent, state, key)
                    if actions:
                        envelope = dict(id="cai-" + key, actions=actions, guard=snapshot["context"]["guard"])
                        if self.hollow and actions[0]["op"] in ("travel", "journal_entry", "extend_site"):
                            # Actions are assembled by the server against the current campaign.
                            envelope["adjudicate"] = True
                        if len(actions) > 1 and all(action["op"] == "travel" for action in actions):
                            envelope["stops"] = journey.stops(db, state["opening"]["place_id"], actions)
                        turn = kernel.encode(envelope)
                log.execute("INSERT INTO request VALUES(?,?,?,?,?,?)",
                            (*identity, intent, revision, turn, error))
        return identity, turn, error

    def submit(self, key, intent, revision):
        """A UUID identifies one player intention across retries and restarts."""
        key = str(UUID(key))
        if not isinstance(intent, str) or len(intent) > 500 or type(revision) is not int:
            raise ValueError("Invalid request")
        with closing(kernel.connect(self.save)) as db, closing(sqlite3.connect(self.journal)) as log:
            log.execute(REQUEST_SCHEMA)
            identity, turn, error = self._reserve(db, log, key, intent, revision)
            if error:
                return {"status": "clarify" if error in (language.CLARIFY, scene_actions.CLARIFY_TARGET) else "rejected", "error": error}
            envelope = json.loads(turn)
            if "stops" in envelope:
                return journey.execute(db, log, identity, envelope)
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
            expected, message = narration(receipt)
            try:
                story = self.provider.narrate(deepcopy(receipt))
                verified = kernel.encode(story) == kernel.encode(expected)
            except Exception:
                verified = False
            if verified:
                first = envelope["actions"][0]
                if (first["op"] == "journal_entry" and first.get("viewer") == "pc"
                        and first["id"] != evening.QUEST):
                    message = first["observed"]
                response["narration"] = message
            else:
                response["narration_error"] = "Narration unavailable or inconsistent with the receipt"
            if verified and intent.startswith(language.TEXT_PREFIX):
                self._narrate_confirmed(db, log, identity, envelope, response)
            return response

    def _narrate_confirmed(self, db, log, identity, envelope, response):
        receipt = response["receipt"]
        first = envelope["actions"][0]
        alternative = scene_actions.ORIEL_LINES.get(first.get("observed")) if first.get("id") == "npc.oriel" else None
        if not alternative and receipt["outcomes"][0].get("arrived") is not True:
            return
        if not isinstance(self.interpreter, Luna) and not log.execute(
                "SELECT 1 FROM sqlite_schema WHERE name='prose'").fetchone():
            return
        log.execute("""CREATE TABLE IF NOT EXISTS prose (
                    campaign TEXT, id TEXT, line TEXT NOT NULL, PRIMARY KEY(campaign,id))""")
        saved = log.execute("SELECT line FROM prose WHERE campaign=? AND id=?", identity).fetchone()
        if saved:
            response["narration"] = saved[0]
            return
        if not isinstance(self.interpreter, Luna):
            return
        narrator = LunaTurn(self.interpreter, *identity)
        try:
            if alternative:
                response["narration"] = narrator.select_prose((first["observed"], alternative), receipt)
            else:
                db.execute("BEGIN")
                current = kernel.state(db)
                scene = opening.project(db) if current["revision"] == receipt["revision"] else None
                db.commit()
                if scene:
                    response["narration"] = narrator.arrival(scene["place"], scene["description"], receipt)
        except Exception:
            # A failed style selection leaves the receipt-backed narration intact.
            pass
        with log:
            log.execute("INSERT OR IGNORE INTO prose VALUES(?,?,?)", (*identity, response["narration"]))
            response["narration"] = log.execute("SELECT line FROM prose WHERE campaign=? AND id=?", identity).fetchone()[0]
