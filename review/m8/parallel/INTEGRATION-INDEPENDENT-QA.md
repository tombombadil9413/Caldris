# M8 Phase 2 independent acceptance review

**Recommendation: hold promotion of `4570dcbb73036106bf9c4b2a43acf04b11ac0a72`.** The original QA-P2-03 through QA-P2-08 reproductions now behave as expected. Adjacent native scenarios uncovered one regression in the effective-presence correction and two pre-existing defects. The highest impact is a successful timed action that discards the destination of a completed trip. Correct these findings in one candidate and replay the affected tests alongside the passing controls below.

Tested the exact delivery from `m8-parallel-integrated` in a separate checkout. All fixtures were synthetic. The host was exercised through its local guarded interface. Shared-host acceptance and campaign activation remain pending. This review changes QA files only.

## Consolidated findings

### QA-P2-09 · High · A timed action can undo arrival

- **Reproduction.** Start a background walk from A to B. Advance until 600 seconds remain, then apply Leather Wax to carried boots in one transaction. In a separate run, advance until 60 seconds remain and charge an accessible bound reservoir with 1 MP. Both actions report success at the arrival second. B is discovered and the journey is removed, but the character is at A. The charge debits 1 MP and the wax treatment registers. With ordinary `advance`, the same route ends at B. Trusted archive export and restore preserve the incorrect location in both failing paths.
- **Cause.** The arrival callback in `stories.due` calls `atlas.locate`, which saves B. The item and charging paths in `professions.dispatch` save their actor document loaded before advancement. That write restores the old place after the callback has removed the journey.
- **Disposition.** Pre-existing. Both variants reproduce at the prior `28911bf` delivery. Compose time-advancing action writes with scheduler writes in the same transaction. Apply the action's inventory and resource deltas to the authoritative post-advance actor, or enforce an existing activity restriction before advancement if a particular action is already disallowed by the rules. Preserve completed arrival, mana conservation, successful treatment, exact retry and interruption semantics. Cover both variants with tests at the arrival second and with a save round-trip. [Current reproduction](independent-evidence-final/new-probes-py312.jsonl) · [Prior reproduction](independent-evidence-final/comparison-28911bf-py312.jsonl)

### QA-P2-10 · Medium · A solo traveler cannot attempt an approved self-escape

- **Reproduction.** Apply Root Grip to a target at a place. Let the hampered target begin an ordinary solo background walk. Issue `release_condition` as that same target using the authored STR/Athletics escape. The current build returns `target out of reach` before drawing dice and the traveler stays at half pace. The prior delivery resolves the same request with faces 20 and 1, removes the hold, and resumes full pace without losing distance earned.
- **Cause.** The new call to `atlas.colocated` in `adjudication.release` runs for self-escape. Its travel logic assumes a shared party even when the two actor IDs are identical.
- **Disposition.** Regression introduced by the QA-P2-04 patch outside the zone path. Apply physical co-location to assistance between distinct actors. Keep the source, route, turn and escape checks for self-release. Add a solo travel test alongside existing shared-party escape, remote assistance and fixed-zone controls. [Current reproduction](independent-evidence-final/new-probes-py312.jsonl) · [Prior reproduction](independent-evidence-final/comparison-28911bf-py312.jsonl)

### QA-P2-11 · Medium · The host requires an answer but loses the decision prompt

- **Reproduction.** Schedule a player-facing decision with an opaque ID and a distinct prompt at second 600. A guarded host turn that advances 600 seconds returns the prompt in `notices`. A Leather Wax application completing at the same second commits the treatment and requires `answer`, but its receipt and returned context omit the prompt. A cold host look shows the decision ID without its prompt after either operation.
- **Cause.** The wax path discards the scheduling result from `timed_activity`; the host's pending-decision boundary projects only an ID and the required command.
- **Disposition.** Pre-existing. Project the current decision's existing player-visible notice from the scheduled row in the host boundary, including cold reconstruction. Preserve privacy for unrelated notices and private settlement. Assert the full prompt survives a timed completion, exact retry and reload. Retest the 599/600/601-second rollback controls. [Host reproduction](independent-evidence-final/new-probes-py312.jsonl) · [Prior host reproduction](independent-evidence-final/comparison-28911bf-py312.jsonl)

## Original findings and retained controls

| Finding | Independent result |
|---|---|
| QA-P2-01 and QA-P2-02 | Remote Counterspell and Dispel refused without mana debit, dice, or revision change. A manufactured dose without a paid project is rejected at checkpoint. |
| QA-P2-03 | Timed wax followed by a transfer rolled back with zero draws at 599, 600, and 601 seconds. A standalone application at 600 committed once and blocked further action until the decision was answered. Answer followed by transfer then succeeded. Instantaneous use can still share a transaction. QA-P2-11 covers delivery of the prompt. |
| QA-P2-04 | An origin zone rejected a traveler with zero draws, damage, or changes. The original zone identity and fixed-place tests still apply. QA-P2-10 covers a separate effect of the co-location change. |
| QA-P2-05 | The runtime rejected an 18 MP voluntary spend against 20 current MP and 3 reserved MP. Current MP, reservation and revision stayed unchanged. The exact spendable portion remains available. |
| QA-P2-06 | Acquired the authored perk natively. A 1 MP charge took 60 seconds without the perk and 40 with it, with a matching 1 MP debit. A two-point charge interrupted at 50 seconds credited and debited one whole point. QA-P2-09 covers settlement with a simultaneous journey callback. |
| QA-P2-07 | After two native transfers, the recipient's inventory projected only `{"mp": 12}` under capture. Checkpoint validation retained and checked the private maker and recipe project records. |
| QA-P2-08 | All nine executable rows moved out of staged. The ledger regenerated byte-for-byte and the summary differed only in the recorded regeneration parent. Six rows are labelled tested and three mapped under the ledger's existing definitions. The independent run exercised all three thrown doses and manufactured and consumed one Mana Elixir. The elixir held 28 MP in escrow, paid 24 MP at standard quality and restored exactly 24 MP on use. |

