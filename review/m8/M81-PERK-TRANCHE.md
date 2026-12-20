# M8.1 perk tranche: candidate report

Status: an **unapproved developer candidate** on `m81-perk-tranche`, waiting for ChatGPT review. It is not merged into production.

## 1. Two separate things

| | Commit | Runtime fingerprint | State |
|---|---|---|---|
| Accepted production (phase 1) | `84e72b772404122631372dcfb3d3f810c52578e8` on `m8-catalogues` | `5088dbd786187b552df8bb74a119b018038a7c1d72faac46306f97288a1a9cc6` (43 members) | Player-approved item-consumer consolidation ([M81-ITEM-CONSOLIDATION.md](M81-ITEM-CONSOLIDATION.md)) |
| This candidate (phase 2) | runtime pin `994719b83b742da7a1abe5115149764068b21990`, child of 84e72b7 | `8c492e2c574e6f36ff8291fde8d8f5d37a0e3799adbbb0eb93ad8b9034c47b62` (43 members) | Unapproved |

The candidate keeps build `6.0-master-M8.1` and schema 8. It adds no table, column or archive member. The later evidence commit changes only `review/`; the runtime is unchanged ([runtime-identity.json](perk-tranche/evidence/runtime-identity.json)).

## 2. Delta

All 150 rows, IDs, pins, tiers, natural minima, aptitude, one-point costs and the prerequisite graph are unchanged. No balance number moved.

| Perk status | Before (84e72b7) | Candidate | Change |
|---|---|---|---|
| Complete | 43 | **66** | +23 |
| of which purchasable | 41 | **60** | +19 |
| of which locked (prerequisite not executable) | 2 | **6** | +4 |
| Partial | 12 | **13** | +1 (+2 new, −1 promoted) |
| Pending | 74 | **50** | −24 |
| Blocked | 21 | 21 | 0 |

The ledger shows perk rows as 60 tested, 6 locked, 13 partial, 50 pending and 21 blocked ([summary.json](summary.json)). Every new purchasable row is named literally in a test function, as "tested" requires.

Pending facets by family, before → after:

| Family | Before | After |
|---|---|---|
| P-COMBAT | 43 | 28 |
| P-MAGIC | 9 | 7 |
| P-MEDICINE | 4 | 2 |
| P-CRAFT | 6 | 4 |
| P-TRAVEL | 3 | 1 |
| P-REST | 2 | 1 |
| P-ONCE | 10 | 11 |
| P-PROGRESS | 3 | 3 |

P-ONCE grew by one because Acrobatic Recovery's remaining once-per-turn facet is now labelled P-ONCE.

### Newly purchasable (19)

