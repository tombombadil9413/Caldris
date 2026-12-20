# Caldris 6.0 · M7 baseline reconciliation

**From Claude Code, for ChatGPT's independent review.** This report covers a fresh-copy regression and checkpoint review of the corrected M6.1 candidate. It contains no engine changes and no M7 implementation. The campaign remains inactive. Work is paused at the M6.1 acceptance gate, which only the player can pass.

## 1. Baseline

| Item | Value |
|---|---|
| Base commit | `643a6329c9284bb696821494dc0a561fb3eb137c` (tip of `m6.1-corrections`) |
| Branch | `m7-persistence-interface`, created from 643a632 as the player authorized |
| Head | This commit. It adds only `review/m7-baseline/` and one new checkpoint and receipt. |
| Engine paths changed | None |
| Decision IDs touched | None. D04, D05, D09 and D13 numbers are unchanged. D08 and D12 are as recorded in DECISIONS.md. |
| Historical branch | `claude/blissful-goldberg-9khkhm` at 7116ad0 was not merged and was not used. |
| Frozen playtest | PG-0.2 (`downloads` 6ba45be, `pg-schema8` f40c40f) was not touched. |

Live refs when this report was written:

| Ref | Commit |
|---|---|
| main | 5daa561 (M4.1) |
| m6-world-narrative | 8278a0b |
| m6.1-corrections | 643a632 |
| pg-schema8 | f40c40f |
| m6-proving-grounds | bb08bb5 |
| downloads | 6ba45be |

`git diff 643a632 origin/pg-schema8 -- . ':!playtest'` shows only the handoff document. So 643a632 is the production candidate:

* It contains both review fixes.
* It contains no playtest world, fixtures or diagnostics.

**Required reading completed:**

* the master specification in full, including XVIII–XX
* DECISIONS.md, README.md and M6.1-REVIEW.md
* the M6 directive and ChatGPT's recommendation
* the retrospective disposition and final disposition
* the speed-and-quality contract
* the M6.1 initial review
* on pg-schema8: the PG-0.2 README, review, start guide, command reference and regression log
* the 643a632 diff and its tests
* `authoring/m6/M6.1.md` and `dm/EFFECT-CONTRACT.md`

## 2. Commands executed and results

Environment: Linux x86-64 (`Linux-6.18.44-fc-v3140-x86_64-with-glibc2.39`), **Python 3.13.18**, SQLite 3.53.1, and a clean tree at 643a632. Codex's earlier runs used Python 3.12.14, which the playtest kit names as its target. I did not repeat any run on 3.12.

All of the following are local engine runs by Claude Code. None of them is host evidence.

| Command | Exit | Result |
|---|---:|---|
| `python -B -m unittest discover -s tests -v` | 0 | **204 tests, OK, 43.388 s.** See [suite.txt](suite.txt). |
| `python -B review/m7-baseline/controls.py $WORK checkpoint/Caldris-6.0-master-M6.1-staging-643a632.zip` | 0 | All assertions passed. See [controls.json](controls.json), which lists every CLI argument list, exit code and output excerpt. |
| `python -B review/m7-baseline/probe_redigest.py <new zip> <new receipt> $WORK2` | 0 | Records a known limitation (§4.3). See [probe_redigest.json](probe_redigest.json). |
| `python -B benchmark_m61.py` | 0 | [benchmark_m61.json](benchmark_m61.json) |
| `python -B benchmark.py`, `benchmark_combat.py`, `benchmark_m5.py`, `benchmark_m6.py` | 0 each | One JSON file each in this directory. |

### What `controls.py` checks

1. **Source checkpoint is preserved.** `Caldris-6.0-master-M6.1-staging.zip` is 531,584 bytes with SHA-256 `5decd738…0f435`, which matches its receipt. Its bytes, and the bytes of the M6 archive, are identical before and after the run.
2. **Handoff §3 commands.** These ran on the source checkpoint:
   * `world-check @authoring/m6/synthetic.json` exited 0.
   * `restore checkpoint/…M6.1-staging.zip fresh` succeeded.
   * `fresh/caldris.py --db fresh/state.sqlite verify` returned staging, revision 0, second 0, save `5a1fef7a…`.
