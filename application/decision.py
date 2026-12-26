"""Single scheduled checkpoint for the CAI-02 synthetic playtest."""
from contextlib import closing

from engine import kernel
from application import opening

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
    if "opening" in state:
        return opening.actions(intent, state["opening"])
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
    outcome = outcomes[0]
    if "site" in outcome:
        arrived = outcomes[-1].get("arrived") is True
        message = (f'You reach {outcome["name"]}. {outcome["description"]} {outcome["resident"]}, a {outcome["occupation"]}, works here.' if arrived
                   else f'The walk toward {outcome["name"]} was interrupted.')
        return {"phrase":"exploration", "site":outcome["site"], "arrived":arrived}, message
    for field, message in [("activated", "Your campaign is open."), ("draft_revision", "Character draft saved."),
                           ("created", "Character confirmed.")]:
        if field in outcome:
            return {"phrase": field, "value": outcome[field]}, message
    if outcome.get("concealed") is True:
        if len(outcomes) == 2 and "met_dc" in outcomes[1]:
            roll = outcomes[1]
            message = "The clerk brings the edition over." if roll["met_dc"] else "The clerk directs you to the index."
            return {"phrase":"check", "total":roll["total"], "dc":roll["dc"]}, f'Persuasion {roll["total"]} against {roll["dc"]}. {message}'
        return {"phrase":"journal"}, "Your case notes have been updated."
    if "arrived" in outcome:
        return {"phrase": "travel", "arrived": outcome["arrived"]}, (
            "You reached your destination." if outcome["arrived"] else "Your journey was interrupted.")
    if outcomes[0].get("answered") is True:
        if len(outcomes) == 1:
            return {"phrase": "answered"}, "Your answer was recorded. The wait ended."
        seconds = outcomes[1]["seconds"]
        return {"phrase": "answered_wait", "seconds": seconds}, f"Your answer was recorded. Campaign time is now {seconds} seconds."
    seconds = outcomes[0]["seconds"]
    return {"phrase": "campaign_time", "seconds": seconds}, f"Campaign time is now {seconds} seconds."
