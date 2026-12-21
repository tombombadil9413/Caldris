# M8 Phase 2 independent acceptance review for corrected delivery 4

**Hold promotion of `36374eb676b93312f23c3522f2c5140819c16296`.** QA-P2-09 through QA-P2-11 pass in their original scenarios. The time-advancing action audit exposed three additional issues. Foreground crafting can credit time after a workshop closes. Study, research and ritual completion can proceed while a private consequence is pending. A rest receipt can report stamina above the committed value. The previous delivery also exhibits these issues.

The review used the pinned integrated commit in an isolated QA checkout. All saves are synthetic. The publication contains QA evidence and reproductions. The candidate and campaign remain in staging.

## Newly reproduced findings

### QA-P2-12 · High · Foreground work credits time after workshop closure

**Reproduction.** Give a worker access to a native fixed forge, start a dagger project, and schedule a world feature that closes the forge's location at second 30. A 120-second foreground `work_project` credits all 120 seconds and commits a save that passes validation. The same project run through `queue_project` and a 120-second generic advance stops earning work at second 30 and releases its claim. A foreground project whose permit naturally expires at second 30 also credits exactly 30 seconds. Both closure paths refuse the next new work action.

**Cause.** Foreground work checks workshop access at its start and can cap elapsed time to a permit expiry known in advance. The scheduled closure interrupts registered work and facility claims. The foreground worker has neither, so the action refreshes its actor and adds the full elapsed interval. Refreshing the document alone cannot recover the actual interruption time.

**Disposition.** Pre-existing. Correct the synchronous path using the same access-loss settlement boundary or register an equivalent transaction-local work interval. Ensure that time before closure earns credit once, paid inputs remain reserved and later work requires restored access. Verify the same behavior before, at and after the work completion second, including replay and restore. [Candidate reproduction](independent-evidence-corrected-4/shared-py312.jsonl) · [Prior delivery](independent-evidence-corrected-4/prior-delivery-py312.jsonl)

### QA-P2-13 · Medium · A private scheduler boundary does not defer dependent completion

**Reproduction.** Arrange a private milestone in the actor's place at the exact second when a prepared study interval, a research stage, or a ritual completes. The host returns `settle_pending`, but spell study already rolls and learns the spell, research already advances the stage, and the ritual already pays and applies its spell. With a player decision at the same second, the corresponding controls keep earned progress and defer completion.

**Cause.** Scheduled advancement records the private stop in the pending queue and returns `decision_required: false`. These consumers check the public-decision flag when deciding whether to apply completion. A private settlement gates the next request, after the present request has already resolved the affected outcome.

**Disposition.** Pre-existing. Carry a common stop reason or check the pending consequence before dependent completion and RNG. Retain earned progress so the action can resume from the boundary after settlement. Keep the private task's payload out of the player result. Add exact-boundary and earlier-interruption cases for spell learning, research and ritual payment. The reviewed M6 rule calls for blocking dependent actions until mandatory consequences settle. [Candidate reproduction](independent-evidence-corrected-4/shared-py312.jsonl) · [Prior delivery](independent-evidence-corrected-4/prior-delivery-py312.jsonl) · [M6 decision](../../m6-assessment/CHATGPT-RECOMMENDATION.md)

### QA-P2-14 · Low · Rest receipt reports stamina the character does not have

**Reproduction.** Drink an Endurance Elixir, spend stamina, and finish a 600-second rest at the elixir's expiry second. The exact rest receipt reports 18 SP, while the committed actor has 12 SP at its normal maximum. Retrying returns the same 18 SP receipt.

**Cause.** Rest calculates stamina using the maximum captured at action start and constructs the receipt before final resource clamping. Expiry and the clamp leave the correct saved value.

**Disposition.** Pre-existing. Project the committed post-clamp resource values. Verify that the rest receipt, fresh sheet and exact retry agree when temporary maxima expire. The save held the correct 12 SP in the reproduced case. [Candidate reproduction](independent-evidence-corrected-4/shared-py312.jsonl) · [Prior delivery](independent-evidence-corrected-4/prior-delivery-py312.jsonl)

## Requested retests and retained controls

| Scope | Independent outcome |
|---|---|
| QA-P2-09 | Leather Wax and bound charging preserve actual arrival and discovery, and both survive trusted export and restore. Wax consumes one lot, bound charging debited and stored 1 MP. Early interruption of the full application rolls back. |
| QA-P2-10 | The solo traveler can escape Root Grip using two draws. The character returns to full pace and keeps five seconds of distance. Assistance from a distinct remote actor still fails before dice. |
| QA-P2-11 | The prompt survives the timed wax completion, ordinary advance, exact retry and a cold host look, including after a trusted restore. An unrelated notice stays out of the reconstruction. |
| Ordinary reservoir | A 2 MP exact-arrival charge debited and stored 2 MP, left the character at the destination and replayed after trusted restore. A public decision 61 seconds into that interval settled just 1 MP. Answering then advancing finished the original journey. The prior delivery overwrote arrival for the ordinary reservoir too. |
| Earlier QA | Retained the public decision batch barrier, remote Counterspell/Dispel and fixed-zone locality, captured-dose provenance and privacy, ritual reservation, Reservoir Keeper rate, ledger dispatch, and four persistent effect anchors. The native cross-mana case still pays 3 personal and 1 bound MP for the ritual while preserving capture escrow, then produces one 12 MP dose. |
| Workshop, effects and source | The approved synthetic fixed forge and Keen Edge flow, fractional debits, background claim closure, captured Mana Elixir, three area doses, and temporary VIT expiry continue passing. Finding QA-P2-12 covers a different foreground closure path. |

