# Independent QA · M9 preparation

**M8 host fixture at 1d2f4ec.** The [verified synthetic QA kit](M8-HOST-FIXTURE.md) includes a matching reader, SHA-256 and native smoke evidence. Actual ChatGPT host testing is pending.

**Current at M8 16a48b7.** [Core QA readiness results](CORE-QA-RESULTS.md) verify both newly registered creature fixes, refresh the catalogue matrix and provide the M0–M10 evidence crosswalk. Five creature acceptance cases remain blocked. M11 is suspended.

**At M8 d75e644.** The [independent C1/C2 creature audit](M8-CREATURE-AUDIT.md) verified all 100 sheets and the seven earlier fixes. Two newly approved R-M8-08 behaviors still need implementation.

**At M8 6e4f172.** All seven independent reproductions passed, including both overlapping consumable pairs. The recipe oracle matched 150 manufacturing plans and 75 alchemical formulas. Claude’s 12 focused QA tests also passed on this checkout, including tests for half-paced travel and restoration of normal pace. Closure applies to the replayed cases. [Independent replay](retest-6e4f172/summary.json) · [Issue register](issues.json)

**At E1 disposition b6a6569.** Five original cases passed. QA-006 and both QA-007 dose pairs still reproduce. [Independent replay](retest-b6a6569/summary.json).

**At M8 P3 (78a2def).** The five original findings passed independent retests. Two new findings remain open. See the [implementation support report, dependency matrix and replays](M8-IMPLEMENTATION-SUPPORT.md). Earlier entries below preserve milestone history.

**[QA handoff and replay commands](QA-HANDOFF.md)** · The final [O1 retest](check-o1/summary.json) at 61af371 reproduced all five findings. [56 focused tests](o1-tests.log) and the independent [Blindfold expiry probe](sight-o1/summary.json) passed. 67 spell programs, 26 with explicit exclusions. R-M8-06 is pending.

[QA1 and baseline](BASELINE.md) verified. [Runner](../../qa/m9/README.md) available. QA1–QA6 preparation runs are published. [Prioritized register](issues.json) · [Offline host trial](../../qa/m9/HOST.md). Formal M9, engine modifications and campaign activation are outside scope.

## Priority 1 · QA-001 · Remote healing on c2a0e14

Claude and ChatGPT review requested. [Replay and proposed guard](issues.json) · [Full synthetic prefix and result](remote-c2a0e14/spatial-0/events.jsonl). M8 status §4f labels Dawn Chorus fully supported. The native guard checks a singular target but omits the named group. A recipient who walked to another place can be healed with a false local distance. Same-state Mend correctly refused. The issue affects ordinary named recipients independent of pending area geometry decisions. No production fix made.

## QA2 · Mixed actions and independent events

[M7.2 stress](stress72/campaign-0/timeline.json) committed 1,203 actions over 6,319,538 simulated seconds, eight intentional refusals and twelve exact retries. [M8 S5](mixed8/campaign-0/timeline.json) committed 375 over 3,801,470 seconds, eight refusals and five retries. Seed 907. Each starts with a structured 43-action sequence then explores legal state-dependent choices. Creation, stock, commerce, knowledge, deadlines, concentration expiry, interrupted movement, 30 wages, research, production, sparring, healing, equipment, progression and periodic verified restore passed. These workloads have different lengths and are not comparative speed measurements.

## Priority 1 · QA-003 · Travellers struck at their former location

Subsequent d5fab40 records all five player rulings in DECISIONS.md via a05c6b4. [46 upstream M8 tests passed](a1-tests.log). The new [independent controls](presence-a1/summary.json) still reproduce QA-001 and show a distinct R-M8-01 issue. At second 260 of a 288-second journey the engine rejects targeted Mend yet allows a 5 m Fireball at the departure point to damage the traveller. The same area call refuses after arrival. [Replay](presence-a1/area-0/events.jsonl) and [triage](issues.json). Test the complete group before any dice or cost. This is not a dispute over the area dice ruling.

## QA3 and QA6 · Invariants and transfer

