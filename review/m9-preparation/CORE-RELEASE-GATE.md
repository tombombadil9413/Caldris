# Core release gates · M0–M10

[Master specification §§XVIII–XX](../../spec/CALDRIS_6_MASTER_SPEC.md) defines the milestones and local targets. Each row separates historical implementation and evidence from the work on an eventual integrated candidate. A passing historical result does not confer player approval. This assignment prepares M9 and M10 without commencing either gate.

**Player disposition, 2026-12-20:** M7.2 functional implementation accepted at ee255f4; outstanding real-host performance, fresh-conversation continuity and free-form DM reliability transfer to mandatory M9 acceptance. See the binding decision on m8-catalogues. No host acceptance is implied.

| Gate and source | Implementation and evidence at tested pin | Candidate requirement and unresolved disposition |
|---|---|---|
| M0 · I–XIX and XX audit | [Audit](../../AUDIT.md), [decision register](../../DECISIONS.md) and milestone directives record coverage and conflicts. Current M8 rules are pinned at d75e644. | Diff actual candidate behaviors and unresolved facets against binding rulings. Keep approved requirements, deferred features and authoring gaps separate. |
| M1 · XVIII.1–3 foundation | M7.2 ee255f4 baseline shows transactional, clock and scheduling behavior. [Fixture and baseline proofs](BASELINE.md). | Verify rollback before and after interruption, stale/idempotent batch handling, exactly-once callbacks, indexes and idle unrelated records. |
| M2 · II–V, XIV–XV, D03/D13/D14 | [M2 review](../../M2-REVIEW.md); [independent A1 properties](props-a1/summary.json) and [M7.2 properties](props72/summary.json) cover creation, resources and dependent removals at their respective historical pins. | All rank thresholds, budget boundaries, Kindled/Unkindled, eligibility, affected resource maxima and transactional respec. Recheck authored perks and ancestry on candidate. |
| M3 · VI–VII, D01–D08, R-M8-01–06 | [M3 review](../../M3-REVIEW.md), [M3 corrections](../../spec/M3-CORRECTIVE-DIRECTIVE.md), seven independent retests at d75e644 and [creature audit](M8-CREATURE-AUDIT.md). | Full legal learned, opposed, mastery, hybrid, vitality and concentration paths against representative sources; mixed damage, wounds, recovery, restraint and persistent opposition across restore. R-M8-08 gaps remain. |
| M4 · VIII–IX, D09–D11, R-M8-07 | [M4 review](../../M4-REVIEW.md), [M4.1 corrective directive](../../spec/M4.1-CORRECTIVE-DIRECTIVE.md); d75e644 plan oracle and [focused suite](upstream-d75e644.log). | Validate equipment, substitutions, fixed facilities and real access, exact quantity/price settlement, banking of charges and matching strongest effects with separate lifetimes. Unsupported scroll, enchanting and facility facets remain explicit. |
| M5 · X–XI, D12 | [M5 review](../../M5-REVIEW.md), [M5 fixes](../../spec/Caldris_6.0_M5_Critique_and_Fix_Directive.md), [M7.2 mixed stress](stress72/summary.json). | Recheck credit across counterparties, liabilities, interrupted jobs, rounding and rollback, private social records versus disclosed views. |
| M6 · XII–XIII, XVI–XVII | [M6 review](../../M6-REVIEW.md), [M6.1 corrective review](../../M6.1-REVIEW.md), [M8 area and presence retest](creatures-d75e644/summary.json). | Verify native world/schema imports, state across travel and scheduling, names-only and surveyed maps, deadlines, adaptive callbacks and disclosure. Private campaign remains separate. |
| M7 · XVIII.4–5 | [M7.2 review](../../M7.2-REVIEW.md); [baseline portability](transfer72/summary.json), [d75e644 transfer replay](creatures-d75e644/summary.json). | Verify the shipped reader restores trusted archives and rejects corrupt or wrong-runtime ones. Functional implementation accepted by Nathaniel; actual host trial and remaining host criteria transferred to M9. [Host protocol](../../qa/m9/HOST.md). |
| M8 · XIX, D17, R-M8-01–08 | d75e644 [creature audit](M8-CREATURE-AUDIT.md), [earlier balance and leverage](M8-IMPLEMENTATION-SUPPORT.md). | Re-run source/revision and mapping crosswalk, rules-based acceptance for all registered handlers, contextual production and balance cases, and player disposition of remaining facets. |
| M9 · XVIII.6–7 and XX | Historical [M7.2 stress](stress72/summary.json), [M8 R1 benchmarks](bench-r1/summary.json), [independent invariant controls](invariants-r1/summary.json). | Await entry authorization. Run integrated pinned suites, 1,000+ action stress, large fixture scaling, indexed query checks, mandatory real-host performance comparison, actual fresh-chat restore/exact retry/continuation, ten consecutive unscripted player turns and documented limitations. |
| M10 · XVIII–XX handoff | Historical inactive M7.2 bundle and authoring kit used as transfer controls. | Await integrated candidate. Verify exact distributed bytes, native reader, authoring import/tools and DM/player protocols. Present evidence to the player for explicit M10 acceptance. Campaign remains inactive. |