The team changed the shared clock code to save held actor documents before advancing and reload them after scheduled callbacks. I traced its consumers through the runtime and tested the original item, charge, and travel paths alongside project access, spell learning, research, ritual completion, and expiry. The new helper preserves actor writes in the arrival cases. It does not encode the semantic stop conditions required by QA-P2-12 and QA-P2-13.

The correction leaves timed item application and both kinds of reservoir charging available while walking, while ordinary rest, activity and training require stationary access except under reviewed onboard conditions. Whether to revise those gameplay permissions is an open rules question, separate from the defects above.

## Artifact, regression, and performance evidence

The corrected kit SHA-256 is `b4af085e3e97b0b8d98c44c97a92100c798f9091f8f5f2bd629c48e04c7c31dc`. The identity check reconciled all 644 archive members, including 539 files at runtime commit `80fbc7c9480ffb5037ddbf58bb2d51893924f858` and all 90 files from the two prior readers. It matched all four earlier kit hashes, four seed receipts, the M8.2 and M8.3 migration files and the five original catalogue archives. The canonical production generator check passed. The regenerated readiness ledger matched byte for byte. [Kit identity](independent-evidence-corrected-4/kit-identity.json)

| Run | Python 3.12.14 | Python 3.13.5 |
|---|---|---|
| Full discovery | 688 passed in 752.073 s. [Evidence](independent-evidence-corrected-4/full-py312.txt) | 688 passed in 761.307 s. [Evidence](independent-evidence-corrected-4/full-py313.txt) |
| Packaged scripted checks | 126 passed in 214.287 s. [Evidence](independent-evidence-corrected-4/kit-py312.json) | 126 passed in 220.241 s. [Evidence](independent-evidence-corrected-4/kit-py313.json) |
| Historical migrations and corrective tests | 17 passed in 61.885 s. [Evidence](independent-evidence-corrected-4/focused-py312.txt) | 17 passed in 38.161 s. [Evidence](independent-evidence-corrected-4/focused-py313.txt) |

The full Python 3.13 run reported 26 existing unclosed SQLite connection warnings. Python 3.12 reported none. Four additional targeted tests covering harvest interruption, study, research, and ritual-rest settlement also passed on Python 3.12. The previous readers rejected the current save layout. [Shared-action test log](independent-evidence-corrected-4/shared-regressions-py312.txt)

At 10,000 unrelated actors and 10,000 future events, the 60-sample local test measured 36.362 ms p95 for fixed binding start and 2.759 ms p95 for a stored-mana quote. Unrelated actors and future events stayed unchanged. The scene batch trace reduced 64-action singleton state reads from 129 to 66, including the caller. Both timing probes ran alongside regression jobs. They do not establish shared-host latency or a statistically reliable comparison with the previous delivery. [Scale](independent-evidence-corrected-4/scale-py312.json) · [Batch trace](independent-evidence-corrected-4/batch-py312.json)

A separate native one-second activity probe traced the added per-actor cost. With 80 additional gear lots, a complete action plus the caller's revision lookup issued 898 SQLite trace entries versus 463 on the previous delivery. That includes trigger repetitions. Across 40 samples, median latency was 21.371 ms versus 10.899 ms. The extra validation scales with the acting character's inventory, even when the scheduler writes no actor fields. This is a local measurement under concurrent load. [Current activity trace](independent-evidence-corrected-4/held-activity-py312.json) · [Previous activity trace](independent-evidence-corrected-4/held-activity-prior-py312.json)

## Reproduce

From the QA branch with the tested runtime and the published QA files:

```sh
export PYTHONPATH=review/m8/parallel:.:tests
python3.12 -B review/m8/parallel/independent-evidence-final/recheck.py
python3.12 -B review/m8/parallel/independent-evidence-corrected-4/shared_timing.py
python3.12 -B review/m8/parallel/independent-evidence-corrected-4/kit_identity.py
python3.12 -B review/m8/parallel/independent_phase2_completion.py
python3.12 -B review/m8/parallel/independent_anchor_matrix.py
python3.12 -B -m unittest discover -s tests
```

[Previous independent review at e190efc](https://github.com/tombombadil9413/Caldris/blob/e190efcdb1ae28eb2b45d169a8182d49be36f8b2/review/m8/parallel/INTEGRATION-INDEPENDENT-QA.md)
