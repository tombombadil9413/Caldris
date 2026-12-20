# Core QA readiness results

The QA assignment at `c72b8db` was executed against clean detached M8 checkouts at `d75e644` and `16a48b7`. Seed 907 unless a probe declares fixed dice. No production changes, campaign activation, formal M9 start, M10 candidate or M11 changes. [Assignment](../../spec/NEXT_CODEX_M0_M10_QA.md)

## 1. Creature work

| Acceptance | Reproduced at d75e644 | Verified at 16a48b7 |
|---|---|---|
| QA-008 · rotated harvester | The second harvester obtained one unit from the same bear with no new work basis. | Refused before work, new dice or state change. A separately declared unworked portion completes after interruption and restore. |
| QA-009 · ordinary Mend | The iron golem gained 3 HP and the caster spent 2 MP. | Refused before payment or dice; ordinary Mend still restores the living control. |
| Related life-path controls | Mixed Dawn Chorus spent 10 MP and restored 6 HP to the golem. Safe rest restored construct HP. Traumatic damage added a hemorrhage to the golem. | Mixed group refused atomically; living-only group healed. Rest left nonliving HP unchanged. A hemorrhage declaration refused and ordinary structural damage still dealt 4 HP. |
| Harvest native lifecycle | Unfinished work, collaboration and spoilage had no native contract. | Away harvester and over-ceiling quantity refused. Failure consumed one declared unit of spoilage. The separate opportunity used 15 of 60 seconds before interruption, restored with no duplicate work, and completed exactly 45 seconds later. Wrong worker and repeated basis refused. |
| Reward identity | Shared ceilings, duplicate recipient refusal, noncombat reward and receipt replay passed. Separate challenge identity absent. | Same controls passed. Renaming the same challenge refused, and a second contributor could collect the remaining shared amount under the original identity. |
| Creature movement and mixed damage | Latest earlier code already preserved distinct damage component origins. | Guarded eagle flight/ground test enforces 18 m/4 m and permits only the 2 m remaining after switching from half a flight allowance. Wraith mixed slashing/fire remains 9 in the common resolver, with no guarded mixed-origin source in this fixture. |

QA-008 and QA-009 were registered open with their original evidence, then closed on the retest. The seven previously closed issue IDs remain closed. The 13 upstream creature tests also passed on `16a48b7`. Closures cover the reproduced cases. [Issue history](issues.json) · [Before](core-d75e644/creature_audit-0/events.jsonl) · [After](core-16a48b7/creature_audit-0/events.jsonl) · [Upstream results](upstream-16a48b7-creatures.log)

Five cases remain blocked in the creature oracle. They cover native harvest assistance, genuinely distinct authored repeat challenges, conditional Shade incorporeality, compatible iron-golem HP repair, and a native guarded mixed-source damage event. The confirmed mode-switch result describes Claude’s implementation, while the design review of proportional rounding remains open. Other published authoring gaps include C-LIFE at zero HP, missing ground speeds and passage conditions. Keep those separate from the closed defects. No assumption of new spoilage policy or automatic repair.

## 2. Incoming catalogue work

The current matrix contains **1,420 heads and 1,426 revisions**, including **1,240 authored heads, 180 derived heads and six price revisions**. The independent crosswalk checked archive hashes, source bodies, pinned revisions, referenced records, prices, and ledger test references. Handler names and cited tests are labelled as ledger declarations. Independently executed capability and clause evidence are linked separately. The creature oracle found 134 of 257 clauses classified as mapped, including 11 notes and 35 mode clauses. The other 123 remain blocked at clause level. Supplemental ledger facets such as C-LIFE are separate from that denominator. [Source crosswalk](core-16a48b7/catalogue-0/crosswalk.csv) · [Dependency matrix](core-16a48b7/families-0/dependencies.csv) · [Creature matrix](core-16a48b7/creature_audit-0/creatures.csv)

| Work family | Verified now | Next acceptance dependency |
|---|---|---|
| Fixed facilities and lots | 150 manufacturing and 75 alchemy plans match pinned material bills, DC, facility, skill and three batch durations. Ordinary inventory and exact settlement have existing portable-station and transaction controls. | Fixed-place station records and access remain AUTH-FACILITY. Start with one permitted shared or rented workshop and an ownership-without-presence negative. Preserve the approved grades; prices and concurrent sharing terms require explicit contract and authoring. |
| Scoped check/derived modifiers and senses | Eleven focused upstream check, sight and scoped-effect tests passed at this pin. Existing strongest spell/dose and independent inventory controls passed. | The model finds 29 perk candidates under scoped checks alone and 15 new spell candidates under bounded sensing. The authored Beastkin lineage, Duskweave and Quiet Sole cases await native mappings. Validate exact scopes, prerequisite closure, expiry, resources and secrecy before crediting a row. |
| Anti-magic, objects and rituals | Current registry/source parity and relevant existing defenses passed. | R-M8-03 and R-M8-06 cases are specified, with native execution pending where staged. Use declared timing and dual payment for Counterspell, capture original effect opposition for Dispel, and verify retry and object provenance through save restoration. Completion of a related effect does not unblock these features by itself. |

Coverage recommendations are conditional. The largest single entry in the authored set search is fixed workshop support at 150 plans. Adding ordinary-lot review raises the modeled total to 278; adding substitution reaches 358. The 75 derived alchemy plan dependencies are separate. [Leverage calculation](core-16a48b7/families-0/leverage.json) · [Acceptance cases](../../qa/m9/core-acceptance.feature) · [Existing catalogue family cases](../../qa/m9/catalogue-families.feature) · [Scoped regression log](upstream-16a48b7-shared.log)

## 3. Core release gate

[The M0–M10 gate](CORE-RELEASE-GATE.md) maps milestone requirements to historical pins, independent evidence and remaining real-host/player acceptance work. It includes exact candidate commands and the missing integrated test for interrupted work, timed effects, restore and view secrecy. Candidate verification and ChatGPT latency measurements are pending a candidate and actual host trial.

## Reproduce the current controls

From the QA branch, use new output directories and a clean detached tree. The historical before-fix run exits 1 with five documented failed observations. The corrected run exits 0 with five explicit blocked observations. Each count is an evidence event, rather than a unique automated test method.

```sh
git worktree add --detach ../m8-qa-review 16a48b7e6c3f4294b306e4d05068ac939e2bf942
pin=$(git -C ../m8-qa-review rev-parse HEAD)
python -B qa/m9/run.py --engine ../m8-qa-review --commit "$pin" --seed 907 \
  --scenarios creature_audit families catalogue acceptance --out ../core-evidence
python -B qa/m9/run.py --engine ../m8-qa-review --commit "$pin" --seed 907 \
  --scenarios spatial transfer area weapon restraint --out ../prior-issues
(cd ../m8-qa-review && python -B -m unittest discover -s tests -p 'test_m8_creatures.py' -v)
(cd ../m8-qa-review && PYTHONPATH=tests python -B -m unittest test_m8_spells.CheckModifiers test_m8_spells.SightHolds -v)
python -B qa/m9/verify.py
```

On `16a48b7`: 50 passing observations, 13 expected refusals, 3 exact retries, 5 blocked, and no failures in the primary QA run. The earlier-issue replay added 21 passing observations, 11 expected refusals and no failures. The upstream scoped and creature runs passed 24 test methods. [Primary metadata](core-16a48b7/summary.json) · [Earlier-issue replay](prior-16a48b7/summary.json)
