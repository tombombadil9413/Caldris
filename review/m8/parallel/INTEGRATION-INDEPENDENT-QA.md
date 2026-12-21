# M8 independent Phase 2 retest, anchor correction

**Acceptance recommendation: hold 28911bf.** The Arcane Seal correction passes, including all four supported persistent anchor shapes. All eight targeted historical migration tests passed. A new high-severity terminal-timing defect requires correction under Phase 2 of 652c020. [Previous independent report](https://github.com/tombombadil9413/Caldris/blob/a886529/review/m8/parallel/INTEGRATION-INDEPENDENT-QA.md)

## Identity and migrations

- Tested delivery 28911bf66984974418f9d6170bb5c6876b5f6860 on an independent QA branch. Its last engine change is 24fca2ac7d395f87d46bbabc5b1686a1ccfdbda0.
- The corrected kit's SHA-256 matched 3ac7c08dc73c876e9b6b7b41fa1947d5c7b65d8e153e49032f013aecb259ad7d. Both prior immutable kits retained their exact published digests. The new kit's runtime files match the Git tree at b2cf0e04c0090a74faf380666b54a84581d49801 excluding the documented planning files. Both bundled prior readers independently match their pinned trees. The M8.2 holds and M8.3 ward inputs and receipts match the repository fixtures. Five original catalogue archives match the common development baseline. [Identity results](independent-evidence-3/identity.json)
- Python 3.12 ran the #17 M8.0 frozen-seed reader tests, #18 inherited M8.1 guard and managed-battle cases, the M8.2 live-holds upgrade and the M8.3 ward upgrade with no retroactive opposition basis. All 8 tests passed. [Migration log](independent-evidence-3/migrations.txt)

## Arcane Seal and all four persistent effect types

The original remote seal reproduction was refused without mana spend, RNG, revision advance or loss of the seal. In the independent native transaction matrix, each remote attempt was refused before rolls, payment or attempt-history writes. Each correct-location attempt paid 3 MP, consumed the effect, yielded the same receipt on authorized retry and refused an unauthorized replay.

| Persistent effect | Independent location control |
|---|---|
| Creature effect (Barkskin) | Moved the recipient away from the original location after casting. Dispel followed the recipient. |
| Ritual recovery (Accelerate Recovery) | Completed a native ritual, then moved its recipient. Dispel followed the recipient. |
| Zone (Fire Vortex) | Moved the caster away. Dispel remained anchored to the fixed zone location. |
| Arcane Seal | Moved the caster away. Dispel remained anchored to the closed container. |

Fixture setup moved the relevant actor to a valid pinned alternate place. Spell creation and Dispel used native requests. Code review identified all four calls to the opposition basis writer. [Original Seal probe](independent-evidence-3/original_seal.json) · [Four-anchor matrix](independent-evidence-3/anchors.json) · [Reproduction](independent_anchor_matrix.py)

## QA-P2-03 · High · Timed treatment can cross a pending player decision

**Expected.** A scheduled player decision is a terminal game-time boundary. Later actions in the batch must not commit before the decision is answered. The clock may settle an eligible treatment exactly at the boundary.

**Observed.** A native batch applied Leather Wax to an owned pair of boots and then transferred the boots to another character. The decision was scheduled for second 600, the treatment's exact completion time. Both actions committed, the treated boots moved to the recipient, and the decision remained unanswered. The ordinary follow-up request refused until that same decision was answered. The fixture used regular schedule, use-item and transfer actions.

**Cause.** The kernel's preflight list of terminal operations omits the time-advancing branch of use_item. The transaction loop checks private pending rows between actions but does not recheck the player-decision barrier. The treatment path accepts the completed elapsed interval and drops the returned decision notice.

**Correction and retest.** Enforce the player-decision barrier between batch actions as well as at entry. Treat time-advancing consumables as terminal or explicitly refuse subsequent actions after an interruption, while preserving ordinary instantaneous use and the scheduled-answer path. Test a decision before, exactly at, and immediately after treatment completion. Assert legal elapsed time, notification, no early move or resource debit, and stability on retry.

Run the reproduction from the QA worktree:

    PYTHONPATH=review/m8/parallel:.:tests python3.12 -B review/m8/parallel/independent_timed_dose_probe.py

[Probe](independent_timed_dose_probe.py) · [Evidence](independent-evidence-3/timed-dose.json)

## Outstanding gate work

Both independent kit verifiers completed successfully before shutdown on Python 3.12.14 and 3.13.5, each passing 103 bundled scripted tests and the native kit checks. I stopped the independent full suites for the new high finding, which the kit does not exercise. [Python 3.12 receipt](independent-evidence-3/kit-py312.json) · [Python 3.13 receipt](independent-evidence-3/kit-py313.json) Full suite results, scale work and broader unfinished seam verification still need a new corrected pin. The candidate, previous artifacts and production remain untouched.
