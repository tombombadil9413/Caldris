# M2 character gate

Build 6.0-master-M2.1 · database schema 2 · player review checkpoint

## What the player can review

In a disposable fixture, edit a character over multiple turns, review the equipment and spell budgets, go back to change selections, then explicitly confirm. Confirmation persists the character independently of chat history. A read-only sheet shows natural and effective attributes, available points, resources, defenses, carrying and arcane capacity, XP, skills, knowledge of spells and gear. An editable draft, confirmed actor, and their action histories survive a portable save. The supplied checkpoint is blank staging. No world, character or campaign was activated.

A level awards attribute and perk points. Only allocating them changes a character's capabilities. Relevant study and practice advance a specific skill or current independently of character XP. Skill checks use the sheet and the task's chosen attribute. A unique bonus perk award can continue beyond level 30. The four respec prices use the exact approved copper formulas.

## Interface contract

The caller uses the versioned M1 transaction envelope with an ID, an expected revision and an actions list. Every character action names its actor. Player UI submits draft edits and confirmation as distinct transactions. Mutations return compact changes. Reads do not advance time. Use read-only sheet, draft-view, creator-choices and respec-quote on demand. Global --text renders the sheet/draft in plain text. The example in README works without installing dependencies.

| Operation | Additional fields | Result or guarantee |
|---|---|---|
| edit_draft | changes | Replace supplied top-level fields, retain all others, return draft revision. |
| suggest_start | field | Audited optional suggestion of level, ancestry or place. Only the player's edit applies it. |
| confirm_draft | draft_revision, confirm=true | Check the saved draft, budgets and pinned authored selections, create the synthetic character and remove the draft atomically. |
| award_xp | source, reason, amount | Meaningful event awards lifetime XP once; all crossed level thresholds and points become available. |
| award_skill | source, reason, skill, difficulty | routine/challenging/difficult/exceptional credit of 1/3/5/10 SXP. DM establishes meaningful use. |
| train | source, reason, skill, method, seconds | practice/study/instruction at 2/3/4 SXP per hour. Credits actual elapsed seconds and stops at a scheduled player choice. Continue with a new segment and source. |
| character_check | skill, attribute, modifier, dc, stakes, public; optional advantage/disadvantage | Reads effective attribute and proficiency from state; records pre-roll terms and actual dice. |
| raise_attribute | attribute, points | Spend available points on a natural attribute, capped at +7. |
| bonus_perk | category, points, source | Unique award, with published ranges and exact tome amounts. |
| buy_perk | entry | Pin authored perk revision and validate natural minima, aptitude, points and prerequisite graph. |
| respec | plan, accept_price_c | Reprice at commit, require sufficient funds, no unresolved encounter and valid retained perks. Deduct/recalculate in one transaction. |
| rest | seconds, safe=true | Ordinary uninterrupted safe rest. Track 10 minutes, full hours and 8 hours across calls. Stop at decisions and credit only elapsed time. |
| spend_resource | pool, amount, reason | Synthetic resource-cost primitive. No overdraft. A transition to zero HP requires M3 injury handling. |
| fixture_modifier | source, adjustment | Synthetic effective-attribute input for equipment/narrative integration tests. An empty adjustment removes this source. |
| encounter | active | Synthetic encounter-state input for the respec/rest guard. The M3 combat handler will supply actual encounter events. |

For respec-quote read with {"actor":"fixture.actor","plan":{"mode":"perks"}}. Individual accepts a list of owned pinned entries under remove. Attributes and complete accept six final natural stats under stats. Full perk reset uses perks mode. A reset returns the ordinary and previously awarded points for reallocation. The transaction can include subsequent valid purchases in one commit. The engine records professional, historical, spell and skill state independently from perk purchases.

Core skill names include the 30 initial skills, Armor Handling, four named example trades and eight currents. An imported trade entry may be addressed by stable ID. Starting origin records whitelist pinned ancestry, place, spells, innate minor techniques and gear. Starting gear uses actual authored prices and weights. Focus records can specify price_c. Perks accept optional aptitude and bonuses, where structured passive bonus keys are hp, mp, sp, capacity, carry_kg, defense and magic_resistance. Runtime effects outside these M2 fields belong to the relevant later handlers. Production authors must supply approved ancestry traits, offers and final entries. Development examples are synthetic.