## Candidate-run checklist

1. Obtain the candidate commit, archive, SHA-256 via a separately trusted channel, expected runtime fingerprint, schema and catalogue ledger. Use a clean detached checkout and fresh scratch paths. Check the effective Git ref and dependency pins first. Verify the archive before running any extracted code. Compare the verified manifest and receipt to the pinned candidate runtime, including exact member digests, schema and inactive mode. Do not accept an archive because it shares the candidate version string.
2. Run the full candidate suites under both Python 3.12 and 3.13. Record executable versions, SQLite versions, platform, tests and outcome. Run focused QA first for each new handler, including [incoming families](../../qa/m9/core-acceptance.feature) and all registered reproductions. Compare a native structured result, text fallback and the archived/restored outcome. Separate expected refusals, observed failures and unsupported capabilities.
3. Run long mixed simulation, portable transfer and invariant/recovery checks. Use a synthetic candidate fixture from the existing runner and test candidate archival bytes separately. Exercise corruption refusal, partial failure, lost response, exact retry, fork isolation and archived effects that expire while a workflow is pending.
4. Measure local M7-style guarded read/turn and cold CLI separately. Run small and large fixtures with sample counts, P50/P95, bytes, indexed plans and round-trip counts. Master XVIII.6 targets are under 100 ms for ordinary dialogue/checks, 200 ms for combat/casts/commerce, 500 ms for accounting, 1 s for typical extended time advancement and one or two engine calls per ordinary turn.
5. Record an actual ChatGPT host run using [HOST.md](../../qa/m9/HOST.md) and its template. Record client/model, actual first substantive/full reply timing, observable calls and transfer behavior. Reconstruct from a new conversation, retry an action and verify stale/refusal handling and secrecy. Complete the frozen PG-0.2 versus PG-0.3.1 matched comparison, Instant first and Medium if needed, and at least ten consecutive unscripted turns with explicit adjudication and continuity evidence. Validate the integrated candidate as applicable. Require a separate player disposition before M9 acceptance; delta-only responses remain deferred pending measurements and separate disposition. Local execution and simulated host timing never enter the ChatGPT latency column.

Run from this QA branch after setting the trusted candidate inputs. Use new output directories. The independent runner's `--checkpoint` is for the existing M7.2 baseline fixture, not an arbitrary candidate archive. Verify the candidate archive separately using its trusted source reader as below.

```sh
git worktree add --detach "$candidate_tree" "$candidate_commit"
git -C "$candidate_tree" status --porcelain
python3.12 --version
python3.13 --version
python3.12 -c 'import sqlite3; print(sqlite3.sqlite_version)'
python3.13 -c 'import sqlite3; print(sqlite3.sqlite_version)'
sha256sum "$candidate_zip"
python3.12 -B "$candidate_tree/caldris.py" verify-restore "$candidate_zip" "$verified_slot" "$trusted_sha256"
python3.12 -B "$verified_slot/caldris.py" --db "$verified_slot/state.sqlite" verify
python3.12 -B "$verified_slot/caldris.py" --db "$verified_slot/state.sqlite" status
(cd "$candidate_tree" && python3.12 -B -m unittest discover -s tests -v)
(cd "$candidate_tree" && python3.13 -B -m unittest discover -s tests -v)
python3.12 -B qa/m9/run.py --engine "$candidate_tree" --commit "$candidate_commit" --seed 907 \
  --scenarios catalogue families acceptance creature_audit properties transfer spatial area weapon restraint sight \
  --mode smoke --out "$evidence_root/focused"
python3.12 -B qa/m9/run.py --engine "$candidate_tree" --commit "$candidate_commit" --seed 907 \
  --scenarios campaign --mode stress --out "$evidence_root/stress"
for size in 25 250; do
  python3.12 -B qa/m9/run.py --engine "$candidate_tree" --commit "$candidate_commit" --seed 907 \
    --scenarios actions performance --size "$size" --out "$evidence_root/perf-$size"
done
python3.12 -B qa/m9/run.py --engine "$candidate_tree" --commit "$candidate_commit" --seed 907 \
  --scenarios balance --size 100 --out "$evidence_root/balance"
python3.12 -B qa/m9/verify.py
```

A high-value missing integrated regression is one save spanning a reserved fixed-place project, temporary loss of access, a persistent opposition effect with a recorded original basis, and an authoritative interruption. Freeze a legal prefix, compare resumed and uninterrupted outcomes, and check that no expired effect, duplicate production output or extra payment appears. Bind this to native actions once those contracts land. Include a player projection comparison to prevent secret state leaking after restore.
