# Beta backlog (known, non-blocking for the Beta 0.1 candidate)

Items found during the M8 Phase 2 QA rounds that were deliberately not changed in the corrective passes, either
because they need a player ruling or because the change is not straightforward enough to make safely now. Each
line says what is known and what is not. None of them corrupts a save in a reproduced case.

| ID | Kind | Item | What is known |
| --- | --- | --- | --- |
| BB-01 | Rules question | Timed item application and both kinds of reservoir charging are allowed while walking; rest, activity and training are not. | Since QA-P2-09 both behave correctly at an arrival. Whether they should be allowed on foot is a player ruling. |
| BB-02 | Rules question | Involuntary MP loss while a ritual reserves MP. | Voluntary spending is bounded (QA-P2-05). No approved path exists for genuine loss into the reservation; tests simulate it on the document. |
| BB-03 | Engine | A private settlement that falls inside a battle round's time transition stops the clock early, and the round then restarts as if complete. The remaining seconds of that transition are not carried. | Found during the QA-P2-13 audit, not reproduced natively. Public decisions already pause the round (`finish_round`). Routing private stops through the same path changes the interrupted-round resume contract, so it was left for a tested change. |
| BB-04 | Engine | Rest recovery dice for a completed eight-hour block resolve even when a decision or a private settlement falls on that block's final second. | Consistent for decisions and settlements alike; not deferred like study, research, ritual and harvest (QA-P2-13). A rules reading of "block completed, then interrupted" is needed before changing it. |
| BB-05 | Ledger | `consumable.freeze_burst`, `consumable.starfire_ampoule` and `alchemy.mana_elixir` are `mapped`, not `tested`. | They execute natively; Codex exercised all three. No entry-specific test names them. |
| BB-06 | Performance | Composing a timed action with scheduled writes (`encounter.hold`) validates the held actor before and after an interval that contains an event; cost scales with that actor's inventory. | Codex measured ~21 ms vs ~11 ms median for a one-second activity with 80 extra lots under concurrent load. Since QA-P2-12 to 14, intervals with no due event skip the save and reload. Not re-measured. |
| BB-07 | Tooling | Python 3.13 reports about 26–30 unclosed SQLite connection warnings in full discovery (Python 3.12 none). | Test-harness connections; suites pass. |
| BB-08 | Coverage | A traveller is not separately exercised for condition assistance or linked benefits. | Both use the same co-location helper as the tested paths. |
