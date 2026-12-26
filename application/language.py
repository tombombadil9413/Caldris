"""Interpret travel requests against a player-visible menu of destinations."""
from http.client import HTTPConnection
import json
import re
from typing import Protocol
from application.luna import BudgetFull, CreditExhausted

TEXT_PREFIX = "say/"
CLARIFY = "Which action do you mean? Name one of the choices below."
UNSUPPORTED = "I couldn’t match that to an available action. Try another wording or pick a choice below."
UNAVAILABLE = "The narrator is unavailable. Try again or choose an action below."

SQUARE = "Return to the market square"
ALIASES = {
    "Walk into the market square": ("market square", "square", "market"),
    SQUARE: ("market square", "square", "market"),
    "Visit the Guild Hall": ("guild hall", "guildhall", "guild"),
    "Visit Oriel’s Scroll Shop": ("oriel's scroll shop", "oriels scroll shop", "scroll shop", "oriel's", "oriel"),
}
TRAVEL_PREFIX = re.compile(
    r"(?:(?:i(?:'ll| will| want to| would like to|'d like to)? |let's )?"
    r"(?:leave and )?(?:go|walk|head|return|travel|visit|enter|take me)(?: back)?(?: out| over)?(?: towards?| to| into| inside)? |"
    r"(?:back )?to )?(?:the )?"
)


class Interpreter(Protocol):
    def interpret(self, instruction: str, options: tuple[str, ...]) -> dict: ...


class LocalModelInterpreter:
    """Speak the Chat Completions protocol to an explicitly selected local runtime."""

    def __init__(self, model, port):
        self.model = model
        self.port = port

    def interpret(self, instruction, options):
        prompt = ('Classify a player request against the available actions. Return only a JSON object. For a clear request '
                  'for one listed action, return {"kind":"travel","choice":"<exact option>"}. '
                  'For an unclear choice return {"kind":"clarify"}. For negation, questions about '
                  'a place, other activities, or multiple steps return {"kind":"unsupported"}.')
        return self.complete(prompt, dict(text=instruction, options=options))

    def scene_intent(self, instruction, vocabulary):
        from application.scene_actions import PROMPT
        return self.complete(PROMPT, dict(instruction=instruction, scene=vocabulary))

    def design_site(self, context):
        from application.exploration import PROMPT
        return self.complete(PROMPT, context, max_tokens=800)

    def complete(self, prompt, data, max_tokens=120):
        payload = dict(model=self.model, temperature=0, max_tokens=max_tokens,
                       messages=[dict(role="system", content=prompt),
                                 dict(role="user", content=json.dumps(data))])
        connection = HTTPConnection("127.0.0.1", self.port, timeout=8)
        try:
            connection.request("POST", "/v1/chat/completions", json.dumps(payload),
                               {"Content-Type": "application/json"})
            reply = connection.getresponse()
            if reply.status != 200:
                raise ValueError("Model unavailable")
            raw = reply.read(16385)
            if len(raw) > 16384:
                raise ValueError("Oversized model response")
            return json.loads(json.loads(raw)["choices"][0]["message"]["content"])
        finally:
            connection.close()


def normalized_travel(instruction):
    phrase = " ".join(instruction.casefold().replace("’", "'").split())
    phrase = phrase.rstrip(".!").removeprefix("please ").removesuffix(" please").rstrip(",")
    return phrase, TRAVEL_PREFIX.sub("", phrase, count=1)


class OfflineInterpreter:
    def interpret(self, instruction, options):
        phrase, target = normalized_travel(instruction)
        for option in options:
            if phrase == option.casefold().replace("’", "'"):
                return {"kind": "travel", "choice": option}
            if target in ALIASES.get(option, ()):
                return {"kind": "travel", "choice": option}
        if len(options) > 1 and (
            target in {"inside", "there", "in", "go inside", "enter", "either", "one of them"}
            or phrase in {"i'll go inside", "go inside", "which way?", "where can i go?"}
            or (" or " in phrase and all(any(alias in phrase for alias in ALIASES.get(o, ())) for o in options))
        ):
            return {"kind": "clarify"}
        return {"kind": "unsupported"}


def resolve(provider, text, roads):
    """Accept only one exact, currently offered destination or a non-action."""
    if not roads or not text.strip():
        return None, UNSUPPORTED
    try:
        proposal = provider.interpret(text, tuple(roads))
    except CreditExhausted:
        return None, "OpenAI reports no available API credit. You can still choose an action below."
    except BudgetFull:
        return None, "The $20 playtest budget has no room for another call. Choose a destination below."
    except Exception:
        return None, UNAVAILABLE
    if proposal == {"kind": "clarify"}:
        return None, CLARIFY
    if (type(proposal) is dict and set(proposal) == {"kind", "choice"}
            and proposal["kind"] == "travel" and isinstance(proposal["choice"], str)
            and proposal["choice"] in roads):
        return proposal["choice"], None
    return None, UNSUPPORTED
