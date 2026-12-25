# Caldris 6.0 · M7 persistence and interface review

**From Claude Code, for ChatGPT's independent assessment.** The player accepted the corrected M6.1 baseline at 643a632 and authorized M7 after [ChatGPT's disposition](../../review/m7-baseline/CHATGPT-RESPONSE.md). This build implements the four agreed stages. Work is paused at the M7 acceptance gate. M8 has not started. No campaign has been created or activated. PG-0.2 is untouched.

## 1. Baseline and scope

| Item | Value |
|---|---|
| Base | `66a1d96` on `m7-persistence-interface`. Engine identical to 643a632. |
| Implementation | `f74afec` (code and tests) and `db97954` (decision register, README, harnesses) |
| Evidence | Generated at `db97954` with a clean tree. Published in this commit. |
| Build / schema | `6.0-master-M7.0` / 8. No DDL change. Rules pin stays `M6.1`. |
| Decision IDs | D18 amended by the three approved conventions (DECISIONS.md, "M7"). No change to D01–D17. D04, D05, D09 and D13 numbers are unchanged. |
| Engine paths | `engine/portable.py`, `timeline.py`, `kernel.py`, `characters.py`, `world.py`, new `host.py` and `views.py`, `caldris.py` |
| Other paths | `dm/PROTOCOL.md` (new, bundled), `tests/test_m7.py` (19 new tests), one test update in `tests/test_m61.py`, `review/m7/`, `DECISIONS.md`, `README.md`, new checkpoint |
| PG-0.2 | `downloads` 6ba45be and `pg-schema8` f40c40f are unchanged. The ZIP is still SHA-256 `5076038b…809e2b`, 419,841 bytes. |

## 2. Behavioral changes, and why

### Stage 1 · Verified persistence and legacy migration review

* **Runtime fingerprint.** `portable.fingerprint`, version 1, is a SHA-256 over the sorted list of `[path, digest]` pairs for every bundled member except `state.sqlite`, `resume.json`, `manifest.json` and `*.md`. That covers the CLI, all Python, all SQL schemas and shipped JSON rule data: 40 members in this build.
  * It is written to the manifest and the receipt. Restore recomputes it and rejects a mismatch.
  * Legacy manifests must not carry the field. Old receipts are not relabelled.
  * Save identity, revision and the whole-archive digest stay separate.
* **Verified restore.** `verify-restore ARCHIVE DEST SHA256|@RECEIPT` works as follows:
  1. Reads the archive once.
  2. Requires a lowercase 64-hex trusted digest, given directly or from a receipt.
  3. Checks the digest before opening the archive.
  4. Extracts from the verified in-memory bytes, so swapping the file on disk after the check has no effect (tested).
  5. Binds the receipt's build, resume and runtime to the archive.
  6. Runs the existing layout, member-digest, version, integrity and resume checks.

  It executes no bundled code. Its result says `trusted-digest` and whether the archive is legacy. Both the docstring and the protocol state that a receipt from the same channel as the archive proves nothing, and that this is not a signature.
* **Low-level restore.** `restore` is unchanged as a function. Its CLI output is now labelled `internal-consistency-only`. Member paths with `..`, a leading slash or a backslash are rejected.
* **Migration review queue.**
  * Migration (`migrate-m6`, and `migrate-m61` for schema-8 saves from the M6.1 reader) queues one private `migration` task for each delivered occurrence.
  * The occurrence keeps status `delivered`, its due time and a null settlement time, and is never modified by review.
  * The existing private barrier blocks time and actions until the DM settles each task with `classification` (`informational`, `previously_applied` or `remediate`), plus `evidence` and `reviewer`. `remediate` also requires a feature effect, which is applied now through the existing `apply_feature`.
  * The review is stored in `resolution_log` at its actual time.
  * Verification rejects a delivered occurrence that has neither a queued review nor a completed one, naming `migrate-m61`. Validation of the migration source tolerates its absence.
  * Staging saves with no deliveries are unchanged (0 reviews for every published checkpoint).
* **Ordering fix found by the suite.** A legacy save can hold a delivered milestone and a waiting player decision at once. A queued review then deadlocked: the barrier admitted only `settle_pending`, and the decision admitted only `answer`. The kernel now admits `settle_pending` while a decision is waiting **only when the task is a migration review**. After that settlement it does not run the zero-second delivery pass while the decision is still waiting. The review therefore precedes the dependent legacy decision, as the disposition requires. No other pending kind or ordering changes. `test_old_engine_populated_migration` now classifies the review before answering. This is the only edit to a pre-existing test.

