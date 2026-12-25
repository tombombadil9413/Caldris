"""A playable staging of the authored Copyist's Choice in the Varrow opening."""
import json

from engine import stories, world

QUEST = "quest.copyists-choice"
SHOP = "place.varrow.oriel"
HALL = "place.varrow.guildhall"
ASK = "Ask Oriel about the new scrolls"
HELP = "Offer to examine the batch"
BUYERS = "Ask Oriel who buys these scrolls"
ORIGIN = "Ask what Oriel can vouch for"
RECORD = "Ask the clerk what goes on the public record"
PAPER = "Examine the paper and ink"
CLERK = "Ask the clerk to help find the reference"
INDEX = "Search the public index"
TEXT = "Compare the full text with the verified edition"
REPORT = "Show Oriel both findings"
PUBLIC = "Recommend a public correction"
PRIVATE = "Recommend a private withdrawal"
FILE = "File the correction with the Guild Hall"
CUSTOMERS = "Help Oriel contact the buyers"
CLOSE_PUBLIC = "Check the corrected copies and settle the claims"
CLOSE_PRIVATE = "Check the withdrawals and settle the claims"

NOTES = {
    ASK: 'Oriel lays two rolls side by side. “Same lesson. Half the price. Before I order more, I want to know what the discount bought.”',
    BUYERS: '“Beginners,” Oriel says. “Someone who knows the lesson can spot a bad copy. The person who needs to buy it is the last one who can.”',
    ORIGIN: 'Oriel puts a finger on the comparison roll. “This one I can vouch for. The others? I can tell you what the invoice says. Paper doesn’t always read its invoice.”',
    RECORD: 'The clerk turns a ruled page toward you. “Edition, page, correction. There’s room for all three. If you want to name someone responsible, that needs evidence of its own.”',
    HELP: "Oriel agreed to an inspection. You can compare her samples here and take a transcript to the Guild Hall for a line-by-line check.",
    CLERK: "You asked the licensing clerk to help locate the verified edition.",
    INDEX: "Under instructional copies, the public index names the verified edition and its shelf.",
    REPORT: 'Oriel weighs the two samples in her hands. “If even one apprentice works from that page, cheap paper is the least of our worries.” She takes the batch off the counter while you discuss a remedy.',
    PUBLIC: "Oriel agreed to correct the copies and notify purchasers publicly. The Guild Hall can record the correction.",
    PRIVATE: "Oriel agreed to withdraw the entire batch and contact her buyers individually.",
    FILE: "The clerk entered the correction in the public register. The shop can now match the corrected copies to the buyers’ slips.",
    CUSTOMERS: "At the shop, you and Oriel worked through the sales slips and contacted the buyers about the withdrawal.",
    CLOSE_PUBLIC: "The corrected copies have been checked, buyers notified and claims settled. The correction is on the public record.",
    CLOSE_PRIVATE: "The shop has withdrawn the batch and settled the buyers’ claims privately.",
}