[Baseline properties](props72/summary.json) and [A1 properties](props-a1/summary.json) each exercised 78 commits, 11 intentional refusals and 13 retries. The damage oracle, capacity projections, dependent removals, economy, death, reactions and event competition passed. Suppression and harvest remain blocked here. [Baseline transfer](transfer72/summary.json) and [A1 transfer](transfer-a1/summary.json) verified archive damage refusals, export interruption, fresh bundled CLI, lost-response and barrier replay, fork isolation and two scheduled payments. **QA-002** on both builds returns a database error outside the documented refusal envelope. State rolls back. See [register](issues.json). Raw index and cold workload controls are available for QA5.

## QA4 · Source and mapping crosswalk

[Baseline](catalogue-m72/catalogue-0/events.jsonl) → [S5](catalogue-m8/catalogue-0/events.jsonl) → [A1](catalogue-a1/catalogue-0/events.jsonl) yielded 8 → 45 → 58 program mappings. The M8 ledger hashes, references, statuses and cited method names checked out. Twenty of the 58 A1 programs have explicit facet exclusions. No inference of release readiness from handler presence. [Per-revision matrix](catalogue-a1/catalogue-0/crosswalk.csv) covers 1,240 authored IDs, 180 derived and six price revisions. Leather armor and material share a name, so use IDs. [230 production batches](catalogue-a1/catalogue-0/market.csv) all clear material costs at corrected reference retail. At a hypothetical 75% realization, 11 fail to cover materials or break even before labor. No price change proposed.

## Priority 1 · QA-004 · Ranged longsword

[Baseline](weapon-m72/weapon-0/events.jsonl) and [A1](weapon-a1/weapon-0/events.jsonl) both commit an Archery attack with a real catalogue longsword and self-declared 100 m range. A roll of 8 misses with Bladed Weapons but hits with the substituted +3. Derive legal attack modes from equipment before evaluating proficiency or reactions. This can distort combat simulations. No change made to production.

## QA4 · Balance

[Baseline](builds-m72/balance-0/matrix.csv) and [A1](builds-a1/balance-0/matrix.csv) matched byte for byte. Each has 26 native creation and progression histories at five levels, exact distributions, 10,000 seeded physical threshold trials per row and Wilson intervals. Native shortbow, leather, ammunition, Force Dart and Mend controls passed. The L1 extreme build averages 5.475 Dart damage against defense 13 versus 3.525 for the archmage but has only 16 HP versus 24. This is a sensitivity result. Real opponents, authored perk combinations and artifact programs remain outside the supported comparison.

## Priority 1 · QA-005 · R1 restraint bypass

On 105853c, [51 upstream tests passed](r1-tests.log). [Independent replay](check-r1/restraint-0/events.jsonl) restores an active Arcane Snare, preserves a tie on retry and releases on a one-point win. During a second hold the target can walk for 59 seconds while still restrained. Guard voluntary travel as well as combat movement. [All five open findings reproduced](check-r1/summary.json). R1 adds four restraint mappings and brings the [crosswalk](check-r1/catalogue-0/events.jsonl) to 62 programs with 23 partial. The current decision register supersedes stale pending-language in the roadmap.

## QA5 and current regression status

[Full R1 regression](full-r1.log) passed 280/280. [Three smoke seeds](smoke-r1/summary.json) and [375 mixed actions plus expanded properties and builds](invariants-r1/summary.json) passed the supported probes. D09 now includes a native 200% load warning, accepted entry, portable restore, 600-second failure, 7 HP damage, deactivation and retry. [M7.2](bench-m72/summary.json), [A1](bench-a1/summary.json) and [R1](bench-r1/summary.json) compare 25-sample local timings and traced SQL. [Action probes](actions-r1/actions-0/events.jsonl) include trade, combat, casting and a private event. The [analyzer tests](tool-tests.log) use generated inputs. No host timings were collected.

## Active M8 support · 95d5fdf

[59 focused tests](focused-95d5fdf.log) passed. [Five independent controls](retest-95d5fdf/summary.json) still reproduce QA-001 through QA-005 after cb2cf15. This snapshot changed supernatural absorption and displacement eligibility. It contains no five-defect corrective tranche. Do not close the issues based on the disposition alone.
