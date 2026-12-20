# Independent QA handoff · Caldris 6.0

**Disposition — return four rule defects and one API defect to engine development.** All five reproduce on R1 and on the subsequent [O1 snapshot](check-o1/summary.json). No corruption was observed in the tested recovery paths. The existing suites pass, including [all 280 R1 tests](full-r1.log). The independent negative controls cover boundaries those results leave open.

This is preparation under [f0ecfa1](../../spec/START_HERE_CODEX_M9_QA.md). Work was confined to QA code and evidence. No production edits, catalogue integration, live state, campaign activation, branch merge or formal M9 acceptance. The frozen playtest remains separate. [Progress history](STATUS.md) · [issue register](issues.json) · [commands and implementation](../../qa/m9/README.md).

## Review queue

| Priority | Reproduction on R1 | Expected and observed | Corrective boundary |
|---|---|---|---|
| 1 | [QA-001 · Dawn Chorus](check-r1/spatial-0/events.jsonl) | Mend rejects a recipient in a different place. A group cast claiming 1 m spends 10 MP and heals the remote recipient from 16 to 21 HP. | Check effective co-presence for every recipient before payment or rolls. Test mixed groups and willingness separately. |
| 1 | [QA-003 · Fireball](check-r1/area-0/events.jsonl) | At 260 of 288 travel seconds a traveller is struck at the origin for 9, a local for 13. Six MP spent. After arrival the same request refuses. | Resolve actual presence, including moving and paused travel, before accepting exposure. Preserve independent per-target rolls and legitimate encounter exceptions. |
| 1 | [QA-004 · Longsword](check-r1/weapon-0/events.jsonl) | The same 8 misses with Bladed Weapons, hits for 4 with Archery at 100 m. The equipped catalogue blade has no such delivery mode. | Validate eligibility from the held weapon and allowed usage before range, proficiency, reactions or ammunition. Check legitimate thrown and finesse modes. |
| 1 | [QA-005 · Arcane Snare](check-r1/restraint-0/events.jsonl) | Voluntary walking accrues 59 seconds with the hold still active. A restrained combatant cannot move. | Enforce the movement restriction at departure and resumption. Test foreground, background, expiry, escape and distinct passenger cases. |
| 2 | [QA-002 · Repeated XP source](check-r1/transfer-0/events.jsonl) | A new turn duplicating a prior grant exits 1 with a raw uniqueness error. No grant duplicated and no semantic table changed. | Refuse through the documented invalid-turn envelope. Retain database uniqueness and exact-ID retries. |

QA-001 first observed on S5, QA-003 on A1, QA-004 and QA-002 on M7.2, QA-005 on R1. See the register for source references, scope and exact single-case commands. The first two share a spatial policy but have distinct execution paths. Resolve them before interpreting group balance. The weapon issue can inflate a build's attack results even without a spell. The QA matrix uses only legal skill and weapon pairings. A passing fix needs refusal without state changes plus successful eligible controls. Reviewers should keep a failed test open until a pinned retest supports closure.

## QA1 · Reproduction and authority

| Snapshot | Commit | Independent execution |
|---|---|---|
| M7.2 | ee255f4f1225bdea94d02277a9d158aa5d25fe72 | [229/229 on 3.12.14 and 229/229 on 3.13.5](BASELINE.md) |
| M8 S5 | c2a0e144d610adba50599483b5315f3957565fc4 | [37 focused](m8-tests.log) |
| M8 A1 | d5fab402aeaeb14559d5306962e00cede91ac4ae | [46 focused](a1-tests.log) |
| M8 R1 | 105853c89680fa6cbd6adb299eaec8b4a492af10 | [51 focused](r1-tests.log), also included in [280 full](full-r1.log) on 3.12.14 |
| M8 O1 + questions | 61af371a997aaba1974996601142979eaaf338c8 | [56 focused](o1-tests.log) on 3.12.14, no full rerun on this pin |

**Last focused retest.** O1's [crosswalk](check-o1/catalogue-0/events.jsonl) matches 67 programs with 26 explicit exclusions and 253 unmapped spells. [Blindfold](sight-o1/sight-0/events.jsonl) correctly refused a visual check after restore and exact retry at second five and allowed it at second six. This tests out-of-battle duration only. The interpretation of vision penalties still requires review. The R1 matrix and measurements below remain pinned to their original builds.

Rulings were proposals on S5. Commit a05c6b4 records player approval of R-M8-01–05. Prefer that decision record to the remaining pending text in M8 STATUS §5–6. This matters for actual presence and for distinguishing hostile spell attacks from opposed checks. A ruling does not supply an executable handler.

