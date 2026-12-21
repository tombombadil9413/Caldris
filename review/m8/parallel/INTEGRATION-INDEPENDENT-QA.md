# M8 Phase 2 independent verification, consolidated findings

**Recommendation: hold 28911bf for correction.** The review continued after findings on the user's instruction and reports the observed defects together. Production and the immutable kits were not changed.

- **Delivery:** 28911bf66984974418f9d6170bb5c6876b5f6860. Last engine commit 24fca2ac7d395f87d46bbabc5b1686a1ccfdbda0. Test and runtime files match the delivered pin. The independent QA branch adds evidence and reproductions only.
- **Kit:** digest 3ac7c08dc73c876e9b6b7b41fa1947d5c7b65d8e153e49032f013aecb259ad7d. All 524 packaged runtime files and both 45-file prior readers matched the corresponding pinned Git trees. The two earlier kits retained their published digests. Five original source catalogue archives matched the common development baseline. [Identity evidence](independent-evidence-3/identity.json)
- **Existing blocker corrections:** the original QA-P2-01 Counterspell and creature-targeted Dispel requests refuse cross-location resolution before dice or payment. The Seal correction also follows the container instead of the caster. QA-P2-02 rejects unpaid capture at the shared checkpoint. [Independent Python 3.12 kit receipt](independent-evidence-3/kit-py312.json) · [Independent Python 3.13 kit receipt](independent-evidence-3/kit-py313.json)

## Findings

| ID | Severity | Observed behavior |
|---|---|---|
| QA-P2-03 | High | **Timed item use permits a later action across an unanswered decision.** The Leather Wax treatment and subsequent transfer both committed when a player decision fell exactly at second 600. The decision remained waiting. At second 599 the application refused atomically. At second 601 the batch validly finished without reaching the decision. |
| QA-P2-04 | High | **Persistent zones can hit an actor in transit.** A native background journey had been moving for 10 seconds. The actor's effective presence was a journey from A to B, while the stored place still said A. Fire Vortex at A accepted the exposure, drew three times and dealt 2 HP to the traveler. |
| QA-P2-05 | Medium | **Voluntary resource spending can consume reserved ritual MP.** With 20 current MP and 3 reserved, an ordinary resource-spend request for 18 committed, leaving 2 MP with the ritual's 3 MP reservation still open. |
| QA-P2-06 | Medium | **Reservoir Keeper does not accelerate bound charging.** The donor bought the real perk, which projected a 150% transfer rate. A 1 MP bound transfer still took 60 seconds instead of 40. The donor correctly lost exactly 1 MP. |
| QA-P2-07 | Low, disclosure review | **The recipient's inventory exposes internal capture provenance.** After a dose changed hands twice, the last recipient's inventory contained the original maker's actor ID and manufacturing project ID. The maker was different from the direct sender. |
| QA-P2-08 | Medium | **Native consumers are listed as staged.** The reproducible ledger marks nine installed paths staged: two captured-energy formula rows, two captured doses, three thrown area doses, Endurance Elixir and Repair Resin. This understates fixture/native coverage and makes the ledger unsuitable as the sole account of readiness. |

[Native reproductions and observations](independent-evidence-consolidated/native-probes.jsonl) · [Timing and ledger boundaries](independent-evidence-consolidated/timing-and-ledger.jsonl)

### Correction boundaries

- **QA-P2-03:** Enforce the scheduled player-decision barrier between actions and classify timed item application as terminal. Preserve instantaneous use, ordinary elapsed time, exact retry, and visibility of the decision. The bound-charge positive control already correctly refused a non-terminal batch before mutation.
- **QA-P2-04:** Recurring zone exposure uses the actor document's place field. Validate effective presence against the fixed zone location for every target before any draw, and keep in-transit and shared-travel encounter semantics explicit. Retain same-place, duplicate-in-round, expiration and mixed-target controls.
- **QA-P2-05:** Voluntary MP spending should consult spendable MP while the ritual is open. Genuine resource loss still needs its separately approved interruption or completion-failure handling. The current spend command bounds only current MP.
- **QA-P2-06:** Route both reservoir transfer paths through the pinned transfer percentage. The bound path reads reservoir_transfer_speed while the authored perk supplies reservoir_transfer_pct. Check full and partial accrual, conservation, and non-Keeper controls.
- **QA-P2-07:** Project a player-facing dose description or explicitly authorized provenance rather than returning the checkpoint's raw capture record. Keep the complete record available for save reconciliation.
- **QA-P2-08:** Have the generator enumerate gated but available dispatch paths and distinguish implementation from acquisition. Preserve range, authority, ingredient and fixture restrictions. The ledger reproduced byte for byte, so the classification discrepancy is in the generator's coverage rules.