The separate four-anchor matrix passed remote rejection and legal local Dispel for creature effects, ritual recovery, fixed zones and container-bound Arcane Seal. Legal casts paid once, retried exactly and refused unauthorized replay. Native combined controls covered the fixed workshop and grant lifecycle, Keen Edge acquisition in the approved synthetic pairing, area/zone prevalidation, temporary VIT expiry, charged reactions, and trusted restore with active ritual and capture commitments. In the combined mana probe, 14 capture MP stayed held while a ritual settled for 3 personal and 1 bound MP. Production then created one dose with 12 paid MP.

The fixed forge produced two daggers with exact fractional material debits, refused a foreign grant and omitted private grant information. Authored workshop closure settled 30 seconds of earned work, released the claim and refused resumption. [Native control evidence](independent-evidence-final/)

## Immutable artefacts and migrations

| Check | Result |
|---|---|
| Corrected-3 SHA-256 | `a98d9e5356fdeb44da39e651ed9ac22b37fdaa447d5707ca7ae09d4ebf4779d5` |
| Exact kit sources | 636 members reconciled, including 531 runtime files at `305ce9eeb0d427387022377172af75719e43faaa` and 45 files for each prior reader. Runtime fingerprint `8f0de06392ee0a6a7184a73778ca79bf280f2e10299e3681c4a035c41ccf1281`. |
| Existing assets | Three earlier kit hashes, four synthetic seed receipts, four historical input files and all five authored catalogue archives matched. Canonical production generator check passed. |
| Historical saves | Eight targeted migration tests passed on each interpreter, covering #17, #18, M8.2 live holds and M8.3 trusted ward restoration with legacy opposition refused. Both prior packaged readers refused the current runtime save. |

[Kit identity and migration logs](independent-evidence-final/) · [Previous independent review at 5335086](https://github.com/tombombadil9413/Caldris/blob/5335086fc679a45fae5a22962e4a1a3d7d339083/review/m8/parallel/INTEGRATION-INDEPENDENT-QA.md)

## Regression and local performance

| Run | Python 3.12.14 | Python 3.13.5 |
|---|---|---|
| Full discovery | 679 passed in 818.908 s. [Log](independent-evidence-final/full-py312.txt) | 679 passed in 839.045 s. [Log](independent-evidence-final/full-py313.txt) |
| Packaged scripted checks | 117 passed in 254.601 s. [Verifier output](independent-evidence-final/kit-py312.json) | 117 passed in 258.590 s. [Verifier output](independent-evidence-final/kit-py313.json) |
| Focused integration and seam regressions | 140 passed in 232.778 s. [Log](independent-evidence-final/focused-py312.txt) | The 140 tests are included in full discovery. |
| Targeted migration run | 8 passed in 43.950 s. [Log](independent-evidence-final/migrations-py312.txt) | 8 passed in 48.501 s. [Log](independent-evidence-final/migrations-py313.txt) |

Python 3.13 emitted 28 unclosed SQLite connection warnings in full discovery, compared with 30 on the prior delivery. Python 3.12 emitted none. Both suites exited with code 0. Independent probes found the same three gameplay failures on both interpreters. [Python 3.12 probes](independent-evidence-final/new-probes-py312.jsonl) · [Python 3.13 probes](independent-evidence-final/new-probes-py313.jsonl)

At 10,000 unrelated actors and 10,000 future events, fixed binding starts measured 20.441 ms p95 and stored-mana quotes 0.870 ms p95. The small fixture measured 38.203 ms and 0.753 ms p95 respectively. Each row uses 60 samples per operation. Unrelated documents and future events stayed unchanged. These are local measurements collected with suites running concurrently. They do not establish formal host latency or comparative scaling. [Raw timing results](independent-evidence-final/scale-py312.json)

A separate 60-sample probe isolated the new scheduler check using instantaneous scene actions. A 64-action transaction measured 8.457 ms p95 against 7.859 ms on `28911bf`. The trace counted 129 versus 2 reads of the singleton state row, including the caller in both traces. The current loop reads the state for the boundary and again for the next action's clock. This is bounded and added 0.598 ms to the measured p95, with no threshold failure established. The same state read can serve both checks. [Current trace summary](independent-evidence-final/batch-current-py312.json) · [Prior trace summary](independent-evidence-final/batch-28911bf-py312.json)

## Reproduce

From the delivery checkout, use the QA branch's `recheck.py` and `kit_identity.py` in the indicated paths. All commands use synthetic test saves.

```sh
export PYTHONPATH=review/m8/parallel:.:tests
python3.12 -B review/m8/parallel/independent-evidence-final/recheck.py
python3.12 -B review/m8/parallel/independent-evidence-final/kit_identity.py
python3.12 -B review/m8/parallel/independent_phase2_completion.py
python3.12 -B review/m8/parallel/independent_anchor_matrix.py
python3.12 -B review/m8/parallel/independent-evidence-final/batch_timing.py
python3.12 -B review/m8/gen_production.py --check
python3.12 -B review/m8/ledger.py ./ledger-recheck
cmp review/m8/ledger.json ./ledger-recheck/ledger.json
python3.12 -B -m unittest discover -s tests
```