The [trusted baseline](pin72/baseline-0/events.jsonl) passed digest verification before extraction and bundled execution. Schema 8, revision and clock zero, inactive staging, 1,420 identities, 1,426 revisions and no live actors or timers. The R1 checkout imports that older checkpoint into disposable slots and resolves new spell mappings from its own registry. [R1 metadata](check-r1/summary.json) pins code, runtime fingerprint, source files, environment and artifact digests. Synthetic fixture UUIDs and guard stamps are run-specific. Replay the scenario, not old guard strings.

From the QA branch repository root, with the engine commits fetched, run the following in fresh directories.

```sh
B=ee255f4f1225bdea94d02277a9d158aa5d25fe72
R=105853c89680fa6cbd6adb299eaec8b4a492af10
O=61af371a997aaba1974996601142979eaaf338c8
git worktree add --detach ../cal-o1 "$O"
git worktree add --detach ../cal-72 "$B"
git worktree add --detach ../cal-r1 "$R"
(cd ../cal-72 && python -B -m unittest discover -s tests -v)
(cd ../cal-72 && python3.13 -B -m unittest discover -s tests -v)
(cd ../cal-r1 && python -B -m unittest discover -s tests -v)
python -B qa/m9/run.py --engine ../cal-72 --commit "$B" --scenarios baseline campaign --mode stress --out ../qa-long-72
python -B qa/m9/run.py --engine ../cal-r1 --commit "$R" --scenarios campaign --repetitions 3 --out ../qa-smoke-r1
python -B qa/m9/run.py --engine ../cal-r1 --commit "$R" --scenarios properties campaign balance --mode mixed --size 100 --out ../qa-mixed-r1
python -B qa/m9/run.py --engine ../cal-r1 --commit "$R" --scenarios actions performance --size 25 --out ../qa-local-r1
(cd ../cal-o1 && python -B -m unittest discover -s tests -p 'test_m8*.py' -v)
python -B qa/m9/run.py --engine ../cal-o1 --commit "$O" --scenarios sight --out ../qa-sight-o1
python -B qa/m9/test_tools.py -v
python -B qa/m9/verify.py
python -B qa/m9/run.py --engine ../cal-r1 --commit "$R" --scenarios catalogue restraint area spatial weapon transfer --out ../qa-failures-r1
python -B qa/m9/run.py --engine ../cal-o1 --commit "$O" --scenarios catalogue restraint area spatial weapon transfer --out ../qa-failures-o1
```

The last two commands should each return 1 with exactly the five findings above. A traceback or missing case requires investigation. Historical outputs use separate folders for some cases. The [runner README](../../qa/m9/README.md) includes the intermediate pins and upstream benchmark commands. The integrity checker reconciled 42 scenario runs and 66 hashed outputs. Seventeen recorded failures are repetitions of the five findings across snapshots. Twelve blocked events include repeated unavailable capabilities. Counts of logged events, scenarios and upstream tests have different denominators.

## QA2 and QA3 · State, exploits and recovery

* [Three R1 smoke runs](smoke-r1/summary.json) committed 59, 56 and 56 actions for seeds 907–909. [M7.2 stress](stress72/campaign-0/timeline.json) reached 1,203 actions over 6,319,538 seconds. [S5](mixed8/campaign-0/timeline.json) and [R1](invariants-r1/campaign-0/timeline.json) each committed 375 over 3,801,470 seconds on seed 907. The stress run is on M7.2 only.
* The directed prefix covers creation, a finite offer, rollback after a valid trade, XP, spell practice, research, batch production, a traumatic wound, Mend, sparring, reaction cost, equipment conflicts, NPC memory, private journal separation and interrupted travel. A deadline can be missed. At second 60 the private barrier stops travel. The test restores, adjudicates, retries, resumes and verifies arrival and 30 wages. State-dependent exploration then selects legal checks, travel, activity, rest, advancement of time, expenditure and casting. Scripted outcomes and exploration are reported separately.
* [Expanded properties](invariants-r1/properties-0/events.jsonl) on R1 and [M7.2](invariants-m72/summary.json) each recorded 98 commits, 12 expected refusals and 15 retries. D08 has 2,304 exact contribution comparisons including reversal. D09 includes 82 load values and an in-memory strongest-benefit projection. A separate native crafting and respec sequence tests a warning at 200%, successful DC16 entry, restore, failure at 600 seconds, seven internal damage, shutdown, retry and no automatic reactivation. Critical-band arithmetic was probed. The native sequence exercises the overloaded band only.
* Further controls cover D13 three-perk closure, reserve and fractional balances, charge recovery, competing payments, lethal deadlines, vitality recursion, safe rest, concentration expiry and the 3,599/3,600 eligible-second mana boundary. On R1 a restored Arcane Snare keeps the defender's tie and releases on a one-point win. The local area control verifies individual damage and one cost. These do not exhaust all mastery, reaction, consent, hostile and opposition combinations.

## QA4 · Content and balance