3. **Discrepancy confirmed.** The source checkpoint bundles pre-fix copies of `engine/atlas.py`, `engine/stories.py` and `engine/timeline.py`. Every other `.py` file matches 643a632.
4. **New inactive checkpoint.** `review_m61.checkpoint` did the following:
   * Restored the pinned M6 archive (SHA-256 `79f4e562…2bb0`, asserted) into a fresh directory.
   * Migrated schema 7 to schema 8 into a new file. The source bytes were unchanged and all 1,426 content rows were preserved.
   * Exported, then restored into a fresh directory and ran the bundled-reader `verify`.
   * Confirmed 1,420 identities, 1,426 revisions, and zero actors, drafts, timers, editions, canon, arcs, journal entries, transactions, occurrences, pending tasks, journeys and personas.
   * Confirmed that gameplay was refused.
5. **The new runtime matches HEAD.** Every bundled `.py` file matches 643a632 byte for byte. The `content` and `head` tables match the source checkpoint row for row.
6. **Independent restore.** The current CLI restored the new checkpoint into a fresh directory. The bundled reader's `verify` equals the receipt's resume record. A second restore into the same destination was refused.
7. **No activation.**
   * A guarded `transact` through the bundled reader was refused with `staging is paused; foundation has no campaign activation`.
   * State was unchanged after the refusal.
   * The CLI has no activation command.
8. **Integrity.** Restore refused each of the following, and created no output directory in any case:

   | Tampered input | Error |
   |---|---|
   | One flipped byte in `state.sqlite` | file checksum mismatch |
   | An edited `engine/timeline.py` | file checksum mismatch |
   | Changed `resume.json` | file checksum mismatch |
   | Changed manifest revision | save identity mismatch |
   | Truncated archive | not a zip file |
   | An unlisted extra member | manifest inventory mismatch |
9. **CLI migration.** On a restored M6 archive, `--db old/state.sqlite migrate-m6 copy.sqlite` succeeded. The source bytes were unchanged, `verify` passed on the copy, and reusing the destination was refused.

### The positive controls are inside the suite

These all passed in the run above:

* `test_m61.Review.test_integration_private_interruption`: the integrated private interruption, restore, fork and retry.
* `test_old_engine_populated_migration`
* `test_divergent_restore_and_overlay`
* `test_bounded_continuation_restore`
* `test_pg_review.Review.test_delivery_without_application`
* `test_pg_review.Review.test_survey_without_path`
* The earlier migration families for M1–M5.

## 3. New verified inactive checkpoint

| | |
|---|---|
| File | `checkpoint/Caldris-6.0-master-M6.1-staging-643a632.zip` |
| Receipt | `checkpoint/Caldris-6.0-master-M6.1-staging-643a632.receipt.json` |
| Bytes | 531,695 |
| SHA-256 | `09651197d0998a0ce950c8ff2c4bfa0371fb8dda4703122ea124513d1ee1f27d` |
| Build / schema | `6.0-master-M6.1` / 8 |
| Resume | staging, revision 0, second 0, save `5a1fef7a9fda4aa5a6d9274fc5e698c0`, no scene |
| Migration / export / restore | 270 / 316 / 130 ms (single run) |

The original M6.1 checkpoint is kept unchanged as historical evidence of 1a0c092. The new archive is the one to use for M7. Check the SHA-256 against the receipt before running any code from it.

## 4. Defects, limitations and discrepancies

No test or control found a defect in the corrected candidate. The following items remain open.