## Mechanical rulings still open

- **D14, allocated skill/current SXP.** A granted rank is certain. Its exact initial progress within that rank is open. Store that rank and exact subsequent earned units (3,600 units per SXP). Calculate the lowest and highest possible ranks. Use a definitive rank when both agree. If they differ, show the range and pause that skill's roll before drawing dice. Recommendation: start each allocated rank exactly at its cumulative threshold. Existing records retain the inputs for applying the eventual ruling.
- **D03, resource accounting.** Synthetic characters start at their ordinary full pools. Unkindled has no spendable MP; the unavailable value carries no ruling about latent mana. Resource maxima are calculated from effective attributes. The fixture retains current amounts when valid and refuses a change that would require deciding what to do with an excess. No HP-for-MP casting, injury recovery, or vitality-ceiling reset is attempted here. Safe rest assumes an uninjured character free of concentration. M3 must connect those states and their approved interactions.
- **D13, respecialization.** Individual reassignment stays 5,000c per selected perk, full perk reset 25c × level², attributes 50c × level², complete respec 75c × level². If a retained perk would lose a prerequisite, the operation stops before charging. No automatic cascading removal, involuntary refund or added fee. Pending player decision covers how to price and confirm dependent changes. The spellbook retains spells when INT falls; it shows INT eligibility separately. Active effects and gear-use restrictions are later integrations.
- **D14/D17, starting content.** Only explicitly authored offers grant access. Entries with unimplemented extra requirements cannot be selected automatically. Final ancestry abilities and background-specific assets, liabilities and exceptions remain authoring and review work. The supplied origin exists solely to exercise the contract.

## Traceability and acceptance

| Master systems | Executed cases in tests/test_characters.py |
|---|---|
| I, V | Natural/effective separation, capacity uses natural SPI, resources through safe rest thresholds, no free refill, decline excess resource changes, Unkindled cannot spend MP. |
| II, III | Sheet-backed checks, uncertain initial rank handling, exact fractional study time, all eight currents, SXP thresholds, independent tracks and duplicate-source rejection. |
| IV, XIV.19 | Multi-level gain, level 30, bonus after cap, exact tome award, rejection of repeated source even across actors. |
| XIV, XIV.18 | Natural minima, prerequisites and order independence, all four approved prices and respec paths, unaffordable/locked/dependent changes, preserved knowledge. |
| XV | All starting levels and aptitude budgets, editable drafts, distinct review/confirm revisions, eligibility failures, innate minor points, optional single-field suggestion, read-only sheet and text fallback. |
| XVIII | Fixture-only dispatch, duplicate retry, indexed lookup, local migration to a fresh copy, export integrity, fresh restore, character-sheet equality and invalid character snapshot rejection. M1 regression tests run alongside M2. |

Current raw results are evidence/m2-tests.txt, evidence/m2-benchmark.json, and evidence/m2-foundation-benchmark.json. Run python3 -m unittest discover -s tests -v, python3 benchmark_characters.py and python3 benchmark.py. For prior M1 measurements and decisions use AUDIT.md and DECISIONS.md. Local measurements include database access and commit where labeled. Cold CLI includes process startup. Remote chat response time is unmeasured.

The next scheduled milestone is M3 combat and magic. Acceptance of unresolved player rules is separate from technical verification of M2.

## Measured on this build

Python 3.12.14, SQLite 3.53.1, Linux-6.18.64-x86_64-with-glibc2.41. The large fixture consisted of one active sheet and 10,000 unrelated synthetic sheets. The latter all remained identical after the run.

| Operation | Samples | Median, ms | 95th percentile, ms |
|---|---:|---:|---:|
| sheet | 120 | 0.059 | 0.210 |
| check_including_commit | 120 | 2.737 | 4.870 |
| award_including_commit | 120 | 2.476 | 4.235 |
| quote | 120 | 0.051 | 0.095 |
| cold_cli_sheet | 24 | 63.905 | 102.555 |

30 tests passed in the development checkout. Both the small and large fixtures used the actor primary-key index. The raw reports include both distributions and maximum response sizes.
