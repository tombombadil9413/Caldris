# Caldris 6.0 · M3 engineering review

Build 6.0-master-M3.1 · SQLite schema 3

The review checkpoint contains the 320-entry DM spell catalogue and the 150-entry perk review catalogue, with zero actors and no active campaign. Both original archives, integration tools, private synthetic examples and reproducible evidence are in the development kit. No Sophia state is involved.

## Binding M2 corrections

| Ruling | Implemented behavior | Executed evidence |
|---|---|---|
| D14 | Exact cumulative threshold plus subsequent SXP. Starting allocation capped at rank 3. Old earned fractions retain their original value. | Every rank boundary, Journeyman creation/overflow and advancement of a previously granted rank. |
| D03 | Clamp HP/MP/SP to falling maxima, preserve actual pools when maxima rise, Unkindled MP unavailable. No damage or expenditure callback. Vitality payment reduces the recoverable ceiling; eight hours of safe rest releases it before ordinary healing. | Multiple pools on one change, no injury or dice, repeated self-healing, selected reservoirs, partial and full rest. |
| D13 | Compute transitive removals, quote the full removed set and refund, charge selected individual removals only, show cheaper whole-tree price, require a matching confirmation for cascading changes. | Three-deep prerequisite chain; absent and changed confirmation rejected; one charge, all points refunded. |

The four independently reported defects are reproduced in tests/test_m3.py. Each is rejected on export, restore of an internally hash-consistent bad snapshot, and copy migration: unknown affinity, duplicate known spell, negative rest duration and out-of-range attribute adjustment. Checkpoint checks also validate imported record identity and revision chains, prerequisites, life/deadline consistency, equipment ownership, mastery, ranks, resources, encounter order and effect expiration relationships. Imports and ordinary mutations validate their affected records inside the transaction. Query-plan evidence and a SQL trace regression cover scoped gameplay access.

## Rules exercised in M3

| Area | Verified cases |
|---|---|
| Combat | Initiative, turn and reaction budgets, movement, sprint and opposed maneuvers, normal binary attacks, critical base dice, separate damage, one damage type's DR/penetration and susceptibility, and six-second rounds interrupted by a decision. Uses the same state and resolution functions for player and NPC. |
| Exceptional harm | Traumatic harm records an injury and its justification. Decisive outcomes require all factual preconditions and resolve declared uncertainty. A survival deadline can interrupt a long time advance. Irreversible true death rejects subsequent healing. |
| Healing | Learned Mend on a living target has one magnitude roll, inherently stabilizes, addresses acute wounds and hemorrhage, retains structural injury, and respects the sacrificed-vitality ceiling. |
| Casting | A known spell with eligibility, components and payment proceeds directly. Spell attacks roll only for the attack and any consequent magnitude/injury tests. A miss spends mana. SPI scales once per effect/target. Qualifying affinity grants +2 on applicable checks and saves 1 paid MP, minimum 1. Hybrid precision uses the weakest current and requires all affinities for the bonus. |
| Persistence | One concentration effect normally. Choices for replacement, disruption checks, indexed expiry, strongest identical effect, compatible sources and eligible mana regeneration. Save/restore includes character and catalogue state. |
| Advancement | Individual spell mastery at 0/20/60, per-entry changes, meaningful-use awards, fractional practice, study time and checks, research stages, temporary functional modifications and a perk-gated Overcast profile. Original research and modification have separate persistence paths. |
| Secrecy and latency | DM catalogue source, audit, pending discoveries and unmapped operations remain outside the scene projection. Concealed actions return a marker. Price preview exposes the caster's foreseeable costs. |

## Authored catalogue status

All 240 core, 40 hybrid and 40 minor spells imported losslessly and idempotently with stable identities. Eight reviewed programs support a single living target. Each was exercised at Learned, Refined and Mastered. The remaining 312 records are staged. They cannot run as if their prose were an executable effect. Synthetic programs exercise hybrids, Overcast, modification, persistence and concentration independently of the live catalogue. The private integration ledger lists the exact status of every entry. No catalogue-wide balance or release certification is implied.