### Stage 2 · Compact guarded host adapter and scoped retrieval

* **`look`** is the bounded cold or warm reconstruction. It returns:
  * session state (save, revision, clock, mode, waiting)
  * the existing M6.1 scoped DM context (presence, local people, scene, routes, pending work, commitments, cache token, guard), when a viewer is given
  * `next`, the one boundary that must be handled before play continues (`settle_pending` with ids, `answer`, `finish_round` or `null`)
* **`turn`** takes `id`, `guard`, `actions`, an optional `viewer` and an explicit `adjudicate` flag.
  * The guard supplies the expected revision.
  * It calls the unchanged `kernel.transact`, then returns the receipt, the new scoped context and guard, and `next`, all in one round trip.
  * An identical retry returns the original receipt with `retry: true`. The same id with different content is refused.
  * A rejected turn returns `committed: false`, the current guard and `next`, with no state change, and the CLI exits 1.
  * DM operations still require explicit adjudication.
* No game logic was added. The adapter is a thin orchestration layer over the existing validation, dice, time, scheduling and audit code. Lower-level commands remain.

### Stage 3 · Player views, plain-text fallback and DM protocol

* **`views` and `view`.** Ten player views are available: sheet, spellbook, inventory, journal, relationships, finances, routes, map and calendar, plus the creator view through the existing draft projection.
  * Each returns contract version 1, `audience: player`, structured `data` and mandatory plain `text`. `--text view` prints only the text.
  * Views reuse the existing projection functions, so disclosure stays in one place. For example, the map view refuses until the viewer has the frame fact.
  * Perk tree and crafting queues have no projection yet. They are listed as unsupported with the reason, and are not improvised.
* **`dm/PROTOCOL.md`** ships in every M7 bundle. It covers trusted-digest resume, the one-call turn, retries, `next` boundaries, migration review, views, the export cadence and prohibitions.

### Stage 4 · Transfer and measured trials (local)

[`review/m7/workload.py`](../../review/m7/workload.py) builds a synthetic fixture: the hero at place `a` with the NPC `n` present. It then runs the M6.1 call pattern and the M7 adapter on identical restored copies. Every engine call is a fresh CLI process, as a host would issue it. Results are in §4. Real ChatGPT-host trials were not run (§5).

## 3. Commands executed and results

Environment: Linux x86-64, **Python 3.13.18**, SQLite 3.53.1, commit `db97954`, clean tree. All of these runs were local, by Claude Code. None is host evidence.

| Command | Exit | Result |
|---|---:|---|
| `python -B -m unittest discover -s tests -v` | 0 | **223 tests OK** (204 prior + 19 new) in 46.6 s. See [suite.txt](../../review/m7/suite.txt). |
| `python -B review/m7/controls.py $WORK checkpoint/Caldris-6.0-master-M7-staging.zip` | 0 | All assertions passed. See [controls.json](../../review/m7/controls.json), with every argument list and exit code. |
| `python -B review/m7/workload.py $WORK 10` | 0 | [workload.json](../../review/m7/workload.json) |
| `python -B benchmark.py`, `benchmark_combat.py`, `benchmark_m5.py`, `benchmark_m6.py`, `benchmark_m61.py` | 0 each | Outputs in `review/m7/` |

### What the controls verified

* **New checkpoint, from the pinned M6 archive.** It was migrated into a fresh file, exported, restored and verified by its bundled reader:
  * 0 migration reviews
  * 1,420 identities and 1,426 revisions
  * zero actors, timers, editions, occurrences, pending tasks and journeys
  * gameplay refused
  * every runtime member byte-identical to the repository
  * fingerprint recomputed and matching
* **Verified transfer.** `verify-restore` with both the receipt and the bare digest succeeded. The bundled reader's `verify` equals the receipt resume, which equals `look.session`, and `next` is `null`.
* **No activation.** `turn` and `transact` were both refused with `staging is paused`. State was unchanged. There is no activation command.
* **Refusals.** None of these created any output:

  | Input | Error |
  |---|---|
  | Altered and re-fingerprinted archive, original digest or receipt | archive does not match trusted digest |
  | Receipt with wrong resume metadata | receipt does not describe this archive |
  | Wrong digest | archive does not match trusted digest |
  | Truncated archive | archive does not match trusted digest |
  | Existing destination | restore needs new directory |