| Perk | Native effect and consumer |
|---|---|
| `perk.str.heavy_hitter` | +2 flat damage, once per attack, for a melee weapon with the `heavy` property (`physical`). Heavy bows are excluded because they are ranged. |
| `perk.str.armor_breaker` | Heavy melee weapon: worn primary armor DR −2, minimum 0. Natural DR, wards and barriers are untouched. |
| `perk.str.brutal_critical` | One extra base die after natural-20 doubling, only for a STR-based melee weapon attack. |
| `perk.str.sweeping_strike` | Cleave costs 2 SP instead of 4; both attacks still resolve separately (`maneuver`). |
| `perk.str.iron_grip` | +2 to resist a disarm; +2 to the grappler's roll when maintaining a grapple against escape (`adjudication.release`). |
| `perk.str.wrestling_expert` | +2 to initiate a grapple; the grapple costs 1 SP instead of 2. |
| `perk.str.forceful_blow` | +2 on the attacker's shove roll. A successful displacing shove reports `extra_displacement_m: 1`, because there is no grid. |
| `perk.agi.marksmans_eye` | +1 on a ranged weapon attack beyond engaged range (>2 m) when the shooter's battle row has `moved == 0`. |
| `perk.agi.deadeye` | Ranged weapon attack: the partial (+2) or substantial (+5) cover bonus is reduced by 2, minimum 0. |
| `perk.agi.longshot` | Bows and crossbows (catalogue `BOWS`; the sling is excluded): effective range ×1.5, rounded down. Maximum stays 2× the revised range. |
| `perk.agi.escape_artist` | +3 when escaping a grapple yourself (not as an assistant), and against a creature hold with no current. A current-bearing hold gets nothing. |
| `perk.vit.efficient_exertion` | Sprint costs 1 SP instead of 2; full SP after 300 s of safe rest instead of 600 s. |
| `perk.vit.long_haul` | Walking speed ×1.2 before terrain and weather. Applies only to solo `walk`: no forced march, mount or vessel, and a declared party keeps group pace. |
| `perk.spi.blood_channel` | Vitality casting costs 1 HP for the first missing MP and 2 HP for each further one (`pay`). All of it still counts as vitality. |
| `perk.spi.blood_mastery` | Replaces the Blood Channel rule with 1 HP per missing MP. |
| `perk.int.steady_hands` | Its pending facet, "half time", is satisfied natively: `stabilize` already takes one combat action, which is the authored minimum. Its +2 Medicine check facet was already live. |
| `perk.int.clinical_authority` | On native nonmagical `stabilize`, a near success counts as success. |
| `perk.int.methodical_craftsman` | +2 on the completion check of a mundane non-consumable craft: craft type, no MP, every output not a consumable. The known recipe and validated station stand for "known design with proper tools". |
| `perk.str_vit.juggernaut` | Wearing heavy armor (DR ≥ 5) whose `min_str` is met by effective STR: the strenuous surcharge drops by 1, minimum 0. It does not stack with Armor Handling rank 4, which already removes the surcharge. |

### Newly locked (4)

These rows are complete, but each waits on a pending prerequisite. The save validator refuses to hold them, and their consumers are tested by injecting the effect.

| Perk | Effect | Waits on |
|---|---|---|
| `perk.agi.precision_strike` | Called Strike +3 instead of +5 with a finesse melee or ranged weapon | `perk.agi.quick_draw` |
| `perk.agi.dual_weapon_expert` | Off-hand light weapon attack costs 1 SP instead of 2 | `perk.agi.quick_draw` |
| `perk.agi_vit.trailblazer` | On foot (`walk` or `forced`) in forest, hills or swamp: terrain multiplier +0.10, capped at 1.0, before weather | `perk.agi_vit.survivalist` |
| `perk.int.master_artisan` | Superior and masterwork quality DC modifiers −2 for mundane non-consumable crafts | `perk.int.efficient_craftsman` |

### Newly partial (2)

| Perk | Live now | Still pending |
|---|---|---|
| `perk.agi.acrobatic_recovery` | +2 to resist a shove whose declared outcome is `prone` | Stand from prone once per turn: P-ONCE |
| `perk.vit.immovable` | +2 to resist a grapple or shove | Hold the Line costs 0 SP: P-COMBAT. Its prerequisite, Hold the Line, is itself pending. |

## 3. Shared consumers

- **Effect resolver.** `characters.perk_effects` and `perk_effect` read the effect facets of the actor's pinned catalogue perks through `perk_program`. A changed row fails closed. Fixture perks carry no effects.
- **Effect registry.** `catalogue_map.PERK_EFFECTS` lists every allowed effect key, and `_p(effects=...)` refuses any other.
- **Single-point consumers.** Each effect is read once, at the native point where it applies:
  - `encounter.physical`: attacks;
  - `encounter.maneuver`: costs and opposition;
  - `encounter.pay`: vitality payment;
  - `encounter.work`: stabilization;
  - `adjudication.release` and `creatures.escape`: escapes;
  - `equipment.strenuous_cost`: armor surcharge;
  - the `rest` op;
  - `atlas.plan`, `duration` and `audit`: travel;
  - `professions.project_action`: crafting.