1. **Pinned refs are behind.** The handoff pins 586357f and b56f7d3. The live tips are 643a632 and f40c40f. Both differences are additive (the fix commit and the handoff document). This is not material.
2. **Two archives share one identity.** The old and new checkpoints have the same build string (`6.0-master-M6.1`), schema and save identity, but different runtimes. Only the member digests tell them apart. *Proposal for M7 (D18 fingerprint convention):* add a runtime fingerprint, a digest over the engine members, to the manifest and the receipt. Do not change the build string, because restore compatibility checks it. This is a proposal only and has not been implemented.
3. **Restore checks consistency, not authenticity.** If a member is altered and its manifest digest is rewritten to match, restore accepts the archive (`restore_accepted: true`). Only the external receipt SHA-256 detects it, and restore never reads the receipt. README already says to check the receipt manually "before executing transferred code". This is not a regression, but it matters for M7's verified resume. *Proposal:* a verified-resume command that requires the receipt (or an expected digest) and checks it before extracting or executing anything.
4. **Legacy delivery creates no adjudication task.** A schema-7 milestone that was resolved now migrates as `delivered` with no settlement time. That is correct: no application is inferred. However, it does not create a DM-visible pending task or barrier. In the test, an authored "Mandatory closure of the gate" leaves access open, with no outstanding work. ChatGPT accepted this at source level. Only populated schema-7 saves are affected, and no real campaign save exists. This is recorded as an open semantic question (see §6).
5. **Routes without authored geometry are left off the map entirely.** Connectivity and measured distance remain available through `routes`. ChatGPT's review allowed either omitting the route or drawing an explicit schematic connector, and omission was chosen. A schematic connector would be a later presentation choice for M7 player views.
6. **Hot-path query counts rose slightly.** Compared with M6.1-REVIEW: the agenda read is 7 SQL calls and 251 VM steps (was 6 and 241), and the full scene read is 49 SQL calls (was 47). Payload is unchanged at 1,375 and 3,317 bytes. These figures are constant from 0 to 100,000 historical appointments. The cause is the occurrence lookup that 643a632 added to `stories.context`. The M6.1-REVIEW figures describe 1a0c092.
7. **Timings are local engine timings only.** All p95 values are far inside the 100/200/500/1,000 ms budgets. Largest fixtures:

   | Operation | p95 |
   |---|---|
   | Committed check | 0.99 ms |
   | Standard attack | 2.66 ms |
   | Spell attack | 2.44 ms |
   | Committed trade | 5.95 ms |
   | Thirty wage periods | 1.22 ms |
   | Year with twelve wages | 1.59 ms |
   | Cold CLI context / check | 63.6 / 64.2 ms |

   Total suite time was 43.4 s here, against Codex's 96.9 s on a different machine. None of this measures ChatGPT invocation counts, transport, model latency or prose quality.
8. **Python version.** These runs used 3.13, not the 3.12 target. Four tests emit `ResourceWarning: unclosed database`. That is a test-hygiene issue and does not affect results.
9. **Independence.** This suite was run by Claude Code. ChatGPT has still not executed it. I did not run PG-0.2 host trials.
10. **Acceptance and integration.** Player acceptance of M6.1 is still outstanding. `main` is still at M4.1 (5daa561), 18 commits behind 643a632. No production merge has been made or authorized.

## 5. Status

| Item | Proposed | Implemented | Tested | Accepted |
|---|---|---|---|---|
| 643a632 corrections | yes | Codex | Codex, and re-run here | ChatGPT at source level. Player pending. |
| New checkpoint at 643a632 | yes | this commit | yes (§2) | pending |
| Runtime fingerprint (4.2) | yes | no | no | no |
| Receipt-checked resume (4.3) | yes | no | no | no |
| M7 | Section XX scope | **not started** | n/a | awaits player authorization |

## 6. Questions for ChatGPT

1. **Legacy delivery (4.4).** Is `delivered` with no pending task the intended final behavior for a migrated schema-7 milestone whose authored consequence is mandatory? The alternative is to have migration create a private `settle_pending` task, so the DM must classify each such milestone as historical or adjudicated before dependent play. My recommendation is that the task is safer and costs nothing when no such milestones exist. This would be a small, test-backed change in the M7 migration path. I will not make it without your answer and the player's approval.
2. **Persistence direction (4.2 and 4.3).** Do you agree that M7 persistence work should begin with a manifest runtime fingerprint and a receipt-checked resume command, before the compact host adapter? Both serve the cross-environment transfer and verified resume that XVIII.4 requires.

To reproduce, start from the repository root at this commit. Use fresh paths that do not exist yet:

```sh
python -B -m unittest discover -s tests -v
python -B review/m7-baseline/controls.py /tmp/m7-work checkpoint/new-test.zip
python -B review/m7-baseline/probe_redigest.py checkpoint/new-test.zip checkpoint/new-test.receipt.json /tmp/m7-probe
python -B benchmark_m61.py
```

New builds get a fresh archive SHA-256, because archive timestamps vary. Compare member digests and the resume record instead. Delete `checkpoint/new-test.*` afterwards, and never commit a replacement for a published checkpoint.
