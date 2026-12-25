# CAI-05 · An evening in Varrow

The Copyist’s Choice is a playable investigation across Oriel’s Scroll Shop, the market square and the Guild Hall. Resume the same Varrow save used for CAI-04:

```sh
python -m application serve-language hollow.sqlite --evening --luna-ledger luna-budget.sqlite
```

Use the existing playtest ledger with its $20 lifetime limit. Omit the ledger flag for offline play. At Oriel’s, ask about the new scrolls. Type what you want to do or tap an available action. The case notes, checked evidence, Persuasion roll and chosen remedy persist in the engine save. There is no session timer. The playtest finishes when the journal records the selected ending, or the player chooses to pause.

## Content and engine integration

The quest, clue revelations, cast, development stages, routes and supported endings come from the installed edition of The Hollow Throne. The conversational lines, public reference copy at the Guild Hall and inspection/filing sequence are a playable adaptation of that material. The two routes through the case have different journal outcomes. The app grants no automatic reward for solving it.

The server bounds choices by location, the engine’s quest state, previous recorded choices and travel/decision barriers. Luna sees only the instruction and the action labels currently available. It selects from that list. The server constructs the journal, quest transition or skill check batch and executes it under the normal guarded turn. Each observation and its associated transition or check commit together. Visible findings are read back from the player’s journal. Time on the clock follows engine travel; reading and conversation have no added time rule.

## Verification

Run `python -m unittest discover -s tests -p 'test_cai*.py'`. The evening test exercises both endings, both orders for gathering evidence, both Persuasion outcomes, an invalid out-of-location action, an attempted premature resolution, an exact roll retry and cold resume. Human feedback determines whether this is an enjoyable evening and which interactions to open next.
