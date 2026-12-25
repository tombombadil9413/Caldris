"""Single scheduled checkpoint for the CAI-02 synthetic playtest."""
from contextlib import closing

from engine import kernel

CHECKPOINT = "playtest-wait-checkpoint"
PROMPT = "Fifteen seconds into your wait, a bell rings. End the wait here or wait the remaining 45 seconds?"
END = "End the wait"
CONTINUE = "Wait the remaining 45 seconds"


def initialize(save):
    kernel.init(save, synthetic=True)
    with closing(kernel.connect(save)) as db:
        kernel.transact(db, dict(id="setup-wait-checkpoint", expected_revision=0, actions=[
            dict(op="schedule", id=CHECKPOINT, due=15, notice=PROMPT, decision=True, public=True)
        ]))


def player_actions(intent, state):
    if state["waiting"] == CHECKPOINT and intent in (END, CONTINUE):
        actions = [dict(op="answer", id=CHECKPOINT, choice=intent)]
        if intent == CONTINUE:
            actions.append(dict(op="advance", seconds=45))
        return actions
    if state["waiting"] is None and intent.strip().casefold() == "wait one minute":
        return [dict(op="advance", seconds=60)]
    return []


def narration(receipt):
    outcomes = receipt["outcomes"]
    if outcomes[0].get("answered") is True:
        if len(outcomes) == 1:
            return {"phrase": "answered"}, "Your answer was recorded. The wait ended."
        seconds = outcomes[1]["seconds"]
        return {"phrase": "answered_wait", "seconds": seconds}, f"Your answer was recorded. Campaign time is now {seconds} seconds."
    seconds = outcomes[0]["seconds"]
    return {"phrase": "campaign_time", "seconds": seconds}, f"Campaign time is now {seconds} seconds."