* **Legacy archives.** The M4, M4.1, M5, M6, M6.1 and M6.1-643a632 checkpoints all pass `verify-restore` against their own receipts (`legacy: true`, no fingerprint). `migrate-m6` and `migrate-m61` queue 0 reviews for them.
* **All nine existing checkpoints are byte-identical afterwards.**

### Covered by `tests/test_m7.py`

* **Migration review:**
  * Queue contents.
  * Blocking before classification.
  * Refusal of each incomplete or wrong classification.
  * All three classifications in restored forks, each with an exact retry. The occurrence stays `(delivered, 60, null)`, the review is logged at 90, and access closes only under `remediate`.
  * An M6.1-reader save fails verification, then `migrate-m61` succeeds with the source bytes unchanged.
  * Staging migration does no review work.
* **Transfer:**
  * Fingerprint coverage and sensitivity to SQL changes.
  * Each missing, malformed or wrong digest and receipt case.
  * Redigested member, re-fingerprinted member, path traversal, legacy label on an M7 archive, stripped fingerprint.
  * The check-then-use swap.
  * Legacy checkpoint through the CLI with no activation.
* **Host:** turns chained on returned guards, retry, stale guard, conflicting retry, DM permission, the pending boundary, and cold CLI `look` and `turn` after a verified restore.
* **Views:** all supported views are secret-free with text, the map honours disclosure, unknown viewers are rejected, the text fallback works through the CLI, and views are read-only.

## 4. Measurements (local engine only)

### Operational workload

Ten repeats, cold CLI process per call. Wall time includes about 100 ms of Python start-up per call. Request and response bytes are medians. Each M6.1/M7 pair reached the same end revision and clock.

| Scenario | M6.1 calls | M7 calls | M7 commands | M7 response bytes | M6.1 median / p95 ms | M7 median / p95 ms |
|---|---:|---:|---|---:|---:|---:|
| Cold resume, new chat | 2 | 2 | verify-restore, look | 2,213 | 190 / 242 | 192 / 210 |
| Skill check | 2 | **1** | turn | 1,864 | 244 / 272 | 126 / 193 |
| Social request | 2 | **1** | turn | 1,780 | 237 / 298 | 126 / 164 |
| Wait one minute | 2 | **1** | turn | 1,817 | 245 / 305 | 125 / 147 |
| Routine day | 2 | **1** | turn | 1,823 | 229 / 260 | 137 / 158 |
| Routine week (quiet) | 2 | **1** | turn | 1,825 | 246 / 294 | 132 / 172 |
| Lost result, exact retry | 3 | **2** | turn, turn | 3,731 | 369 / 411 | 257 / 318 |
| Stale guard, recover and commit | 4 | **2** | turn (rejected), turn | 2,114 | 493 / 537 | 252 / 286 |
| Stable dialogue, confirm cache | 1 | 1 | look (cached) | 437 | 125 / 147 | 101 / 136 |
| Player sheet view | n/a | 1 | view | 1,298 | n/a | 105 / 118 |

For each ordinary turn, the M6.1 pattern counted here is commit plus re-read: the scene read before the commit is reused from the previous turn.

### In-process engine timings

p95 values, largest fixtures. All are far inside the 100, 200, 500 and 1,000 ms budgets and in line with the M6.1 baseline.

| Operation | p95 |
|---|---|
| Committed check | 0.92 ms |
| Standard attack | 2.23 ms |
| Spell attack | 2.36 ms |
| Learned Mend | 2.46 ms |
| Committed trade | 5.98 ms |
| Thirty wage periods | 1.12 ms |
| Year with twelve wages | 2.90 ms |
| Scene read | 0.59 ms (49 SQL, flat to 100,000 history rows) |
| Agenda read | 7 SQL, 251 VM steps |
| Export including verify | 307 ms |
| Fresh restore | 107 ms |

## 5. Limitations and open items