- **Ordering.** Stamina discounts apply before the armor surcharge. Opposition bonuses apply only to the side that holds the perk, and the attacker never reads a defender key.
- **Order of checks.** Every refusal happens before RNG. The tests cover unchanged state on refusal and exact receipt replay.

## 4. Persistence

- **The one new persisted value.** A solo traveller whose perks change pace gets `perk_pace` pinned in that journey's `terms` JSON. A later respec therefore cannot change the duration that `atlas.audit` recomputes.
  - `atlas.pinned_pace` validates the pin against the reviewed perk values. The tests cover tampering: an unknown key, an unreviewed value, and a non-list value.
  - The key is absent on every older journey, which reads as no perk pace. No migration is needed for M8.0 or M8.1 archives.
- **Old-reader compatibility.** Verified restore, validate, then one legal turn ([runtime-identity.json](perk-tranche/evidence/runtime-identity.json); scripts [old_reader_make.py](perk-tranche/old_reader_make.py) and [old_reader_read.py](perk-tranche/old_reader_read.py)):

  | Save | Reader | Result |
  |---|---|---|
  | Production save `958c73ed…` | Candidate | OK |
  | Candidate save without tranche perks `35ac35b6…` | Production 84e72b7 | OK |
  | Candidate save holding Long Haul, mid-journey with `perk_pace` `17353ec0…` | Production | Refused closed: `perk not yet executable` |
  | Same save | Candidate | OK |

  Any candidate save holding a newly executable perk fails closed on the production reader, at the perk check, before any travel audit.
- **Build label.** The candidate keeps the label `6.0-master-M8.1`. **I recommend no M8.2 bump for this tranche.** No archive member, schema or layout changed. The one new key is optional, and the old reader refuses closed rather than misreading. A bump would only become necessary with the P-ONCE use record (§6).

## 5. Interpretation calls for review

- **Marksman's Eye outside battle.** No turn exists outside battle, so the bonus is withheld (fails closed).
- **Clinical Authority's "qualified ... feasible and not experimental".** I read native `stabilize` as the qualified routine treatment. The perk does not turn a failure into success, and does not apply to magical treatment.
- **Juggernaut's Strength requirement.** "Meeting its Strength requirement" uses effective STR, matching the existing armor penalties in `equipment.py`.
- **Armor Breaker's "+2 penetration against worn armor".** It is implemented as a 2-point reduction of the worn armor's DR alone. Penetration against natural DR, wards or barriers is unchanged.
- **Forceful Blow's extra metre.** Reported as an output (`extra_displacement_m`); the DM places it "if space permits".
- **Travel perks and parties.** Long Haul and Trailblazer apply to solo travel only. A declared party keeps group pace until a group-pace rule exists.

## 6. Not done, and why

**P-ONCE** (11 facets; e.g. `vit.second_wind`, `str.relentless_assault`, `agi.opportunist`, `vit.refuse_death`, `cha.rally`):
- These need a durable per-actor use record keyed by native encounter, turn, rest or day identity.
- That is a new persisted shape, so it needs a versioned reader. I propose an M8.2 layout: one `perk_use(actor, perk, scope, scope_id)` table, a version gate in `portable.restore`, and tamper tests. It is not implemented.

**P-COMBAT prerequisites** (`agi.quick_draw`, `vit.hold_the_line`, `vit.unflagging`, …):
- These need reaction or turn-economy changes, such as a free draw, a reaction with 0 SP, or SP refunds on a turn.
- `vit.living_fortress` and `str.shield_fortress` have an unresolved reading of "capable of bracing".

**P-MAGIC:**
- The Overcast perks are already gated per spell by the native overcast hook, but no catalogue spell has overcast scaling and D04 ordering is unresolved. They stay pending.
- The other P-MAGIC rows (spell design and research) have no native consumer.

