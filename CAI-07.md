# CAI-07 · Player-led turns in Varrow

The evening playtest accepts movement, examination and conversation in the Lanternlight composer. Available actions remain shortcuts. From Oriel’s shop, try “ask Oriel about her plans”, “inspect my Spark” or “look for exits”. From the square, try “walk to Varrow” to take the known public approach, which has no shortcut button.

The app builds a scene from the player's connected atlas routes, the opening’s public exits, the confirmed character sheet, present speakers and evidence already recorded for the player. Luna proposes a verb, target and topic. The server resolves these against the scene and constructs the existing engine operation. A question that would reveal a new clue must still qualify for the authored investigation. Successful observations enter the player journal through a guarded engine turn. A conversation or examination by itself spends no campaign time and awards no items or experience.

The deterministic offline interpreter accepts direct phrases. Luna can interpret freer phrasing. NPC answers cover available facts, including Oriel’s trade, commitments and information already shared. The system can report an unknown answer or unreachable destination. It does not generate new people or world facts.

## Finding people and returning to a place

“I look for someone I can chat with” checks who is present. In the Guild Hall it identifies the licensing clerk. If nobody is available, the response lists nearby places the player can choose to visit.

“I return to Oriel’s shop” from the Guild Hall walks through the square. The app finds a path along known or publicly signposted streets and submits a separate guarded engine turn for each leg. A closed street, changed campaign or engine interruption stops the walk. After a lost response, recovery reads any already-committed legs before continuing.

## Narration

Previously Luna picked between two supplied arrival lines. On supported confirmed turns, the narrator now receives the narration and dialogue guidance from the project's private creative baseline, in LITERARY-GUIDE.md. It selects a line grounded in the recorded observation or arrival. Oriel’s dialogue selections use her authored trade and voice. Mechanical facts and quest transitions come from engine receipts. Richer free-written narration remains future work.

Selected lines are stored alongside the request journal. A retry, reload or restored backup can replay the same selected line. Older saves continue to use their existing engine records. The existing shared Luna budget covers the intent and optional prose selection. Direct buttons and offline play require no model calls.

Run the application suite from the repository root with `python -m unittest discover -s tests -p 'test_cai*.py'`. Start the same CAI-06 private-beta command. The new actions are enabled by the evening session flag.
