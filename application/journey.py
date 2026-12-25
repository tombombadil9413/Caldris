"""Walk a known itinerary as independently guarded, replayable engine turns."""
import json

from engine import atlas, host, kernel, world


def stops(db, origin, actions):
    itinerary = []
    for action in actions:
        route = action["route"]
        destination = db.execute("SELECT destination FROM edge WHERE origin=? AND route=?",
                                 (origin, route)).fetchone()[0]
        itinerary.append(dict(origin=origin, destination=destination,
                              name=world.item(db, destination, "place")["name"]))
        origin = destination
    return itinerary


def execute(db, journal, identity, envelope):
    # Serialize retries. If the process dies after an engine commit, recover that
    # leg by its immutable engine ID before deciding whether to execute the next.
    with journal:
        journal.execute("BEGIN IMMEDIATE")
        journal.execute("""CREATE TABLE IF NOT EXISTS walk_result (
                       campaign TEXT, id TEXT, result TEXT NOT NULL, PRIMARY KEY(campaign,id))""")
        prior = journal.execute("SELECT result FROM walk_result WHERE campaign=? AND id=?", identity).fetchone()
        if prior:
            return json.loads(prior[0])
        receipts = []
        messages = []
        error = None
        for index, (action, stop) in enumerate(zip(envelope["actions"], envelope["stops"], strict=True)):
            key = envelope["id"] if index == 0 else f'{envelope["id"]}/leg-{index + 1}'
            stored = db.execute("SELECT request,result FROM transaction_log WHERE id=?", (key,)).fetchone()
            expected = envelope["guard"]["revision"] + index
            if stored is None:
                snapshot = host.look(db, {})
                if snapshot["session"]["revision"] != expected or snapshot["next"]["required"] is not None:
                    error = "The campaign changed or a decision is pending."
                    break
                if atlas.presence(db, "pc").get("place") != stop["origin"]:
                    error = "The traveler is no longer at the start of this leg."
                    break
                if not atlas.accessible(db, action["route"]) or not atlas.accessible(db, stop["destination"]):
                    error = "The next leg of the route is closed."
                    break
                guard = envelope["guard"] if index == 0 else snapshot["context"]["guard"]
                outcome = host.turn(db, dict(id=key, actions=[action], adjudicate=True, guard=guard))
                if not outcome["committed"]:
                    error = outcome["error"]
                    break
                stored = db.execute("SELECT request,result FROM transaction_log WHERE id=?", (key,)).fetchone()
                if stored is None or dict(id=key, **json.loads(stored[1])) != outcome.get("receipt"):
                    raise RuntimeError("Missing or inconsistent travel receipt")
            request = json.loads(stored[0])
            if request["actions"] != [action] or request["expected_revision"] != expected:
                raise RuntimeError("Inconsistent travel leg")
            receipt = dict(id=key, **json.loads(stored[1]))
            receipts.append(receipt)
            result = receipt["outcomes"][0]
            if not result["arrived"]:
                messages.append(f'The walk toward {stop["name"]} was interrupted.')
                break
            messages.append(f'You reach {stop["name"]}.')
            if result.get("decision_required") or result.get("stop"):
                break
        if receipts:
            if error:
                messages[-1] += " The walk stops here. " + error
            elif len(receipts) < len(envelope["stops"]) and receipts[-1]["outcomes"][0]["arrived"]:
                messages[-1] += " The walk pauses here."
            journal.execute("""CREATE TABLE IF NOT EXISTS prose (
                            campaign TEXT, id TEXT, line TEXT NOT NULL, PRIMARY KEY(campaign,id))""")
            for receipt, line in zip(receipts, messages, strict=True):
                journal.execute("INSERT OR IGNORE INTO prose VALUES(?,?,?)",
                                (identity[0], receipt["id"].removeprefix("cai-"), line))
            response = dict(status="committed", receipt=receipts[-1], receipts=receipts, narration=" ".join(messages))
        else:
            response = dict(status="rejected", error=error)
        journal.execute("INSERT INTO walk_result VALUES(?,?,?)", (*identity, kernel.encode(response)))
        return response
