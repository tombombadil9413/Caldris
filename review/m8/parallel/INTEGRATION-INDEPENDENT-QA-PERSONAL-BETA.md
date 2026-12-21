# Caldris M8 independent personal-beta gate

**Proceed with full-world Beta 0.1 preparation. Hold live play on `ffbc461500156310979e55022b4d8bb2fed9162f` until the three mechanical gaps below are corrected and independently retested.** World staging and authoring can carry on against the verified interfaces while the engine corrections are made. This review used synthetic saves and published QA evidence only.

The personal-beta bar is serious state corruption, resource duplication, blocked progression, or consequential mechanical failure. The observed gate failures are specific to transaction progression and event order. The remaining items can stay in the beta backlog. The overall milestone and full catalogue still have separate acceptance criteria.

## Runtime findings

| ID | Disposition | Independent evidence |
|---|---|---|
| QA-P2-12, portable workshop case | Gate for live play | The approved fixed forge correctly stops at second 30. The portable foreground project still credits all 60 seconds when the same local closure fires at second 30. Portable queued work credits 30, and further work is refused while access is closed. The invalid progress passes save validation. |
| QA-P2-15, exact-stop harvest | Gate for live play | A 1,800-second harvest with a public decision or private milestone at second 1,800 rejects with `invalid harvest work`. The clock rolls back to zero, the decision disappears, and retrying the same action cannot advance. At second 1,799 it stores partial work and resumes after settlement. At 1,801 the harvest finishes normally at 1,800. Advancing separately to expose the event lets the harvest be replayed from scratch, at an extra 1,800 seconds in the reproduced case. |
| BB-03, private stop inside a battle round | Gate for live play, reclassified | A private milestone at second 2 of a six-second round clears its unfinished boundary and commits round 2. After settlement the new actor moves at second 2 before a separately scheduled public decision due at second 4. Trusted restore preserves the prematurely advanced round. With a public interruption at second 2, round 1 correctly holds its remaining four seconds and rejects the next actor's movement. |

The foreground stop predicate checks fixed-station placement and access while the portable branch only checks the gear lot. The new harvest branch writes equal completed and required seconds, which the creature validator rejects. The round transition still branches on the public decision flag and falls through on a private stop.

**Corrections and bounded acceptance tests.** Include the common local access check in foreground continuation for both workshop types. Adopt an explicit completed-awaiting-settlement state for harvest and validate it at native writes and portable boundaries. Exact public and private stops must commit with zero draws, restore and replay, and settle the yield once without advancing time twice. Route private combat stops and event-budget continuations through the unfinished-round path, retain exact remaining seconds, and release the first action of the next round only after all due events have been processed. Prior delivery `36374eb` also shows the combat issue. The harvest rollback is introduced by the added deferred-completion path, while the previous build completed the harvest before settlement. [Independent reproductions](independent-evidence-personal-beta/boundaries-py312.jsonl) · [Prior delivery comparisons](independent-evidence-personal-beta/prior-boundaries-py312.jsonl)

## Requested retests

- **QA-P2-12.** Verified scheduled fixed-forge closure before, at and after the requested end. The foreground path records `stop: condition`, leaves the correct earned credit and preserves the state across trusted restore and exact retry. Queued work and a grant's own expiry retain their previous behavior. The portable exception is described above.
- **QA-P2-13.** Spell study, research and ritual retain earned progress through exact public and private stops. Study draws no dice, research stays at its prior stage, and ritual applies no spell or debit until settlement. Native post-settlement tests complete them once. The new harvest exception is described above.
- **QA-P2-14.** The rest receipt, current sheet, and retry agree at 12 stamina after Endurance Elixir expiry. Prior arrival and prompt persistence, solo self-escape, remote assistance rejection, and the ordinary and bound reservoir conservation controls all passed. [Timing retests](independent-evidence-personal-beta/shared-py312.jsonl)

Earlier verified controls include rollback across public decision boundaries, all four persistent effect anchor types, native Keen Edge acquisition for the approved synthetic pairing, exact fractional crafting, secret capture provenance, remote anti-magic rejection, ritual-reserved mana, and source-pinned catalogue mappings. The old readers rejected the current save. Historical #17/#18 and M8.2/M8.3 migration controls passed.