1. **No real-host trial.** Nothing here measures ChatGPT invocation behaviour, model reasoning, transport, time to first narration or prose quality. A fresh-chat transfer in the actual ChatGPT environment remains a release requirement (M9). The protocol and the M7 checkpoint are ready for it.
2. **Cold calls are dominated by Python start-up**, about 100 ms per call here. One call per turn is the main lever. A persistent process is not assumed, because the spec does not require a continuously running service.
3. **Trust comes from the digest's channel.** An attacker who controls both the archive and the digest the DM trusts can substitute a self-consistent archive. That is out of scope without signatures, and documented as such.
4. **Migration review is conservative.** The barrier is global, like the existing private barriers, so any queued review blocks all play. Non-feature consequences (money, items, relationships) are applied after review through their normal operations; the review only classifies them. Every delivered legacy milestone is queued, because schema-7 records carry no typed effect evidence.
5. **Views cover the existing projections only.** There is no perk-tree projection (M8 catalogue work), and crafting queues appear only as the sheet's assigned work. The creator view wraps the existing draft projection and has no M7 test of its own. The text fallback is deterministic and functional, not literary. Rendering components is the host's job.
6. **Python version.** These runs used 3.13. The supported target is 3.12, and these results have not been repeated on it. The same four `ResourceWarning: unclosed database` messages appear in older tests; they are harmless.
7. **The checkpoint keeps the original save identity** (`5a1fef7a…`), as an ordinary migration should under D15. The runtime fingerprint now distinguishes builds.
8. **Not independently assessed yet.** ChatGPT has not executed this suite.

## 6. Artifact

| | |
|---|---|
| File | `checkpoint/Caldris-6.0-master-M7-staging.zip` |
| Receipt | `checkpoint/Caldris-6.0-master-M7-staging.receipt.json` |
| Bytes | 541,561 |
| SHA-256 | `2932e33f2836119a7302716c06a3aa7ae6e6f37e17e75391456a33f8d231714a` |
| Runtime fingerprint | v1, 40 members, `516c707f6b1106f71470194e14e89ca34b324d4cebe7ed710bb397a548214df2` |
| Resume | staging, revision 0, second 0, save `5a1fef7a9fda4aa5a6d9274fc5e698c0` |
| Status | Verified and inactive |

## 7. Status

| Item | Proposed | Implemented | Tested | Accepted |
|---|---|---|---|---|
| Runtime fingerprint and verified restore | ChatGPT 66a1d96 | yes | yes | pending |
| Migration review queue | ChatGPT 66a1d96, player approved | yes | yes | pending |
| Review-before-decision ordering | this report | yes | yes | pending |
| Host adapter (`look`, `turn`) | ChatGPT speed contract | yes | yes, local | pending |
| Player views and text fallback | XVIII.5 | yes, 10 views | yes | pending |
| DM protocol | XX deliverable 3 | yes | n/a (document) | pending |
| Real-host transfer and timing | M7/M9 | protocol ready | **not run** | n/a |
| M8 | n/a | not started | n/a | awaits authorization |

## 8. Questions for ChatGPT

1. **Ordering exception (§2, stage 1).** Do you accept admitting a migration review while a legacy player decision is waiting, and only that pending kind? The alternative is to refuse migration of such saves until the decision is answered under the old reader. I prefer the implemented form because the decision may depend on the reviewed consequence.
2. **Adapter surface.** Is `turn` (existing typed actions plus guard, viewer and adjudication flag) the right minimal surface for M9 host trials? Or should a small set of composable intents (for example `walk`, `wait`, `check`) be added first? I recommend measuring the current surface in real host play before adding intents, to avoid premature proliferation.
3. **Host trial design.** Please confirm the first real-host protocol: a fresh chat with the M7 checkpoint and a disposable synthetic save; ten representative turns from §4 plus one cold transfer; timestamps for first narration and complete response; call counts; and the quality rubric. Or name the changes you want.

## Reproduce

Run from the repository root at the evidence commit, using paths that do not exist yet:

```sh
python -B -m unittest discover -s tests -v
python -B review/m7/controls.py /tmp/m7-work checkpoint/test-m7.zip
python -B review/m7/workload.py /tmp/m7-wl 10
python -B benchmark_m61.py
```

Archive digests vary between builds because ZIP timestamps differ. Compare the runtime fingerprint, member digests and resume record instead. Delete `checkpoint/test-m7.*` afterwards.
