# Caldris 6.0 M4 engineering review

Build **6.0-master-M4.0**, SQLite schema **4**. This gate incorporates the approved M3 corrective directive into the existing milestone history. The checkpoint is paused in staging at revision zero, with no actors, active scene, narrative or running encounter. Test actors exist only in disposable synthetic databases.

## Independent review entry points

1. Compare `spec/M3-CORRECTIVE-DIRECTIVE.md` and Systems VIII, IX, XVIII and XX of `spec/CALDRIS_6_MASTER_SPEC.md` with `DECISIONS.md`.
2. Run `python -m unittest discover -s tests -v`. The original 58 local tests include the two follow-up regressions beyond the 56 in the independently reviewed ZIP. Two original assertions changed under binding rulings. The sacrificial cast test now requires stable zero HP and rejects choosing death. The grapple test now checks provenance through the condition projection. Both retain their original action/replay or maneuver assertions.
3. Run `python benchmark_combat.py`, `python benchmark_items.py` and `python benchmark.py`. Evidence files contain sample counts, median, p95, maximum, payload size, environment and index plans.
4. Restore `checkpoint/Caldris-6.0-master-M4-staging.zip` to a new directory with `python caldris.py restore checkpoint/Caldris-6.0-master-M4-staging.zip restored`. Inspect with `python restored/caldris.py --db restored/state.sqlite status`.

## M3 corrective sub-milestone

All five probes failed against the archived m3-review source before the corrections. The assertions and original failures are in `tests/test_directive.py` and `evidence/m31-reproductions.txt`. The full directive is preserved verbatim under spec/.

| Finding | Authoritative change | Executed regression examples |
|---|---|---|
| M3-01 Clock bypass | Ordinary advances consult the encounter lock. Only the round controller can advance a live battle. At each due timestamp automatic events run before decisions. A suspended round retains remaining seconds and requires its end-turn transition before budgets refresh. Ending battle records an adjudicated resolution and reason. | test_01_clock, test_death_within_round_and_deadline_priority, test_interrupted_six_second_round_preserves_remaining_time |
| M3-02 Downtime during combat | A shared dispatcher guard runs before downtime handlers, RNG and expenditure. Instant awards remain available. Independently assigned production wakes only on its own event. | test_02_practice, test_all_downtime_guard_and_adjudicated_end, test_queue_interruption_restore_and_replay |
| M3-03 Invalid life states | Actual HP, vitality ceiling and survival linkage are checked on affected actors. Checkpoints audit both directions of the relationship. Survival resolution is automatic. The copy upgrader preserves a valid remaining deadline and rejects inconsistent sources. | test_03_zero_alive, test_malformed_survival_checkpoints, test_overkill_exact_and_last_hp_zero_ceiling, test_copy_from_archived_engine_preserves_events_awards_and_replay |
| M3-04 Free condition removal | Condition instances record source, target, cause and optional expiry. Termination routes depend on cause. Voluntary release, contested escape, adjacent assistance, source loss, expiry, an eligible mapped spell and private DM adjudication have distinct paths. | test_04_free_release, test_resisted_escape_cost_and_expiration, test_multisource_release_assistance_source_loss, test_copy_from_archived_engine_preserves_events_awards_and_replay |
| M3-05 Public dice | Committed actions project the original audit rolls. Callers can conceal entire rolls, thresholds or modifiers. A retry returns the original projection without RNG. | test_05_public_dice, test_visibility_replay_and_recorded_faces, test_failed_roll_hidden_fields_and_concealed_attack, test_intrinsic_weapon_exemption_critical_heavy_and_flat_damage |

D01–D08 details and open boundaries are recorded in DECISIONS.md. Additional tests exercise overkill, independently tracked injuries, a second hit while dying, concentration with mixed outcomes, failure payment, compound discounts, hybrid awards for every current count, Heavy criticals, signed offhand damage and cumulative Armor Handling. The mixed-damage transaction supports rolled components and a common HP-loss event. Equal DR remainders currently favor the first predeclared component. That tie convention is submitted for review.

## M4 implementation and catalogue ledger

| Source | Imported into staging | Executable or tested scope | Remaining work |
|---|---:|---|---|
| Spell v0.2 | 320 | Eight mappings tested at Learned, Refined and Mastered. The other 312 refuse casting. | Remaining mappings, combinations and catalogue balance at M8 |
| Perks v0.1 | 150 | Six candidate numeric mappings reviewed. Zero draft perks can be purchased. | Binding source exceptions, eligibility, balance and purchase authorization at M8 |
| Equipment/materials v0.1 | 330 | All records imported and semantically audited. All six source classes retain original metadata. Weight, quantity and priced sale units support inventory. Representative weapons, ammunition, armor, shields, focuses, mundane equipment and materials exercise normal engine paths. | Per-record behavior/balance, contextual facilities, composite substitutions and unique effects |
| Enchantments | 0 creative entries | Synthetic binding, intrinsic weapon and wearer alteration, mana payment, capacity, removal and finite reservoir paths | The separate 100-entry draft is needed for entry-level integration |
| Recipes and consumables | 0 creative recipes | Synthetic alchemy, mundane production, funded repair, enchanting and single-use restoration. Full inputs per unit, fixed workplace limits, pause/resume, retries, failure/rework and bounded quality. | Authored recipes, material caps, scalable effects, recharge sources and balance |