## Beta backlog and full-world preparation

**BB-03 changes status.** It now has a native reproduction with gameplay overtaking a scheduled decision. BB-01 and BB-02 remain player rulings. BB-04 reproduced consistently for public and private stops. The completed rest block consumed its recovery benefit once and its HP and receipt survived save restoration and exact retry. Keep that interpretation in the backlog unless a ruling specifies different ordering. BB-05 is ledger evidence maintenance, BB-07 is connection cleanup, and BB-08 now has native positive and negative travel coverage. BB-06 has a verified no-event optimization. [Evaluated beta backlog](../BETA-BACKLOG.md)

Prepare the staged world and its required mechanical inventory together. Keep progression-critical origins, ancestry choices, spells, techniques, recipes, factions, shops, and quest resolutions tied to exact supported entries with verified acquisition. The readiness ledger still contains 181 staged spells, 99 staged binding techniques, 82 staged enchantments, and 46 staged consumables. Staged and partially supported entries may remain in the source catalogue. A required quest action that reaches one of their missing facets would block that world build. Preserve private world content in the authorized staging workflow. [Readiness ledger](../ledger.json)

Use a fresh, authored-world checkpoint for the next gate. Verify import and native character creation, an authored opening quest from acceptance to consequence, travel and arrival, one timed combat transition and private settlement, a market or workshop transaction, and trusted export, close, restore and retry. Select representative content actually used on the world path. Formal host latency and campaign activation remain separate decisions.

## Evidence

Corrected kit SHA-256 `a7626e2e8be9d6830ea5cfdc18ca0cd59f1c8a85133ffee4e70d16256470e96b`. All 653 archive members reconciled, including 548 runtime files at `28fbad3171efe642eb56e31755254820c83a9d0c` and 90 prior-reader files. The five earlier kit checksums, four synthetic seed receipts, migration fixture bytes, and all five original catalogue archives matched. The canonical production generator and regenerated ledger also matched. [Kit identity](independent-evidence-personal-beta/kit-identity.json)

| Run | Python 3.12 | Python 3.13 |
|---|---|---|
| Full discovery | 698 passed in 764.964 s. [Log](independent-evidence-personal-beta/full-py312.txt) | 698 passed in 783.229 s. [Log](independent-evidence-personal-beta/full-py313.txt) |
| Packaged scripted checks | 136 passed in 218.731 s. [Log](independent-evidence-personal-beta/kit-py312.json) | 136 passed in 227.226 s. [Log](independent-evidence-personal-beta/kit-py313.json) |
| Focused corrections and historical migrations | 27 passed in 94.821 s. [Log](independent-evidence-personal-beta/focused-py312.txt) | 27 passed in 76.755 s. [Log](independent-evidence-personal-beta/focused-py313.txt) |

The Python 3.13 suite reported 26 unclosed SQLite connection warnings. The Python 3.12 suite reported none. Both suites finished successfully. The timing and backlog probes reproduced their dispositions on both interpreters.

On Python 3.12, one-second activity with 80 extra lots and no due events issued 465 SQLite trace entries, close to 463 before the first shared hold implementation and down from 898 on `36374eb`. Trace counts include triggers and the caller's revision read. At 10,000 unrelated actors and events the local p95 was 29.652 ms for fixed binding start and 2.635 ms for a stored-mana quote. Unrelated documents and future events stayed unchanged. Timings were collected under concurrent load. [Activity trace](independent-evidence-personal-beta/hold-py312.json) · [Scale run](independent-evidence-personal-beta/scale-py312.json)

Reproduce the independent checks from the QA checkout with disposable synthetic saves:

```sh
export PYTHONPATH=review/m8/parallel:.:tests
python3.12 -B review/m8/parallel/independent-evidence-personal-beta/beta_boundaries.py
python3.12 -B review/m8/parallel/independent-evidence-personal-beta/kit_identity.py
python3.12 -B review/m8/parallel/independent-evidence-corrected-4/shared_timing.py
python3.12 -B -m unittest discover -s tests
```