[Crosswalk](check-r1/catalogue-0/crosswalk.csv) · [manifest and mapping results](check-r1/catalogue-0/events.jsonl) · [exceptions](check-r1/catalogue-0/exceptions.json) · [economics](check-r1/catalogue-0/market.csv) · [builds](invariants-r1/balance-0/matrix.csv).

Five ZIP manifests reconcile with 320 spells, 150 perks, 330 items and materials, 100 enchantments, 150 recipes, 80 consumables, 100 creatures and 10 ancestries. The derived layer adds 100 bindings and 80 alchemy formulas. Six approved price revisions are separate from identity count. No differences found in tested source copies, references, recipe inputs and outputs, unit labels, price pins, perk graph and aptitude checks, enchantment capacity fields or ledger hashes. The name collision between leather material and leather armor calls for ID-based selection. Exact signature screening cannot exclude semantically overlapping prose. Prerequisite graph consistency alone cannot establish that every perk is attainable in play.

Mapped spells were 8 → 45 → 58 → 62 from baseline through R1. R1 reports 8 ready, 54 tested and 1,364 staged revisions across all families. Of the 62 programs, 23 have explicit exclusions and 258 spells lack programs. The crosswalk checks program validation and cited test method presence. It does not equate an existing method with full facet coverage. QA-001 and QA-003 demonstrate why even an entry with positive tests needs integration checks. Staged rows can contain useful numeric fields, including functioning equipment profiles, without all authored behavior being playable.

**Economic sensitivity.** All 230 non-binding recipes have positive material spread at the latest reference retail. At hypothetical realizations of 60%, 75% and 85%, respectively 51, 11 and 8 fail to exceed input cost. Field Clot consumes 23.5 copper of inputs for a 24 copper output over 900 work seconds. Packaging is included in the 23.5 copper. The remaining 0.5 copper must cover labor, failure risk and fees. Review channel economics before inferring viable professions from retail margins. These scenarios are sensitivities, not new price rules. Calculations retain integer microcopper. Break-even basis points round upward for display alone.

**Build assumptions.** Thirteen profiles × two aptitudes × five levels produce 130 rows per snapshot. Start at level 1 with an imported synthetic origin, no perks, legal selected gear and permitted unspent points. Progress to 4, 10, 20 and 30 at exact XP thresholds. Raise priority attributes to seven in order, then spend remaining points in registry order. Practice 100, 175, 200 and 400 additional hours on the primary skill or selected Arcane track. Kindled profiles learn Force Dart and Mend. A healer starts Radiance, other Kindled profiles start Arcane. Unkindled mage rows are noncasting comparisons. The artifact row models an Enchanting specialist without endgame artifacts. All three [M7.2](builds-m72/balance-0/matrix.csv), [A1](builds-a1/balance-0/matrix.csv) and R1 matrices match byte for byte.

* Enumerate attack faces against defense 13, with a successful natural 20 doubling base dice, and compare zero DR with DR 2. Incoming pressure uses +4, 1d8+2 against the build's defense and worn armor. The primary DC15 column measures threshold success only. No general skill stacking. Magic uses native Learned quotes and full-pool cast counts without regeneration or vitality. Mend is uncapped potential before missing HP and recovery restrictions.
* Each physical trial asks whether four independent attacks reach 24 total damage against that unarmored target. There are 10,000 common-seed trials per row with 95% Wilson intervals. This measures one damage threshold, not encounter win rates. No retaliation, movement, active defense or ammunition scarcity within four shots. The L1 warrior reaches the threshold 968 times (9.68%, 9.12–10.28%). Do not pool correlated rows. Native end-point controls validate a shortbow shot into leather with ammunition, and one Dart and Mend.
* The L1 extreme Kindled allocation yields 5.475 expected Dart damage per action and MP versus 3.525 for the archmage, with 16 versus 24 HP. At L30 both reach 11.725 against the fixed defense. A fixed low defense saturates accuracy. Challenge any proposal to rebalance using that target alone. Retest against approved opponents, defensive gear, sustained resource pressure and reaction choices once playable. No numerical change recommended.

## QA5 · Local performance and player trial

Median / nearest-rank p95 in milliseconds. Each cell uses 25 timed samples and one separate SQL trace. JSON measurement, setup, cloning, semantic verification and evidence writing occur outside the timed host calls. Local Python 3.12.14, SQLite 3.53.1, Linux x86-64. Action clones ran during regression testing, so do not attribute every timing difference to code. See [M7.2](bench-m72/performance-0/events.jsonl), [A1](bench-a1/performance-0/events.jsonl), [R1](bench-r1/performance-0/events.jsonl), [baseline actions](actions-m72/actions-0/events.jsonl) and [R1 actions](actions-r1/actions-0/events.jsonl) for calls, bytes and trace counts.

