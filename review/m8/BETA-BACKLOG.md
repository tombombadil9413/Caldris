# Beta backlog (known items for Beta 0.1)

The delivery carried these items into Beta 0.1 planning. The second table records the independent gate disposition for this candidate.

| ID | Kind | Item | What is known |
| --- | --- | --- | --- |
| BB-01 | Rules question | Timed item application and both kinds of reservoir charging are allowed while walking; rest, activity and training are not. | Since QA-P2-09 both behave correctly at an arrival. Whether they should be allowed on foot is a player ruling. |
| BB-02 | Rules question | Involuntary MP loss while a ritual reserves MP. | Voluntary spending is bounded (QA-P2-05). No approved path exists for genuine loss into the reservation; tests simulate it on the document. |
| BB-03 | Engine | A private settlement that falls inside a battle round's time transition stops the clock early, and the round then restarts as if complete. The remaining seconds of that transition are not carried. | Flagged during the QA-P2-13 audit. The independent review below reproduces it natively. Public decisions already pause the round (`finish_round`). Routing private stops through the same path changes the interrupted-round resume contract, so it was left for a tested change. |
| BB-04 | Engine | Rest recovery dice for a completed eight-hour block resolve even when a decision or a private settlement falls on that block's final second. | Consistent for decisions and settlements alike; not deferred like study, research, ritual and harvest (QA-P2-13). A rules reading of "block completed, then interrupted" is needed before changing it. |
| BB-05 | Ledger | `consumable.freeze_burst`, `consumable.starfire_ampoule` and `alchemy.mana_elixir` are `mapped`, not `tested`. | They execute natively; Codex exercised all three. No entry-specific test names them. |
| BB-06 | Performance | Composing a timed action with scheduled writes (`encounter.hold`) validates the held actor before and after an interval that contains an event; cost scales with that actor's inventory. | Codex measured ~21 ms vs ~11 ms median for a one-second activity with 80 extra lots under concurrent load. Since QA-P2-12 to 14, intervals with no due event skip the save and reload. Not re-measured. |
| BB-07 | Tooling | Python 3.13 reports about 26–30 unclosed SQLite connection warnings in full discovery (Python 3.12 none). | Test-harness connections; suites pass. |
| BB-08 | Coverage | A traveller is not separately exercised for condition assistance or linked benefits. | Both use the same co-location helper as the tested paths. |

## Independent personal-beta disposition for `ffbc461`

| ID | Disposition | Evidence and next step |
| --- | --- | --- |
| BB-01 | Carry forward as a player ruling | Keep existing activity restrictions for preparation. Earlier and current kit controls cover arrival and player decisions while using Leather Wax and reservoir charges. |
| BB-02 | Carry forward as a player ruling | Keep the reservation protection. Future effects that involuntarily drain personal MP need a rule for insufficient unreserved mana before they become required on a beta path. |
| BB-03 | Live-beta gate | Reproduced privately at second 2 of a six-second battle round. Round 2 commits and allows an action before a public decision due at second 4. The shifted state survives trusted restore. The public interruption control correctly holds four seconds. **Corrected on `m8-parallel-integrated`** (INTEGRATION-REPORT section 12): any early stop holds the round with its exact remaining seconds, and round 2 opens only after the decision at second 4. Pending independent retest. |
| BB-04 | Carry forward as a player ruling | Both public and private stops at the final rest second consumed the benefit once. HP and exact retry matched the restored state. No resource duplication was reproduced. |
| BB-05 | Carry forward as ledger maintenance | Keep executable entries available within their verified scope and add the entry-specific evidence references when the ledger is next updated. |
| BB-06 | Carry forward as profiling | The no-event activity fast path restored near-baseline query counts. An eventful interval still needs document composition. Profile both on the actual beta host. |
| BB-07 | Carry forward as tooling | Preserve the Python 3.13 warnings in the logs. Follow up on connection ownership and teardown. |
| BB-08 | Verified within the stated coverage | Added native probes for linked Medicine treatment and help after a shove. Both worked in the same travelling party. An actor at the stored origin was refused before dice in both cases. |

[Independent gate and evidence](parallel/INTEGRATION-INDEPENDENT-QA-PERSONAL-BETA.md)

## Independent disposition for `5316d0f`

| ID | Disposition | Verified result |
| --- | --- | --- |
| BB-03 | Closed | Both public and private combat stops preserve the remaining round duration through trusted restore. A private stop at second 2 defers the next turn, the public event at second 4 fires, and round 2 opens at second 6. |
| BB-05 | Carry forward | Catalogue import summaries count the source programs present at ingestion. Current runtime mappings and acquisition are tracked in the readiness ledger. Use the latter for beta opening-path planning. |
| BB-09 | Noncritical · Harvest with an event already due | With a player decision due at the current second, starting fresh harvest work rolls back before any dice with an integer-range error. The action has earned zero seconds and should leave no work row while returning the scheduler stop. In the reproduced case, a zero-second advance exposes the decision. Answering and retrying completes in exactly 1,800 seconds with one roll. There is no extra time, consumed material or invalid save. |

BB-01, BB-02, BB-04, BB-06 and BB-07 remain carried. BB-08 retains its native travel coverage. AW-01 is a separate authored-world handoff blocker. [Gate report](parallel/INTEGRATION-INDEPENDENT-QA-AUTHORED-WORLD.md) · [BB-09 evidence](parallel/independent-evidence-authored-world/harvest-zero-py312.json)

AW-01 (launch readiness rejected a playable authored ancestry) is corrected on `m8-parallel-integrated`, pending independent retest: [INTEGRATION-REPORT section 13](parallel/INTEGRATION-REPORT.md). BB-09 is unchanged.

## After M9

| ID | State |
|---|---|
| BB-06 | Closed. Measured in [scale.json](../m9/scale.json): with 402 item lots, a one-second activity with an event due takes 65–68 ms median, 102 ms at worst at the 95th percentile. The target is under 1 s |
| BB-09 | Closed. A harvest stopped before any time passed records no work and starts afresh (`test_a_decision_already_due_stops_a_fresh_harvest_before_any_work`) |
| BB-01, BB-02, BB-04 | Still player rulings |
| BB-07 | Unchanged |
