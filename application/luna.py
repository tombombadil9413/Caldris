"""GPT-6 Luna High, with a durable, shared USD 20 playtest allowance."""
from contextlib import closing
from functools import lru_cache
import json
import os
from pathlib import Path
import sqlite3
from zipfile import ZipFile
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler, Request

MODEL = "gpt-6-luna"
# Integer nanodollars. Standard global text rates are $0.10/$0.50 per million tokens.
LIMIT = 20_000_000_000
INPUT_RATE = 100
OUTPUT_RATE = 500
MAX_OUTPUT = 2048
# Hold enough for even the model's entire context window before dispatch.
HOLD = 1_100_000 * INPUT_RATE + MAX_OUTPUT * OUTPUT_RATE


class BudgetFull(Exception):
    pass


class CreditExhausted(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def initialize(path):
    path = Path(path)
    path.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE calls (
            id TEXT PRIMARY KEY, amount INTEGER NOT NULL CHECK(amount >= 0),
            input_tokens INTEGER, output_tokens INTEGER, answer TEXT, error TEXT)""")


class Luna:
    def __init__(self, ledger):
        self.ledger = Path(ledger).resolve()
        with closing(self.connect()) as db:
            if db.execute("SELECT 1 FROM sqlite_schema WHERE name='backup_accounting_snapshot'").fetchone():
                raise ValueError("Use the current live budget ledger. This copy is for recovery auditing.")
            db.execute("SELECT amount FROM calls LIMIT 1")

    def connect(self):
        return sqlite3.connect(self.ledger.as_uri() + "?mode=rw", uri=True)

    def reserve(self, db, key):
        with db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT answer,error FROM calls WHERE id=?", (key,)).fetchone()
            if row:
                if row[1] == "credit_balance_exhausted":
                    raise CreditExhausted()
                if row[0] is None:
                    raise ValueError("Earlier call has no verified result")
                return json.loads(row[0])
            used = db.execute("SELECT coalesce(sum(amount),0) FROM calls").fetchone()[0]
            if used + HOLD > LIMIT:
                raise BudgetFull()
            db.execute("INSERT INTO calls (id, amount) VALUES (?,?)", (key, HOLD))

    def request(self, key, instructions, data, schema):
        token = os.environ.get("OPEN_AI_KEY")
        if not token:
            raise RuntimeError("Missing OpenAI credential")
        payload = dict(model=MODEL, reasoning={"effort":"high"}, store=False,
                       service_tier="default", max_output_tokens=MAX_OUTPUT,
                       instructions=instructions, input=json.dumps(data),
                       text={"format":{"type":"json_schema","name":"selection",
                                       "strict":True,"schema":schema}})
        with closing(self.connect()) as db:
            cached = self.reserve(db, key)
            if cached is not None:
                return cached
            request = Request("https://api.openai.com/v1/responses", json.dumps(payload).encode(),
                              {"Authorization":"Bearer "+token, "Content-Type":"application/json"})
            try:
                with build_opener(NoRedirect()).open(request, timeout=45) as reply:
                    raw = reply.read(262145)
            except HTTPError as exc:
                with exc:
                    if exc.code != 429:
                        raise
                    error = json.loads(exc.read(16384)).get("error", {})
                if error.get("code") != "credit_balance_exhausted":
                    raise
                with db:
                    db.execute("UPDATE calls SET amount=0, error=? WHERE id=?",
                               ("credit_balance_exhausted", key))
                raise CreditExhausted() from None
            if len(raw) > 262144:
                raise ValueError("Oversized response")
            result = json.loads(raw)
            usage = result["usage"]
            incoming, outgoing = usage["input_tokens"], usage["output_tokens"]
            if (type(incoming) is not int or not 0 <= incoming <= 1_100_000 or
                    type(outgoing) is not int or not 0 <= outgoing <= MAX_OUTPUT):
                raise ValueError("Unverified usage")
            # Count cached input at full price. Reasoning tokens are included in output_tokens.
            with db:
                db.execute("UPDATE calls SET amount=?, input_tokens=?, output_tokens=? WHERE id=?",
                           (incoming * INPUT_RATE + outgoing * OUTPUT_RATE, incoming, outgoing, key))
            if result["status"] != "completed":
                raise ValueError("Model did not complete")
            messages = [part["text"] for item in result["output"] if item["type"] == "message"
                        for part in item["content"] if part["type"] == "output_text"]
            if len(messages) != 1:
                raise ValueError("Expected one structured response")
            answer = json.loads(messages[0])
            if not isinstance(answer, dict):
                raise ValueError("Invalid response")
            with db:
                db.execute("UPDATE calls SET answer=? WHERE id=?", (json.dumps(answer), key))
            return answer


def select_schema(options):
    return {"type":"object","properties":{"choice":{"type":"string","enum":list(options)}},
            "required":["choice"],"additionalProperties":False}


@lru_cache(maxsize=1)
def literary_guidance():
    archive = Path(__file__).resolve().parents[1] / "handover/world-files/Caldris_6.0_DM_Creative_Baseline_v1.0.zip"
    with ZipFile(archive) as baseline:
        guide = baseline.read("LITERARY-GUIDE.md").decode()
    # Only the voice and player-agency guidance. Synthetic examples aren't campaign evidence.
    table = guide.split("## Narration at the table", 1)[1].split("Example, synthetic", 1)[0]
    return table.strip()


class LunaTurn:
    def __init__(self, provider, campaign, key):
        self.provider = provider
        self.key = campaign + "/" + key

    def interpret(self, instruction, options):
        answer = self.provider.request(
            self.key + "/intent",
            "Interpret the player’s intention. Match a single offered action, including travel, talking, "
            "investigating or an explicit choice of remedy. Return clarify for ambiguous options. "
            "Return unsupported for negation, multiple steps, or actions outside the list.",
            dict(instruction=instruction, available=options), select_schema((*options, "clarify", "unsupported")))
        if set(answer) != {"choice"}:
            return {"kind":"unsupported"}
        choice = answer["choice"]
        if choice in options:
            return {"kind":"travel", "choice":choice}
        return {"kind":"clarify" if choice == "clarify" else "unsupported"}

    def design_site(self, context):
        from application.exploration import PROMPT, SCHEMA
        return self.provider.request(self.key + "/discovery", PROMPT, context, SCHEMA)

    def scene_intent(self, instruction, vocabulary):
        from application.scene_actions import PROMPT, SCHEMA
        return self.provider.request(self.key + "/scene-intent", PROMPT,
                                     dict(instruction=instruction, scene=vocabulary), SCHEMA)

    def arrival(self, place, description, receipt):
        lines = (f"You arrive at {place}. {description}", f"{place}. {description}")
        return self.select_prose(lines, receipt)

    def select_prose(self, lines, receipt):
        instructions = (literary_guidance() + "\n\nSelect one supplied line for this confirmed turn. "
                        "Prefer a concise, direct answer in the speaker's voice. Preserve the supplied facts.")
        answer = self.provider.request(self.key + "/narration", instructions,
                                       dict(receipt=receipt, lines=lines), select_schema(lines))
        if set(answer) != {"choice"} or answer["choice"] not in lines:
            raise ValueError("Unverified narration")
        return answer["choice"]