Inventory uses owned lots, carried mass, logical equipment locations and two hands. Containers can have independent finite weight and volume bounds. A spatial container exempts contents from encumbrance and cannot nest inside another spatial container. Repair preserves the maximum. Stored MP, personal MP, item capacity and wearer load have separate accounting. A transfer moves any existing reservoir charge with its specific item. Strained, unstable, overloaded and critical loads can be reached. Undefined backlash schedules are tracked as open decisions.

A worker can pause several projects and schedule one paid work interval at a time. Work advances by elapsed seconds, including partial intervals before a meaningful interruption. Each recipe pins its inputs, outputs, workshop, skill, quality cap and check. A completion action handles the consequential roll and choice. Transferring or consuming the same units twice rolls back the batch. Authoring and invocation details are in `authoring/M4-CONTRACT.md`.

## Migration, integrity and replay

The M3-to-M4 command writes a fresh database. It first audits the source and verifies the copied state. Existing injury categories migrate with unspecified anatomy. Existing grapple/disarm/shove records retain their recorded source. A valid outstanding deadline retains its absolute due time. A legacy pending death-choice prompt that has reached the deadline resolves under D02. Pending learning awards are consumed once in the copy, preserving exact hybrid credit in whole units plus sevenths when necessary. Snapshot restoration checks the inventory, build, schema, member checksums, database integrity, semantic relationships and resume state before publishing the destination.

A populated migration test constructs an M3 source with the archived engine, real transactions, mastery, XP, a pending hybrid award, a condition and a dying actor. Two independent upgrades reproduce the same gameplay state and replay the original request. Hash-consistent corrupt snapshots and malformed migration sources have explicit rejection tests. The staging receipt and separate transfer record document the actual handoff.

## Coverage carried forward

| Capability | Target | Dependency or outstanding work |
|---|---|---|
| Geometry, multiple targets, recurring exposure | M6 geography and M8 catalogue integration | Spatial facts, targeting programs and event-specific exposure |
| Reaction spellcasting, counterspell | M8 combat/spell integration | Eligible triggers, reaction timing, costs and contests |
| Dispel and temporary suppression | M8 | Entry-specific effects, contests, suppression clocks and permitted targets. Condition release and ordinary expiry are available now. |
| Collaborative rituals | M8 | Authorized participants, shared payment and interruption definitions |
| Nonliving targets, objects and magical detection | M4 item IDs established, M6 geography, M8 spell integration | Individual object programs, visibility and discovery rules |
| Mixed damage | M4 dispatcher and mitigation implemented, M8 source integration | Additional spell-specific distributions, wards and approval of the equal-remainder convention |
| Individual injuries and survival | M4 core implemented | Authored reassessment/bleed timing and complex simultaneous injuries |
| Equipment and professions | M4 foundation, M5 economy and M8 content | Permanent bodily bindings, specialty consumables and recharge methods, accessible world facilities, recipe-specific salvage and workshop economics. The worker queue schedules a bounded job segment; autonomous multi-job selection and facility ownership need world/economy support. |
| Full spell, perk and enchantment catalogues | M8 | Executable mappings, source exceptions and authored balance tests |
| Full ChatGPT transfer and release acceptance | M7 interface and M9 acceptance | Independent review, supported-session UI/timing measurements and explicit release approval |

The M4 gate is an engineering handoff. It does not authorize campaign activation.

## Executed evidence

All **97** tests passed. The earlier M3 negative-control run failed all five defect assertions as expected. Both small and large fixtures verified that unrelated actors and future events were untouched. Each ordinary attack or cast returns its committed result and public dice in one call. Cold CLI timings include a new Python process, SQLite access and response serialization. ChatGPT narration, network transport and end-user wall time were outside these measurements.

| Local operation | Samples per fixture | p95 with 20 unrelated actors/events (ms) | p95 with 10,000 each (ms) |
|---|---:|---:|---:|
| Committed standard attack | 150 | 3.953 | 3.876 |
| Committed learned Mend | 150 | 3.731 | 4.104 |
| Committed offensive spell | 150 | 4.800 | 3.595 |
| Fresh CLI process, Mend and JSON response | 24 | 95.104 | 85.800 |
| Move inventory | 100 | 8.076 | 3.919 |
| Pay for and start alchemy batch | 100 | 7.781 | 4.227 |
| Credit batch work | 100 | 5.743 | 3.430 |
| Advance one day with one due worker | 100 | 5.554 | 4.016 |

Raw evidence is in evidence/m4-tests.txt, evidence/m4-combat-benchmark.json, evidence/m4-items-benchmark.json and evidence/m4-foundation-benchmark.json. Indexed lookups cover the affected actor, source-owned conditions, active concentration, typed protection and due events. Foundation measurements distinguish compute, commit, JSON encoding, cold invocation, export and restore.