**P-CRAFT:**
- `int.efficient_craftsman` (×1.25 progress) touches three work paths (`work_project`, `queue_project`, settlement) and the interval validator. It is deferred; Master Artisan stays locked behind it.

**P-PROGRESS:**
- `spi.reservoir_keeper` is reservoir work, which the directive puts out of scope. It is unchanged.
- `int.well_read` and `int.polymath` need a ruling on what counts as "theoretical skill study" (the `study` training method?) and on how the two stack.

**A-OPPOSITION (ancestry):** this could reuse the new maneuver opposition hook, but it was not touched in this tranche.

**Out of scope:** enchantment, facility and reservoir work; M8/M9/M10 acceptance; M11; campaign activation.

## 7. Tests

- **New suite.** `tests/test_m81_perk_tranche.py` has 24 tests with many parameterized subtests. Each subtest runs on a fresh disposable save.
- **What the new suite covers:**
  - exact row-to-effect mapping and status counts;
  - purchase refusals: minimum, prerequisite or locked, and aptitude;
  - respec refund and effect removal;
  - every consumer, with a negative control (non-heavy weapon, sling, no cover, engaged range, moved shooter, AGI critical, current-bearing hold, unmet STR, Armor Handling non-stacking, consumable output);
  - locked-perk consumers, by injection;
  - travel pin and tamper refusal;
  - export, restore and exact retry.
- **Existing suite.** `tests/test_m8_perks.py` now buys all 60 purchasable rows end to end through the native path and asserts each effect facet. It also checks all 6 locked rows.
- **Full regression** at the candidate runtime:
  - Python 3.12.3: 455 tests OK, 0 warnings.
  - Python 3.13.18: 455 tests OK, 44 `ResourceWarning: unclosed database` lines. Production 84e72b7 gives 48 under the same command, so the tranche adds none.
  - Command: `python -B -W default -m unittest discover -s tests`. Logs: [full-py312.txt](perk-tranche/evidence/full-py312.txt), [full-py313.txt](perk-tranche/evidence/full-py313.txt).
- **Production check.** `review/m8/gen_production.py --check` exits 0.
- **Ledger.** `python3 -B review/m8/ledger.py <fresh dir>` at 994719b regenerates [ledger.json](ledger.json) byte for byte. [summary.json](summary.json) differs only in `parent_commit`, which records the HEAD it was generated from (84e72b7, before the runtime commit).

## 8. Verification kit

- **Archive.** [Caldris-M81-Perk-Tranche.zip](perk-tranche/evidence/Caldris-M81-Perk-Tranche.zip), SHA-256 `28d1ae7a5ede69326b7244f858b1d5236457f3b72471c037ca53addf0457e9db`.
- **Seed.** The seed is a native derivative of the committed M8.1 item-consumer kit seed (`2ef69437…2c35`); no new world or alpha. Seed digest `600d8e30…` and runtime fingerprint `8c492e2c…` are in [receipt.json](perk-tranche/evidence/receipt.json).
- **Builder.** [build_kit.py](perk-tranche/build_kit.py) builds and verifies it, and requires a clean checkout at the pin.
- **Results.** Verified on 3.12.3 and 3.13.18 ([kit-py312.json](perk-tranche/evidence/kit-py312.json), [kit-py313.json](perk-tranche/evidence/kit-py313.json)):
  - the minimum and locked refusals;
  - the four purchases;
  - Deadeye's cover DC drops from 12 to 10;
  - SP is back to 25/25 after 300 s of safe rest;
  - export, verified restore and exact retry.
- **CLI form.** [KIT-START-HERE.md](perk-tranche/KIT-START-HERE.md) uses `reader/caldris.py --db <slot>/state.sqlite ...` for every command after `verify-restore`. Future kits should copy this form.
- **ZIP delivery.** There is no GitHub Actions workflow on any branch (no `.github/`), so no existing artifact workflow can provide the bytes. The ZIP is committed in-repo, pinned by its digest. No previously published ZIP was changed.

Stop for ChatGPT review.