All 150 proposed perks passed the review importer. Six simple passives have reviewed numeric candidate mappings with synthetic probes. A purchase attempt against a review-only record fails even when its natural-stat gate is met. See review/PERK-REVIEW.md for discussion of concentration, vitality efficiency, Overcast price ordering and persistent encounter rewards.

## Decisions and implementation limits

- D01 still needs one binding interpretation of degree shifts on binary non-attack checks. Synthetic cases may explicitly declare a per-case interpretation before rolling. A standard attack remains a binary comparison regardless of a natural 1 or 20.
- D02 still needs a general rule for simultaneous catastrophic injuries, repeated damage while dying and last-HP sacrificial casts. The engine supports explicit case adjudications and records them. It represents wound classes. It does not yet model multiple distinct anatomical injuries within each class.
- D04 still needs cost order for affinity, mastery, focus, modification and Overcast. Where two orders give different results, a combined Overcast quote fails before RNG or payment. Per-entry effect scaling and a genuine noncosmetic modification require declared executable effects.
- D05 still needs global multi-effect disruption and anti-magic rules. The proposed perk catalogue specifies independent checks for two specific proposed perks. Those entries remain review-only. Counterspell, dispel, suppression and collaborative ritual execution still need approved contest/entry definitions and handlers. M3 currently implements direct casting, sustained effects and chosen dismissal.
- D06 still needs exceptional learning bonuses and hybrid award allocation. The engine records exceptional learning awards pending settlement. It supports baseline research with declared stage tests; it does not invent amounts or loss penalties for other research circumstances.
- D07/D08 still need multi-die Heavy, exact shield-technique timing and simultaneous typed mitigation. Some positioning and item facts remain DM inputs until authoritative equipment/travel handlers exist. Broader area geometry, triggers, recurring exposure, nonliving targets and item-use integration are outstanding. The benchmark covers the implemented single-target and ordinary combat paths.
- The gate is ready for engineering and player review. The synthetic corpus demonstrates mechanical behavior for the named cases. Full catalogue integration, catalogue balance, later milestones and player release approval remain outstanding.

## Reproduction

Run the unittest and benchmark commands in README.md. evidence/m3-tests.txt contains executed test names. evidence/m3-benchmark.json reports small/large fixtures, sample counts, response sizes, latency distributions and SQLite query plans. evidence/m3-foundation-benchmark.json reruns scene, scheduler and save performance. evidence/m3-transfer.json records migration and clean restore of the actual M2 checkpoint and SXP continuity on a populated M2 fixture. Local engine timings exclude ChatGPT reasoning, network and narration.

## Measured engineering performance

Python 3.12.14, SQLite 3.53.1, Linux-6.18.64-x86_64-with-glibc2.41. Both databases contained the complete DM catalogue and the review-only perks. The small fixture used 20 unrelated character sheets and 20 future scheduled events. The large fixture used 10,000 of each. All unrelated rows remained unchanged. Every measured action included its database commit. Cold CLI also included process startup and JSON transport on this host.

| Operation | Samples per fixture | Small median / p95 (ms) | Large median / p95 (ms) |
|---|---:|---:|---:|
| standard_attack | 150 | 3.420 / 6.550 | 2.186 / 4.315 |
| learned_mend | 150 | 3.968 / 8.192 | 2.320 / 3.859 |
| spell_attack | 150 | 4.521 / 8.834 | 2.319 / 4.290 |
| fresh_cli_mend | 24 | 69.935 / 87.155 | 67.805 / 81.158 |

## Development after the M3 review tag

Physical attacks and defensive reactions interrupt continuous safe rest even on a miss. A decisive attempt also interrupts the acting character’s rest. A dead character’s sheet remains readable and an attempted sheet-based skill check fails before dice or a state revision. The 58-test suite passes. See evidence/m3-followup-tests.txt and evidence/m3-followup-benchmark.json.

- standard_attack p95 was 4.149 ms over 150 commits with 10,000 unrelated actors.
- learned_mend p95 was 4.518 ms over 150 commits with 10,000 unrelated actors.
- spell_attack p95 was 4.387 ms over 150 commits with 10,000 unrelated actors.