| Probe | M7.2 | R1 |
|---|---:|---:|
| Lookup among 1,420 identities | 0.015 / 0.027 | 0.015 / 0.026 |
| Viewer context | 0.360 / 0.443 | 0.408 / 0.536 |
| Unchanged viewer context | 0.411 / 2.745 | 0.352 / 0.433 |
| Skill check | 2.336 / 3.657 | 2.289 / 3.985 |
| Stale refusal | 0.461 / 0.774 | 0.472 / 0.687 |
| Unarmed hit | 8.863 / 12.519 | 8.095 / 12.599 |
| Force Dart | 8.185 / 12.518 | 9.884 / 16.889 |
| Trade | 9.815 / 12.928 | 8.613 / 22.428 |
| Wait interrupted at 60 seconds | 6.338 / 9.463 | 10.385 / 17.548 |
| Quiet month | 3.650 / 7.245 | 2.437 / 4.142 |
| Month with 30 wage occurrences | 3.405 / 6.381 | 3.030 / 4.120 |
| Same wages over 30 separate turns | 84.463 / 134.545 | 80.055 / 89.000 |

These local samples fall within the relevant XVIII.6 budgets. A single wage contract is a small accounting workload. Segmentation comparisons check actor rows, accounts, obligations, outstanding events, time and postings grouped by parties, accounts, category and source including amount and periods. IDs, revisions, receipts, resolved timers and posting boundaries can differ with segmentation. No assertion of equivalence across genuine decision barriers. R1 single versus segmented busy month used 89 versus 2,699 SQL statements and 1,866 versus 57,228 response bytes. The unchanged context returned 436 versus 1,706 bytes while both paths used 46 statements and 605 VM steps. Smaller output alone does not establish less reconstruction.

[Baseline index stress](index-m72.json) and [A1](index-a1.json) used 150 repetitions per read. Sparse and previously traveled exits both required 98 VM steps, while 25 visible dense exits cost 1,140. At 100,000 unrelated records the agenda still used 251 steps. These upstream scalability fixtures deliberately bulk-load synthetic history, separate from gameplay simulation.

[Cold baseline](cold-m72.json) and [A1](cold-a1.json) compare command patterns on each pin. Resume plus three turns on M7.2 took 1,093.7 versus 682.4 ms median, eight versus five processes, 11,681 versus 8,168 response bytes. On A1 medians were 1,357.8 versus 893.0 ms. Three repetitions only. Disregard the upstream p95 field at this size. Ordinary checks returned more bytes under the compact pattern even as call count fell. The upstream cold state digest excludes session metadata, dice and transaction log. Separate matched-draw controls compare receipts and 69 tables for check and social cases. This evidence cannot establish a ChatGPT speedup or justify a delta adapter.

[Host record and upload instructions](../../qa/m9/HOST.md) · [blank JSONL](../../qa/m9/host-template.jsonl) · [three offline tests](tool-tests.log). No player trial data, tool latency, model reasoning time, narrative quality or remote transfer was measured. Keep those metrics missing until observed.

## QA6 · Continuity and outstanding work

[Transfer log](check-r1/transfer-0/events.jsonl) exercises a fresh bundled CLI, an unanswered barrier, stale guards, immutable retry, fork isolation and exactly two scheduled payments. Trusted restore compares every authoritative table including dice and transaction log, excluding only session_info because the restore epoch rotates. Corruption, truncation, member mismatch, wrong receipt/runtime, collision and simulated failure between archive and receipt publication all refused or rolled back. Altered archives are never executed. Twelve M7.2 stress snapshots had median size 414,834 bytes, median export 260.9 ms and median restore 84.9 ms. The host fallback requires a verified user-provided ZIP when binary retrieval fails. The existing feature-only migration blocker is unchanged.

**R-M8-06 remains a proposal.** Preserving original cast terms follows R-M8-05. A schema bump is one implementation choice. A versioned side table also deserves consideration if absence can be distinguished from a missing required row and older readers fail closed. Do not reconstruct missing terms from the caster's current stats. Test pre-change active effects, restore, caster advancement, expiry, counterspell cost on each result and one dispel attempt across retries and forks. Test whether changing the request ID alone grants another attempt. Neither the proposed tier cutoff nor the alternative penalty follows from the existing qualitative wording. Keep those as player choices. No policy was implemented.

**Hold open** suppression and finite harvesting, persistent object damage and destruction of restraints, full creature and spell opposition, recurring areas, unimplemented perk and creature combinations, real host play and fresh-chat continuity. R1 tests cover opposed escape only within the opposition family. No surrogate has been counted as the missing feature. Re-run the negative controls on the next pinned correction and extend membership and economic tests as mappings land. Formal M9 still requires player acceptance of M8 and reconciliation of M7 host observations.