def project(db, place, blocked):
    quest = world.item(db, QUEST, "quest")
    arc = stories.arc(db, QUEST)
    notes = [r[0] for r in db.execute("SELECT observed FROM journal WHERE viewer='pc' AND item=? ORDER BY seq", (QUEST,))]
    moves = {}
    # The player journal carries observations. Receipts identify which steps produced them
    # and preserve the original roll when the campaign is opened on another day.
    for name, result in db.execute("""SELECT json_extract(request,'$.actions[0].basis'), result
            FROM transaction_log WHERE json_extract(request,'$.actions[0].op')='journal_entry'
            AND json_extract(request,'$.actions[0].id')=? ORDER BY revision""", (QUEST,)):
        moves[name] = json.loads(result)["outcomes"]
    options = []
    if arc["status"] == "resolved":
        lead = "This case is closed. Your findings and the outcome are in your case notes."
    elif arc["status"] == "dormant":
        lead = ("A cheap batch of instructional scrolls has reached Oriel’s counter just before licensing renewal."
                if place == SHOP else "Looking for work? Follow the booksellers’ stalls across the square to Oriel’s Scroll Shop.")
        if place == SHOP:
            options.append(ASK)
    elif arc["status"] == "discovered":
        lead = "Oriel is waiting for an answer. You can take a closer look at the batch or go about your evening."
        if place == SHOP:
            options.append(HELP)
    elif PUBLIC in moves or PRIVATE in moves:
        if PUBLIC in moves and FILE not in moves:
            lead = "Bring the correction to the public counter at the Guild Hall."
            if place == HALL:
                options.append(FILE)
        elif PRIVATE in moves and CUSTOMERS not in moves:
            lead = "At the shop, Oriel has the sales slips ready. Help her reach the people who bought a copy."
            if place == SHOP:
                options.append(CUSTOMERS)
        else:
            lead = "Return to Oriel’s counter to review the buyers’ claims and finish the remedy together."
            if place == SHOP:
                options.append(CLOSE_PUBLIC if PUBLIC in moves else CLOSE_PRIVATE)
    elif REPORT in moves:
        lead = "A public correction will leave a record at the Guild Hall. A private withdrawal will reach buyers through Oriel’s sales slips. Which remedy will you recommend to her?"
        if place == SHOP:
            options.extend([PUBLIC, PRIVATE])
    elif PAPER in moves and TEXT in moves:
        lead = "You have the paper evidence and the textual discrepancy. Bring both findings to Oriel."
        if place == SHOP:
            options.append(REPORT)
    else:
        lead = "Compare the physical samples at Oriel’s counter and check the text against the Guild Hall’s verified edition."
        if place == SHOP and PAPER not in moves:
            options.append(PAPER)
        if place == HALL and TEXT not in moves:
            roll = moves[CLERK][1] if CLERK in moves else None
            if INDEX in moves or (roll and roll["met_dc"]):
                lead = "The verified edition lies open beside your transcript. Compare them line by line."
                options.append(TEXT)
            else:
                lead = "Shelves of reference copies line the counter. Search the index yourself or ask the clerk to find the right shelf (Persuasion, DC 12)."
                if roll:
                    lead = "The clerk points you to the public index. You can still find the edition yourself."
                else:
                    options.append(CLERK)
                options.append(INDEX)
    if arc["status"] in ("discovered", "active", "developing"):
        questions = (BUYERS, ORIGIN) if place == SHOP else (RECORD,) if place == HALL else ()
        options.extend(question for question in questions if question not in moves)
    return dict(name=quest["name"], lead=lead, notes=notes, choices=[] if blocked else options)


def actions(db, choice):
    """Called only after validation against the current scene's offered choices."""
    quest = world.item(db, QUEST, "quest")
    clue_id = {PAPER:"paper", TEXT:"step"}.get(choice)
    if clue_id:
        observed = next(c["revelation"] for c in quest["clues"] if c["id"] == clue_id)
    else:
        observed = NOTES[choice]
    entry = dict(op="journal_entry", viewer="pc", id=QUEST, observed=observed, basis=choice)
    if clue_id:
        entry["clue"] = clue_id
    batch = [entry]
    transitions = {
        ASK: dict(transition="discover"), HELP: dict(transition="accept", participates=True),
        REPORT: dict(transition="develop", stage="identify"),
        PUBLIC: dict(transition="develop", stage="remedy"), PRIVATE: dict(transition="develop", stage="remedy"),
        CLOSE_PUBLIC: dict(transition="resolve", ending="correct"), CLOSE_PRIVATE: dict(transition="resolve", ending="private"),
    }
    if choice in transitions:
        batch.append(dict(op="story", id=QUEST, basis=observed, **transitions[choice]))
    if choice == CLERK:
        batch.append(dict(op="character_check", actor="pc", attribute="CHA", skill="Persuasion", modifier=0,
                          dc=12, stakes="Have the clerk locate the verified edition for comparison", public=True))
    return batch