## Completed passing controls

- **Deployment artifact and migration:** 103 bundled tests passed under each interpreter. The eight targeted migrations independently covered #17, #18, M8.2 live holds, and the M8.3 ward without reconstructed legacy opposition. Prior readers refused the current layout. [Migrations](independent-evidence-3/migrations.txt)
- **All four persistent effect anchors:** creature effects and ritual recovery follow their recipients. Zones and Arcane Seal keep their actual location. Each native remote test had zero draws and no debit; each legal counterpart paid once, retried exactly, and refused unauthorized replay. [Anchor matrix](independent-evidence-3/anchors.json)
- **Paid provenance and conservation:** started a real crystal project, held 14 capture MP, then opened a ritual using both personal and bound mana. The simultaneous state survived verified export and restore. Ritual completion spent 3 personal MP and 1 bound MP, kept capture escrow intact, and the later project manufactured one dose with 12 paid MP. The runtime refused unpaid and over-supplied fixtures in its checkpoint checks.
- **Workshops and acquisition:** native synthetic fixed-forge manufacture produced two daggers with exact material debits and refused a foreign grant before mutation. Native authored closure settled 30 seconds of earned work, released the claim and prevented resume. The kit and native tests confirmed the approved synthetic Keen Edge pairing, exact bill and DM authority before receipt replay. This evidence does not widen that pairing to other binding techniques. [Forge proof](independent-evidence-consolidated/fixed-forge.json)
- **Lifecycle, authorization and expiry:** native combined and spell suites exercised area target prevalidation and replay, per-target round limits, temporary VIT expiry and clamp, Clear Thought and Mirror Guard, room and grant scopes, ancestry opposition and source-pinned anti-magic. Passing duplicate guards do not cover the in-transit zone defect. [Focused native suite](independent-evidence-consolidated/seams-py312.txt)
- **Local scale:** 60 samples per operation using Python 3.12.14. At 10,000 unrelated actors and 10,000 future events, fixed binding start was 9.705 ms p95 and bound mana quote 0.741 ms p95. Unrelated documents and future events stayed unchanged. Shared host and end-to-end player latency were outside this local measurement. [Scale evidence](independent-evidence-consolidated/scale.json)

## Reproduction

From the QA worktree:

    PYTHONPATH=review/m8/parallel:.:tests python3.12 -B review/m8/parallel/independent_phase2_completion.py
    PYTHONPATH=review/m8/parallel:.:tests python3.12 -B review/m8/parallel/independent_anchor_matrix.py
    python3.12 -B review/m8/gen_production.py --check

## Completed regression runs

Both full runs used the delivered runtime and test files with unittest discovery. The focused tests and independent probes were collected separately.

| Interpreter | Full regression | SQLite connection warnings |
|---|---:|---:|
| 3.12.14 | 665 passed in 505.219 s | 0. [Log](independent-evidence-consolidated/full-py312.txt) |
| 3.13.5 | 665 passed in 544.376 s | 30. [Log](independent-evidence-consolidated/full-py313.txt) |

The focused Python 3.12 suite passed 136 tests. The native cross-system probes reproduced on both interpreter versions. The packaged-runtime identity, canonical catalogue pins, ledger regeneration, 8 targeted migrations, both kit verifiers and local scale checks are complete for this pin. These passing controls coexist with the specific acceptance findings above. [Python 3.13 native probes](independent-evidence-consolidated/native-probes-py313.jsonl)
