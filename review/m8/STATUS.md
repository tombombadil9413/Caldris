# M8 status · inventory, baseline, spell batches S1–S5 and A1

This is an intermediate report, published so the work can be reviewed without waiting for the gate. It is not the M8 gate.

**Latest (2026-12-24): M8 is complete and waiting for review.** See [M8-REVIEW](../../M8-REVIEW.md) for the current state. Everything below is history.

**Earlier baseline (2026-12-21): M8.2 corrected limited-use lifecycle.** Production `m8-catalogues`, merge `35fa83c` of the reviewed delivery `b397887`. Runtime `e7ab3f8`, build `6.0-master-M8.2`, schema 9, fingerprint `304b1fb6…` with 45 members ([M82-CONSOLIDATION.md](M82-CONSOLIDATION.md)). Issue #18 is closed after production verification. Perks: 76 complete (72 purchasable, 4 prerequisite-locked), 11 partial, 38 pending, 25 blocked. Enchantments: 13 prebound executable, 87 staged; all 100 binding techniques staged.

**Unapproved candidate (2026-12-21): M8.3 shared primitives.** Branch `m82-shared-primitives`, runtime `0370e65`, build `6.0-master-M8.3`, schema 10, fingerprint `8511df49…` with 47 members ([M82-SHARED-PRIMITIVES.md](M82-SHARED-PRIMITIVES.md)). Bounded persistent features (R-M8-03): destructible restraints, DM objects, the container seal. Spells tested 59 → 64; perks complete 76 → 77 (Siegebreaker, prerequisite-locked). Not promoted; the baseline above is unchanged until review.

**Earlier baseline (2026-12-20): M8.1 with the original perk tranche.** Production runtime `994719b`, fingerprint `8c492e2c…` with 43 members ([M81-PERK-CONSOLIDATION.md](M81-PERK-CONSOLIDATION.md)). Perks: 66 complete (60 purchasable, 6 prerequisite-locked), 13 partial, 50 pending, 21 blocked. Enchantments: 13 prebound executable, 87 staged; all 100 binding techniques staged.

**Earlier M8.1 item-consumer baseline.** Runtime `1a50129`, fingerprint `5088dbd7…` with 43 members ([M81-ITEM-CONSOLIDATION.md](M81-ITEM-CONSOLIDATION.md)).

**Earlier M8.1 baseline.**
- Production `m8-catalogues` is the approved M8.1 consolidation, build `6.0-master-M8.1`, runtime `adf7f4f8…` with 43 members. See [M81-CONSOLIDATION.md](M81-CONSOLIDATION.md).
- §1 below records the original M7.2 starting baseline and is historical.
- Readiness counts come from the regenerated `summary.json`. The ledger now also records `executable`, `acquisition` and `evidence` for ancestries, enchantments and binding techniques.

## 1. Baseline (spec §1)

| Check | Result |
|---|---|
| Branch | `m8-catalogues`, starting from `6b7f97d` (handoff), parent `ee255f4` |
| Checkpoint | `checkpoint/Caldris-6.0-master-M7.2-staging.zip`. SHA-256 `bcbf31f5dd083c1a869d9b29cc370b8f0412d998fe856646c4461443e2b78e45` matches the trusted value. `verify-restore` exits 0 into a fresh path. |
| Runtime | `6.0-master-M7.2`, fingerprint `b4d110c641e60d47e6c8fb8d592d667a05ecb2b9c7b42f81e4f81ca4823d55be` (40 members), as pinned |
| State | staging, revision 0, second 0; 0 actors, editions, timers, transactions, pending tasks and occurrences |
| Content | 1,420 identities and 1,426 revisions, as expected. Second revisions exist for five focuses and `item.barrel`. |
| Regression | 229 tests OK on Python 3.13.18 / SQLite 3.53.1 (48.7 s) and on 3.12.3 / 3.45.1 (53.5 s). See `baseline/`. |

## 2. Inventory (M8A)

`ledger.py` verifies the checkpoint against its trusted digest and restores it into a temporary path. It then writes one row per content record (`ledger.json`) and the counts (`summary.json`).

Each row records:
- the family and whether it is authored or derived;
- the source archive and its SHA-256;
- the ID, version and head flag;
- the row SHA-256 and, for spells, the authored-row SHA-256;
- dependencies;
- status, mapping, handler family, rule IDs, coverage, blocked facets, and the tests that name the entry.

The tests are found by scanning the test sources, not by declaration.

| | Records | Identities |
|---|---:|---:|
| Authored | 1,246 | **1,240** |
| Derived (100 binding techniques, 80 alchemical formulas) | 180 | 180 |
| Total | 1,426 | 1,420 |

The authored families reconcile with the handoff:

| Family | Entries |
|---|---:|
| Spells | 320 (240 core, 40 hybrid, 40 minor) |
| Perks | 150 |
| Equipment and materials | 330 (weapons 40, armor 22, shields 8, focuses 30, equipment 150, materials 80) |
| Enchantments | 100 |
| Recipes | 150 |
| Consumables | 80 |
| Creatures | 100 |
| Ancestries | 10 |

I verified the source archives: digests are recorded in `summary.json`, and the spell, equipment and enchantment importers re-check their internal manifests.

**Current executable status, as counted rather than claimed.**
- **Spells:** 8 are `ready` and 50 are `tested` (batches S1–S5 and A1), and 262 are `staged`. See the regenerated `summary.json` for the exact commit. The regression is OK on Python 3.13.18 and 3.12.3.
- **Other families:** every entry is listed as `staged` with family triage pending. Some gear facets already execute through M4/M5 handlers: weapon dice and type, armor DR, shield defense, and mass, price and quantity. Their per-entry readiness will be established, not assumed, when each family's batch audits them.

Triage of the staged spells into work groups (deterministic from authored fields; this is triage, not a blocker):

| Group | Count | Meaning |
|---|---:|---|
| S-AREA | 76 | points, radii, lines, multi-target |
| S-PERSIST | 60 | timed or ongoing effects on creatures |
| S-RITUAL | 58 | ritual casting time |
| S-MINOR | 40 | tier-0 techniques |
| S-UTILITY | 24 | instantaneous non-attack effects |
| S-NONLIVING | 22 | objects, containers, sites, terrain |
| S-CONDITION | 14 | hostile conditions |
| S-ANTIMAGIC | 8 | counterspell, dispel, probes, wards |
| S1-RIDER | 4 | attack damage plus a movement or penetration rider |
| S-ILLUSION | 2 | illusions |

## 3. Mapping mechanism (engineering decision)

Staged content rows are never rewritten. `engine/catalogue_map.py` holds the reviewed programs.
- **Pinning.** Each program is pinned to the SHA-256 of the authored row it implements. A revised source row stops executing (`source revision needs mapping review`) until its mapping is reviewed again.
- **Fingerprinting.** The module is part of the runtime fingerprint, so every save records exactly which mappings it was played under.
- **Lookup.** Casting resolves the program in this order: a content program (the eight M3 rows), then the registry, otherwise refuse.

Two typed extensions were needed in S1, each with tests:
- **Stage requirements.** A mastery stage may replace the confirmed requirement list. `flame.fire_lash` uses this: when Mastered, it may bend around one partial cover obstacle.
- **Program penetration.** A program may add armor penetration once to the DM's typed harm terms. `stone.stone_fist` uses this when Mastered.

The build is now `6.0-master-M8.0`: new archives require the registry module, while M7.0–M7.2 archives remain readable (`tests/test_m8_portable.py`).

## 4. Batch S1 · single-target attack damage

| Entry | Program | Coverage |
|---|---|---|
| `arcane.force_lance` | 2d6+SPI force, 35 m; Refined 50 m; Mastered 3d6+SPI | Creature targets. Object targets are blocked (B-NONLIVING). |
| `flame.fire_lash` | 2d6+SPI fire, 10 m, line of effect; Refined 15 m; Mastered: bend around one partial cover obstacle | Full |
| `radiance.radiant_lance` | max(0, 3d6+SPI) radiant, 30 m; Refined 50 m; Mastered 3d8 | Full |
| `stone.stone_fist` | 2d6+SPI bludgeoning, 15 m, available stone; Refined 25 m; Mastered penetration 1 | Full |

`tests/test_m8_spells.py` covers:
- the registry pins, and that a revised row stops executing;
- each entry at Learned, Refined and Mastered against the authored values;
- range refusal one metre beyond the limit;
- MP payment including affinity, and MP spent on a miss;
- the requirement swap in both directions;
- penetration against DR.

The six M3 reviewed rows that also say "or object" keep their creature-only coverage. The ledger now lists that limitation explicitly.

## 4b. Batch S2 · protective reactions, absorption and restoration

There are two typed extensions, both closed and tested.

**Reaction programs.** A program with `reaction: {trigger}` is never cast on its own: a direct cast is refused. The defender's side declares it inside the incoming event, before that event's RNG (D07). The three hooks are:
- `attack`, as `reaction: "spell"` plus `reaction_spell`;
- `cast`, as `target_reaction`;
- `trauma`, as `reaction_spell`.

The trigger, the target scope and the damage type are checked before anything is paid:
- **Triggers:** `physical_attack`, `ranged_weapon_attack`, `spell_damage`, `damage`.
- **Target scope:** self only, until a stage grants a willing ally in range.
- **Damage type:** a fire ward against a force dart is refused, and the refusal rolls back.

The reaction spends the caster's reaction for the round and the authored MP. It protects that one event only and leaves no state behind, so a retry or a restore cannot replay it.

**Absorption pools.** `absorb` takes HP loss only after D08 mitigation:
1. penetration;
2. DR, including wards;
3. susceptibility;
4. absorption.

Pools are whole HP. A reaction pool (one event) is applied before persistent pools, which are applied in expiry order. A recast of the same spell replaces its pool. The `physical` damage group means bludgeoning, piercing and slashing; it is used by DR wards and pools.

| Entry | Program | Coverage |
|---|---|---|
| `arcane.shield` | reaction: +2+⌊max(0,SPI)/2⌋ defense against one aware attack roll against physical defense; Refined: willing ally within 5 m; Mastered: +1 | Full (see R-M8-04) |
| `storm.wind_ward` | reaction: +3 defense against one ranged weapon attack; Refined +4; Mastered ally within 5 m | Spell projectiles blocked (R-M8-04) |
| `flame.fire_ward`, `frost.frost_ward` | reaction: absorb max(0,1d6+SPI) of one fire or cold event; Refined 1d8; Mastered ally within 5 m | Full |
| `stone.stone_ward`, `verdance.bark_guard` | the same against physical damage; the material requirement is confirmed | Full |
| `radiance.radiant_ward` | reaction: absorb max(0,1d4+SPI) of one incoming spell's damage, any type; Refined 1d6; Mastered ally | Non-spell supernatural attacks blocked (R-M8-04) |
| `stone.stoneskin` | touch: pool of max(0,1d6+SPI) physical HP loss, 10 min until discharged; Refined 1d8; Mastered 1 h | Full |
| `verdance.barkskin` | touch: DR 2 against physical damage, 10 min; Refined 1 h; Mastered DR 3; no stacking | Full |
| `radiance.greater_mend` | touch: Mend stabilization and acute treatment, heal max(0,3d6+SPI) within the recoverable ceiling, repair one identified structural injury; Refined 5 m; Mastered 3d8 | Catastrophic injury stays (D02) |

**Tests (14).** They cover:
- normal and refused casts;
- trigger, type and awareness eligibility;
- ally consent and range after Refinement;
- the reaction budget across a round;
- Refined and Mastered magnitudes, with die sizes checked by face bounds;
- absorption after DR;
- mixed-type trauma;
- pool persistence, discharge, replacement and expiry;
- DR non-stacking;
- structural repair that leaves catastrophic injury untouched;
- an exact retry and a restored retry that charge nothing twice.

## 4c. Batch S1b · attack damage with typed on-hit riders

**Riders.** A closed rider vocabulary (`slow`, `push`, `pull`) can be set per program or per stage.
- `slow` is a real movement penalty. The `move` op enforces it. It never stacks within a spell, and it ends at the start of the caster's next turn, so a target that acts earlier in initiative is still covered. A 12 s backstop clears it outside battle.
- `push` and `pull` need a feasibility declaration before RNG. They report the distance, because there is no scene geometry to change.

**Alternatives.** An authored mastery alternative replaces the effect and rider. It is refused before that stage and refused in combination with Overcast or modification.

| Entry | Coverage |
|---|---|
| `frost.ice_lance` | Full: 2d6+SPI cold, slow 2 m (Mastered 3 m), Refined 50 m |
| `frost.water_jet` | Creature targets: 2d4+SPI, needs at least 5 L of water, push 2 m (Mastered 3 m); objects blocked (B-NONLIVING) |
| `verdance.vine_lash` | Full: 2d6+SPI, existing vine; Mastered alternative `pull` deals 2d6 without SPI and pulls 2 m |
| `frost.glacial_spear` | Creature targets: 3d6+SPI cold, Refined +1 accuracy, Mastered 60 m; penetration on a "physical ice component" blocked (R-M8-02) |

## 4d. Batch S3 · typed check modifiers and movement

**Check claims.** A `character_check` may claim active effects. The engine verifies five things:
- the effect is on the checking actor;
- its typed scope covers the skill;
- its typed scope covers the check context (active vs DM resistance);
- identical spells never stack, and authored exclusive groups (Veil and Mask Presence) are honoured;
- once-only blessings are expended.

The authored circumstance, such as "dim light or shadow", stays the adjudicator's declaration. It is recorded in the scope, not inferred. A recast of a check effect on the same target replaces it.

**Self-only scope.** Self-only target scope (`targets: self`) is now enforced for ordinary casts, and stages may widen it.

| Entry | Coverage |
|---|---|
| `umbra.veil` | Full: +2 Stealth (Refined widens the scope to partial concealment in ordinary light; Mastered 1 h); excludes Mask Presence |
| `umbra.mask_presence` | Full: concentration, +2 Stealth or Deception to pass unnoticed; Refined willing touched creature; Mastered 1 h |
| `storm.sound_mask` | Full: +2 sound-based Stealth; Refined willing touched creature; Mastered 1 h |
| `hybrid.wild_camouflage`, `hybrid.scentless_passage` | Full: +3 within the authored scope; Refined 5 m; Mastered 8 h |
| `radiance.bless` | Full: +1 next resistance check, expended (Mastered +2); Refined 20 m |
| `radiance.clear_mind` | Full: +2 next resistance check against fear, expended; Refined 10 m; Mastered 1 h |
| `radiance.luminous_shroud` | Full: +2 resistance against hostile supernatural concealment; Mastered 1 h (Refined dimming is cosmetic) |
| `radiance.courage` | Advantage against ordinary fear, Refined 20 m; Mastered second creature blocked (R-M8-01 multi-target) |
| `storm.wind_step` | Full: movement +3 m without stacking; Refined willing touched creature; Mastered 1 h |

## 4e. Batch S4 · attack-side conditions and sight-dependent defenses

The `condition` op now has a closed channel set. Attacks and spell attacks read two kinds of state:
- **The attacker's own afflictions.** Dread gives disadvantage on its next attack roll, expended or expiring after one round. Pain gives −N to attack rolls and to physically demanding checks. "Physically demanding" uses the one existing M4 definition.
- **The defender's protections against a declared sight-dependent attack.** Blur covers the first N such attacks each round. A mirror duplicate is spent per attack and vanishes at zero, and it never stacks with Blur. The afterimage reaction covers one attack.

Advantage and disadvantage use the existing two-die resolution, so they cancel and do not stack.

| Entry | Coverage |
|---|---|
| `umbra.dread` | Against magical resistance (R-M8-05); Refined 30 m. The Mastered intimidation-resistance rider is blocked (R-M8-05). |
| `umbra.phantom_pain` | Full: concentration, −2 (Mastered −3), Refined 30 m |
| `umbra.blur` | Full: Refined willing touched creature; Mastered first two attacks per round |
| `umbra.mirror_double` | Full: Mastered two duplicates; Refined placement is positional only |
| `umbra.afterimage` | Full: reaction; Refined willing creature within 3 m; Mastered 10 m |

## 4f. Batch S5 · fall reactions, named-group restoration, mana transfer

| Entry | Coverage |
|---|---|
| `storm.featherfall`, `frost.water_cushion` | Full: a reaction to a trauma event declared with `cause: "fall"`. It absorbs max(0,2d6+SPI) of that event for a willing creature within 10 m (Refined 20 m; Mastered 3d6). Water Cushion also confirms available water. |
| `radiance.dawn_chorus` | Full: up to 4 distinct, named, willing living recipients, each in range (Refined 25 m; Mastered 6). Each gets its own roll and SPI, Mend stabilization and healing within the recoverable ceiling. One payment covers all. Nothing is inferred from an area. |
| `arcane.mana_transfer` | A chosen 1..max(1,4+SPI) personal MP, beyond the casting cost, goes to another Kindled creature without exceeding its maximum (Refined 5 m; Mastered +4). It never draws on vitality or reservoirs. Reservoir recipients are blocked (B-NONLIVING). |

The tests learn the tier-4 spell through real advancement: `raise_attribute` to INT 5, then `study_spell` with its learning check. No fixture shortcut is used.

## 4g. Player rulings applied (2026-12-20)

The player ruled on R-M8-01 to R-M8-05, matching [ChatGPT's recommendations](CHATGPT-RULINGS.md). The rulings are recorded in `DECISIONS.md`.
- **R-M8-02.** Glacial Spear is cold only. It has no penetration, because no physical component is defined.
- **R-M8-04.** Reaction triggers now follow the incoming attack's actual nature:
  - `material_projectile`: ranged weapon attacks and the explicitly propelled-material spells Stone Dart and Thorn Dart. Force, energy and ice-damage spells are not included.
  - `supernatural_damage`: spells and attacks declared `supernatural`, such as creature abilities.
  - Arcane Shield keeps attack rolls against physical defense, as ChatGPT affirmed.
- **R-M8-05.** Hostile is a spell attack against magical resistance, and it is now binding. Mastered Dread also imposes disadvantage on the next intimidation-resistance check, declared on a resistance check with `against: "intimidation"`. That part is expended separately from the attack part.

## 4h. Batch A1 · instantaneous area damage (R-M8-01)

A cast may declare `exposed` creatures, each with a basis, cover and its own harm terms, and may record `excluded` creatures with a reason. The engine:
- refuses duplicates, absent creatures (a different place), total cover, exposure beyond an authored cap or chain spacing, shapes not available at the caster's mastery, and single-target casts of an area spell, all before payment;
- takes one payment;
- gives each target its own attack roll, its own base dice (crits double base dice, never SPI), SPI once and its own D08 mitigation, in declared order.

The caster may catch themselves. The size is recorded; the DM declares exposure against it.

**Entries (13):** fireball, inferno, force cataclysm, glacial silence, hail squall, avalanche, skybreaker, tempest, lightning bolt, fault strike, earthshatter, lightning chain and combustion pulse. A per-entry test walks every one at Learned and Mastered: the casters for tier-4 and tier-5 entries get INT through `award_xp`, `raise_attribute` and `study_spell`. Object, ignition, freezing and structural consequences stay blocked under R-M8-03 until object state exists.

## 4i. Batch R1 · spell restraints (R-M8-05)

A hostile restraint resolves against magical resistance. A hit inserts a linked condition (`cause: spell`, id = the maintaining effect) and records restraint HP where authored: max(min, base+SPI) with stage increments.
- **Escape** (`release_condition`, route `escape`, an action): the escaper rolls d20 + attribute + skill rank against the caster's d20 + INT + current rank + 2×affinity. Ties hold. AGI+Acrobatics needs a declared feasibility, and the escapes are only those the entry authors.
- **Refused routes:** a refused declaration rolls back, so the action is kept. Assist and the caster's "release" route are refused: the caster ends the hold by dismissing concentration, and allies end it by destroying it, which is blocked under R-M8-03.
- **Ending the hold:** a successful escape, concentration ending, expiry and recast-with-dismiss all end the effect and its condition together, and `audit_world` passes.
- **Scene conditions:** a stage restraint may name `when`, a scene condition the DM declares among the requirements. Mastered Root Grip restrains only with "roots sufficient to restrain" declared, and otherwise stays halved movement (as authored: "restrained … if roots sufficient").
- **Duplicate guard:** a second hold by the same source on the same target is refused. With one concentration slot this is reached only through recast-with-dismiss, which replaces the hold.

**Entries (4):** arcane snare, ice prison, stone snare, root grip. Destroying a restraint by damage stays blocked (R-M8-03, 3 entries).

**Regression:** 280 tests, OK on Python 3.13.18 and 3.12.3.

## 4j. Batch O1 · sight holds, round durations, displacement (R-M8-05)

These are hostile casts against magical resistance. The holds reuse R1's linked-condition machinery:
- **`unseeing`:** the creature's sight-dependent attacks are at disadvantage, and checks declared `sight` are refused ("cannot see"), so the DM calls a nonvisual check instead.
- **`nightmare`:** disadvantage on all of the creature's attacks, plus the unseeing check refusal.
- **`misdirected`:** disadvantage on sight-dependent attacks and on checks declared `sight: navigation|locate`.

Escapes are the authored "SPI + relevant resistance skill" against INT + Umbra + affinity. Per the R-M8-05 guidance this is SPI + Spiritual Attunement; Concentration is not offered because the source does not call for it.

*Interpretation to confirm:* "unable to see" ⇒ disadvantage on sight-dependent attacks. Nightmare Prison's mastered text ("no attack disadvantage beyond inability to see") implies it, but no core blindness rule exists.

**Round durations:** "N rounds" ends at the start of the caster's Nth next turn in battle, whatever the turn order (schema-free: due = now + 6(N+1), cleared at that turn start when due ≤ now + 6). Out of battle it lasts 6N seconds.

**Displacement (`displace`):** pushes away from the caster: exactly max(1, flat+SPI) m, or up to that, declared. The DM declares feasibility before the roll; an infeasible push records 0 m.

**Entries (5):**
- **blindfold:** 1 round; Mastered 2 rounds. No escape is authored.
- **misdirection:** concentration. The Mastered second creature is blocked as `ENG-MULTIHOLD`: two independent holds under one concentration need a reviewed design.
- **nightmare prison:** requires a target that is not fear-immune. Mastered adds the alternative `visual_prison`, which ignores fear immunity and only blinds. Alternatives may now carry their own hold and requirements.
- **force push** and **gust:** objects, the Mastered object pairs and environmental damage are blocked under R-M8-03.

**Deferred to creature tags (M8E):** rebuke (supernatural undead, "cannot approach the caster"), calm animal (ordinary animal, attitude). Heat metal waits on R-M8-03 object state.

**Regression:** 285 tests, exit 0, on Python 3.13.18 and 3.12.3.

## 4k. Corrective tranche · independent QA findings QA-001 to QA-005

All five reproduced here and are corrected under existing rules (see [QA-CORRECTIONS.md](QA-CORRECTIONS.md)):
- effective presence for group recipients, area exposure and third-party reaction casters;
- weapon proficiency and delivery from the held weapon, with an explicit thrown mode;
- restraint at travel departure and resumption, plus a journey pause when a hold lands;
- a structured refusal for a reused award source.

They stay open pending Codex's pinned retest.

The approved CHATGPT-RULINGS text is pinned as binding in DECISIONS.md, with three alignment fixes:
- Radiant Ward absorbs only the supernatural part of a hit;
- a displacement must stay within the current place;
- retry and restore tests for areas and restraints.

**Regression:** 296 tests, exit 0, on Python 3.13.18 and 3.12.3.

## 4l. Batch P1 · manufacturing recipes (production plans)

**Facet matrix:** `review/m8/audit.py` writes [FACET-MATRIX.md](FACET-MATRIX.md) and `facets.json`, a one-pass dependency/facet matrix of every staged family (M8-EXECUTION-PRIORITIES §1).
- Largest shared hints: object state (122), check modifiers (109), derived modifiers (86).

**Mapping:** `catalogue_map.CRAFT` pins 149 of 150 manufacturing recipes to the sha256 of their catalogue row.
- `production_plan()` derives the existing craft plan from the row:
  - the row's skill, attribute and base DC;
  - standard quality DCs and the masterwork limit;
  - severe failure loses the inputs;
  - exceptional and extraordinary results improve quality;
  - no MP.
- It accepts only rows with an exact batch rule, one output and no byproducts.
- A changed row is refused ("source revision needs production mapping review").
- `professions.recipe()` is the single gate. Overload and bindings now read plans through it.
- Pins are regenerated by `review/m8/gen_production.py` (`--check` exits 0 when unchanged).

**Excluded:** `recipe.item.clay_jug`. Its skill, Pottery, is not a registered skill, so it fails closed. Choose one of the following (authoring or rule decision):
- add Pottery as a skill;
- re-author the recipe under an existing skill.

**Tests:** `tests/test_m8_production.py` runs every pinned recipe end to end on a synthetic save: learn, start at the named facility, work the authored time, finish. It asserts the exact output lot and the exact debit of each input.
- **Crafter:** rank 3, attribute 0, so the modifier is +3. The six DC-25 recipes succeed only through the existing natural-20 degree shift. That shows those recipes sit at the edge of a rank-3 crafter, which is a balance observation for M8F, not a defect.
- **Negatives:** the unmapped recipe, a tampered row, and the wrong facility.

**Authoring dependency (AUTH-FACILITY):** no catalogue item provides a workshop. The tests author synthetic stations, so in play no pinned recipe can start until facility records exist. The nine facilities needed are forge, woodshop, sewing_bench, leather_shop, jewel_bench, artifice_shop, bindery, glassworks and kiln. The ledger lists this as a blocked facet on each recipe.

**Ledger:**
- recipes: tested 149, staged 1;
- spells: staged 253, tested 59, ready 8.

**Regression:** 298 tests, exit 0, on Python 3.12.3 and 3.13.18.

## 4m. Batch P2 · alchemical formulas

**Mapping:** `catalogue_map.ALCHEMY` pins 75 of the 80 formulas to the sha256 of their consumable's catalogue row. `alchemy_plan()` checks the formula recipe against that row:
- inputs, including a consumed vial;
- output;
- work time and facility;
- skill and attribute;
- the 60% batch fraction;
- quality, and unit per batch;
- that "qualified magical source" holds exactly when the formula needs mana.

The engine already enforces the approved tier DC and work time (spec IX).

**Mana and quality:**
- The catalogue's per-unit draft MP is charged per unit, which is how the engine already charges alchemy. A magic-dependent formula is paid from the brewer's own mana, so an Unkindled brewer is refused it and can still brew mana-free formulas.
- Output quality was held to standard until R-M8-07; §4p applies the approved quality and funding terms.

**Excluded, failing closed:**
- the three scrolls (light, gust and alarm), which have no inscription mana terms and wait for scroll programs;
- the mana crystal and the mana elixir, which reserve energy and need a stored-energy program.

Consumable *effects* (the use programs) are a separate, later batch. A brewed item exists but is not yet usable by an engine program.

**Tests:** in `tests/test_m8_production.py`:
- Every pinned formula is brewed end to end. The brewer has INT 1, SPI 1 (16 MP) and Alchemy rank 3, so +4. The checks cover exact time, exact MP, the exact ingredient debit and the output.
- A batch of three: time = ⌈work × 2.2⌉ in minutes, three times the MP, quality capped at standard.
- Unkindled access, both open and refused.
- Unpinned formulas and changed rows are refused.

**Balance note for M8F:**
- A level-1 brewer needs SPI 1 to reach the 16 MP a tier V formula costs. The M4 draft (12 MP) cannot brew tier V at all.
- DC 26 succeeds at +4 only on a natural 20.

**Ledger:**
- alchemical formulas: tested 75, staged 5;
- recipes: tested 149, staged 1.
- The two facilities are added to AUTH-FACILITY: alchemy_bench and alchemy_lab.

**Regression:** 301 tests, exit 0, on Python 3.12.3 and 3.13.18.

## 4n. Batch P3 · consumable use programs

**Mapping:** `catalogue_map.CONSUMABLE_PROGRAMS` holds 26 hand-reviewed programs, each pinned by the sha256 of its catalogue row and validated with the spell effect and scope validators. `professions.consumable()` is the single gate: an authored M4 `use`, or a pinned program. Commerce now uses the same gate.
- **Restoration (5):** restorative, healing_major, healing_elixir, restoration_elixir and stamina_tonic run through the M4 `use` primitive:
  - dice plus flat, times the quality multiplier, rounded down;
  - capped at the recoverable maximum;
  - the stamina tonic's 10-minute "no effect" interval is a lockout effect; a dose taken within it is consumed and restores 0.
- **Effects (21):** typed effects on the user, through the spell effect table:
  - `ward:physical` DR: stone skin +1, stone guard +2;
  - `stride` movement: windstride +2 m, storm dash +5 m;
  - the new `resist:<type>`, which adds D08's existing "resistant" trait (half damage, no stacking with other resistance): heat and cold resist, fire and frost ward;
  - 15 scoped check modifiers, which are expended by one check unless the source says "checks". Steadfast grants advantage.
- **Duration:** scales by quality only where the source declares duration (masterwork windstride: 90 s). The bonus values never scale.
- **Application time:** an entry-specific application time (stone skin and stone guard 60 s, herbal poultice 600 s) is quiet time outside battle, using the existing timed-activity rule, instead of an action.
- **No stacking:** a consumable effect replaces any earlier consumable effect in the same channel on the same creature ("identical enhancements do not stack"; the source says "strongest identical effect only"). This replacement is how I implemented that line.
- **Self only:** applying a consumable to another creature is not mapped (P3-OTHER).

**Not modelled, listed per entry and returned as `not_modelled`, never implied:**
- treatment of injury, bleeding and organs (B-INJURY);
- wind penalties (B-WEATHER);
- revealing objects (R-M8-03).

**Staged, failing closed (54):**
- throwables and areas: bursts, smoke, frost, roots, beads;
- the three scrolls;
- stored-energy items: the mana crystal and mana elixir;
- recipe-preselected effects: antivenom, verdant adapt;
- "instant" bonuses with no expiry: cleanser, field clot;
- object, terrain, light, sensory, flight and teleport effects;
- invisibility, doubles, barriers, regrowth and repair resin.

**Open point for the player:** whether a spell and a consumable of the same kind stack. For example, `flame.fire_ward` and a fire-ward potion. Currently they do. My recommendation is not to: spec IX's "identical enhancements do not stack" reads as covering any source.

**Tests:** in `tests/test_m8_production.py`:
- every mapped consumable is used end to end (exact restoration, or exact channels, values and expiry, and the dose consumed);
- quality scaling only of the declared field;
- a scoped check bonus is expended after one check and refused for another skill;
- resistance halves fire and not cold;
- ward replacement, and stride;
- application time needs a safe, out-of-battle declaration;
- the lockout;
- unmapped and changed rows are refused;
- world audit and portable validation pass with consumable effects live.

**Ledger:** consumables tested 26, staged 54.

**Regression:** 306 tests, exit 0, on Python 3.12.3 and 3.13.18.

## 4o. Batch E1 · equipment profiles (all 330)

The importer already maps each profile's mechanical fields. `catalogue_map.equipment_facets()` classifies, per entry, what the engine executes and what has no state yet. An unknown weapon property, focus function or item effect fails closed.

**New or fixed in the engine:**
- **Reload (VIII.2):**
  - In battle, a shot leaves the crossbow `unloaded` (an optional lot field).
  - The new `reload` op spends the turn's unused movement opportunity: it needs no prior movement this turn, and the creature cannot move after it.
  - Outside a battle, reloading is incidental. A reload perk is not mapped.
- **Concealable:** a `concealing` lot on a Sleight of Hand or Stealth check grants advantage, only for a concealable weapon.
- **Shield minimum STR:** VIII.3's insufficient-STR rule (disadvantage on physically demanding actions, half movement) is applied to a held shield as to armor. This is my reading of a table that gives shield minimums without stating the consequence.
- **Focus functions now reach their designated checks:**
  - spell learning (completion roll);
  - research (theory and experiment stages);
  - spell modification (a declared modification only, not Overcast-only control);
  - Concentration character checks (any-current focuses);
  - enchanting production (binding currents).
- **Defect fixed:** concentration maintenance after damage passed no currents, so Umbra and Radiance concentration focuses could never apply. The new test fails without the fix (verified by reverting the line).
- **Defect fixed:** a zero-handed talisman needed a hand. Worn now counts as active use for a handless focus.

**Tests:** `tests/test_m8_equipment.py`:
- **Every weapon (40)** hits with its authored dice, its proficiency derived from the profile, two hands where authored, and ammunition consumed. Heavy weapons are rolled with disadvantage.
- **Properties:**
  - penetration 1 and 2 against chainmail;
  - heavy;
  - finesse permitted and refused;
  - versatile, with the die checked against its bound;
  - two-handed refused in one hand;
  - missing ammunition and beyond-range refusals;
  - defensive parry costs 1 SP.
- **Reload:** the full battle cycle.
- **Concealable:** advantage and refusal.
- **Every armor (22):** DR against an 8-point hit, movement and stealth penalties by class, minimum STR.
- **Every shield (8):** interception raises defense and an attack from the rear ignores it; Shield Block doubles the bonus; tower movement; minimum STR.
- **Every focus (30):** +3 at masterwork only for its function, its current and while in active use. Wired checks are each compared with an unfocused twin: Concentration, modification, research and learning, plus the maintenance fix.
- **Every item and material (230):** an exact inventory lot with exact mass.

**Not modelled (blocked facets, listed per entry):**
- reach and extended reach, which need scene geometry (B-GEOMETRY, 7);
- shield Bash, Brace, Wall and Take Cover, whose timings spec VIII says are still to be finalized (B-SHIELD-ACTIONS);
- magical-detection focuses (B-DETECT) and ritual focuses (S-RITUAL);
- the draft material vessel and durability adjustments (B-COMPOSITE, 36);
- the contextual uses of mundane items, which the source itself marks `requires_contextual_adjudication` (DM-CONTEXT).
- The enchanting focuses are wired, but cannot apply until catalogue enchantments are executable, because the fixture bindings have no currents.

**Ledger:** equipment-materials tested 336 of 336 rows (330 entries plus price revisions).

**Regression:** 316 tests, exit 0, on Python 3.12.3 and 3.13.18.

## 4p. Corrective tranche QA-006 and QA-007, with R-M8-07 applied

Details and tests are in [QA-CORRECTIONS.md](QA-CORRECTIONS.md). The binding decisions are recorded in [DECISIONS.md](../../DECISIONS.md).

- **QA-006 (thrown damage).** Thrown melee weapons keep their melee attribute damage (master VI). Only Archery uses AGI with no attribute damage. This withdraws my QA-004 interpretation.
- **QA-007 and R-M8-07(d) (stacking).** Identical enhancements (defense, resistance, ward, stride, resist) count only the strongest active source, whether spell or dose, and each source keeps its own expiry. Doses no longer replace each other.
- **R-M8-07(a).** Per-unit draft MP was already implemented as approved.
- **R-M8-07(b).** Alchemy uses the quality DC offsets, up to masterwork. An exceptional or extraordinary result improves one grade within the caps.
- **R-M8-07(c).** `start_project` accepts optional `reservoirs` (`[{focus, limit}]`, the same draw rules as casting) for an alchemy bill. An Unkindled brewer can brew a magic-dependent formula from a donor-charged reservoir. A shortfall is refused and never taken from vitality.
- **Pottery.** It is a trade skill, so Clay Jug is mapped: 150 of 150 manufacturing recipes.
- **Shield STR.** The minimum-STR reading in §4o is now player-approved.
- **Regression:** 319 tests (321 with the hampered-travel follow-up), exit 0, on Python 3.12.3 and 3.13.18. The ledger shows recipes 150 tested, formulas 75 tested and 5 staged, consumables 26 tested and 54 staged. Its summary now names `parent_commit` with input digests, since the commit that holds it is the evidence pin.
- **Hampered travel (follow-up commit).** A hampered walker now travels at half pace, retimed when the hold starts or ends. Restrained still pauses, and a mount is refused. See QA-CORRECTIONS interpretation 1.

## 4q. Batch C1 · creature sheets (all 100 archetypes)

**Source fidelity.** I checked every archetype against the shared formulas. HP, SP, MP, physical defense and magical resistance all equal the character formulas from their attributes. The only exceptions are the 17 rows with an explicit `hp_override`, which the sheet uses exactly. A creature sheet therefore reuses `derived()`, with that override applied.

**Implemented** in `engine/creatures.py`, with DM operations:
- **`spawn_creature`** builds a pinned archetype sheet. The row digest is checked against `m6-pins.json` on every read. The sheet holds:
  - exact attributes;
  - fixed skill ranks up to 5, stored as the progress that yields that rank, so every rank path reads them unchanged;
  - full resources;
  - Kindled only where the row has MP, with affinities limited to the currents the row names (the verdant elemental names none).
  - It has no origin, ancestry or creation budgets. The audit re-derives all of this from the source.
- **Natural attack.** A creature attacking without a weapon uses its authored dice, damage type and reach, with its authored attribute and skill. The 8 creatures whose attack is a magical attack are refused until C2.
- **Natural protection,** in `encounter.damage`, so it applies to every source (attacks, spells, areas, trauma):
  - authored DR, taking the larger of authored and declared DR;
  - authored type traits (immune, resistant, vulnerable) under D08;
  - the wraith's resistance to mundane physical damage;
  - the glass serpent's +2 DR against slashing only;
  - poison-damage immunity;
  - "no biological bleeding" refuses a hemorrhage wound.
- **Battle movement** uses the authored speed, and sprint doubles it. A character's base stays 10 m.
- **Progression.** Character progression operations are refused on a creature.
- **`creature_reward`.**
  - Its resolution is `defeated` (HP 0 or not alive) or `noncombat`.
  - The amount is bounded by the row's `reward_xp_reference`, as a total per instance.
  - Each recipient can be rewarded once.
- **`harvest`.**
  - It needs remains (the creature is dead) and a harvester at the same place.
  - The material must be a listed candidate.
  - The DM declares the attribute, skill and DC before RNG.
  - The amount is cumulative up to the row's quantity ceiling.
  - Each harvester gets one attempt per material. A failure yields nothing.

**Every ability clause is accounted for.** Each of the 257 `;`-separated clauses belongs to exactly one ability with a family code, and a changed row fails on clause coverage. These counts are clauses; the ledger's `blocked_facets` counts abilities, where one ability may span several clauses.

Mapped in C1 (84 clauses):

| Family | Clauses |
|---|---|
| TRAIT | 39 |
| LIFE | 29 |
| NOTE (restates an ordinary rule, or a narrative fact) | 11 |
| RANK (unscoped) | 5 |

Blocked (173 clauses):

| Family | Clauses |
|---|---|
| C-MOVE | 41 |
| C-MAGIC | 15 |
| C-GRAPPLE | 14 |
| C-CONCEAL | 14 |
| C-CHECK | 12 |
| C-RESTRAIN | 9 |
| C-SENSE | 8 |
| C-RIDER, C-TELEPORT, C-HEAL | 7 each |
| C-OBJECT, C-AREA | 6 each |
| C-CHARGE | 5 |
| Others | 3 or fewer |

The 8 magical natural attacks are blocked separately (C-MAGIC).

**Tests** (`tests/test_m8_creatures.py`, 7 tests). All 100 spawn with exact HP, SP, MP, defenses, ranks, movement, DR and life, and survive export and restore. A tampered sheet is refused, and so is a changed source clause list. Exact arithmetic against the iron golem: lightning ×1.5, slashing (16 − 6) / 2. Further cases: the wraith with mundane and supernatural hits, the glass serpent with slashing and blunt, flame elemental fire immunity, skeleton poison and hemorrhage. Also covered: natural reach and attribute, eagle battle speed, reward ceiling and once-only use, and harvest remains, ceiling, attempt and yield.

**Regression:** 328 tests, exit 0, on Python 3.12.3 and 3.13.18. The ledger shows creatures 100 tested at C1 scope. The stale R-M8-07 blocker on alchemy recipes was removed.

## 4r. Batch C2 · innate magical attacks

**New operation `creature_ability`** (actor, target, ability, distance, reason; harm only for damaging abilities; optional `target_reaction`, `sight_dependent` and `visible`). It is an ordinary action:
- It consumes the creature's turn action in battle.
- It pays the authored MP from the creature's own mana, with no vitality substitution, and a miss still pays.
- The authored range is a hard limit.
- Presence is checked like any targeted action.

**Attack abilities.**
- The roll is d20 + INT + the authored current rank against magical resistance plus resistance protection.
- The rows state this formula explicitly, so no affinity bonus is added. This is my reading: the authored term overrides the R-M8-05 default.
- A natural 20 doubles the dice.
- Dread, pain and sight holds on the attacker apply.
- The target may react, and Radiant Ward covers creature abilities (R-M8-04).
- Damage is dice plus SPI, through the shared `damage()` as supernatural, so the target's traits and DR apply.

**Mapped** (all 15 C-MAGIC clauses, plus 6 natural attacks):

| Creature | Ability | Terms |
|---|---|---|
| Ember hound | flame | 10 m, Flame 3, 2d6+SPI fire, 4 MP |
| Thunderhawk | lightning | 15 m, Storm 3, 2d6+SPI lightning, 4 MP |
| Crypt oracle | force | 15 m, Arcane 4, 3d6+SPI, 7 MP |
| Crystal sentinel | force | 10 m, Arcane 4, 2d6+SPI, 4 MP; the prose omits the type, and I read "force attack" as force |
| Astral colossus | force blast | 15 m, Arcane 5, 5d6+SPI, 11 MP; read as a single-target attack, because it rolls against one resistance |
| Wight | fear | 10 m, visible target, SPI + Spiritual Attunement against DC 16; on a failure, dread (disadvantage on the next attack) |
| Six elementals (shade, radiant, flame, frost, storm, arcane) | natural | every term derived from the row's own consistent attack block |

- **Shade lash:** it deals no damage. On a hit it applies `hindered`, a new condition spent by the target's next attack, spell attack or check.
- **Rider window:** "next attack" and "next action" state no time limit. Both riders carry a 12 s backstop, which covers the target's next turn whichever order the combatants act in.

**Authoring conflict (AUTH-CONFLICT).** The ember hound's and thunderhawk's attack blocks name a bite or talon (1d8 piercing, reach 2 m) but give it the prose ability's magical terms (INT + current rank 3, SPI damage, 4 MP). I did not choose between the two readings. Those two creatures have their ranged abilities but no natural attack until the row is revised.

**Tests:** 4 in `tests/test_m8_creatures.py::Magic`.
- Each of the 10 damaging abilities: the authored terms, the range limit, a hit at the lowest face that meets resistance, exact MP and exact damage.
- Crit doubling, a paid miss, insufficient mana, a weapon attack refused, and a non-creature refused.
- Radiant Ward absorbing a creature ability.
- Wight fear, resisted and taking hold, then spent by the next attack. Shade lash spent by the next check. Export and restore.

**Regression:** 332 tests, exit 0, on Python 3.12.3 and 3.13.18.

**Corrections after ChatGPT's C1 review** ([CHATGPT-C1-DISPOSITION.md](CHATGPT-C1-DISPOSITION.md), be66413, sha256 `edd77e21…`):
- **Stale ledger at C1 (my error).** The `ledger.json` and `summary.json` committed in 3bb6c4c and bd270c0 came from the wrong scratch directory. I chose it with `ls … | tail -1`, which sorts names, not times, and picked an R1-era run. Those files showed parent d5fab40, with creatures and recipes staged. The C1 tests and the counts written in §4q came from a correct run; only the committed ledger files were wrong. The C2 commit and this one regenerate them from an explicitly named fresh directory.
- **Per-component supernatural origin.** `damage()` took one event-wide flag, so a future mixed hit could have stripped the wraith's resistance to mundane damage from its mundane part. The flag is now per component, shared by creature traits and the R-M8-04 absorption pools. A single flag still covers a single-source event. No current path produced a mixed supernatural hit; this closes it before one does. The test is a mixed slashing and fire hit on the wraith: slashing is resisted, fire is not, 15 in all.

## 4s. R-M8-08 applied to the creature engine

The player approved R-M8-08 on 2026-12-20 (DECISIONS.md, d75e644). This tranche changes C1 wherever C1 differed from the approved clauses.

- **(a) One resolution identity.** `creature_reward` now takes a `challenge` label. The first award records `{kind, challenge}` on the creature. Every later award must name the same kind and challenge. A different challenge, or a "defeated" award after a "noncombat" resolution, is refused with "already resolved". The ceiling stays a shared total, and each recipient is still paid at most once. A save whose creature has rewards but no recorded resolution fails validation.
- **(b) Harvest.**
  - *Declared terms.* The DM declares every term before RNG: check (attribute, skill, DC), `tools` (carried lots, which may be an empty list), `feasibility`, `risk`, `seconds`, `safe`, and optionally an exact `spoilage` quantity.
  - *Timed work.* The work runs as a timed activity. An interruption stores the elapsed work, but only for the same harvester under identical terms (a digest of the terms). The check is rolled when the declared duration has elapsed. While one harvester's work is in progress, another cannot start on that material.
  - *Attempts.* Each material on the remains gets one genuine attempt across all harvesters. A further attempt needs a recorded `retry` basis, and the same basis cannot be used twice. Each successful lot is named `harvest:<creature>:<material>:<attempt>`.
  - *Ceiling.* Harvested and spoiled quantity both consume the authored ceiling.
  - *Failure.* A failure yields nothing unless spoilage was declared.
  - *Harvest ends a transaction.* Like other timed operations, it must be the last action in its transaction.
  - *Assistance.* The engine has no general check-assistance rule, so collaborative harvest is not offered (see §6).
- **(c) Nonliving bodies.**
  - *Wounds.* A creature whose row says `living: false` takes HP damage and `structural` or `catastrophic` injury classes. `acute` and `hemorrhage` are refused with "no biological injury". *Corrected in §4w:* as first published this check ran inside `damage()`, after the attack die, so an ineligible declaration committed on a miss and was refused only on a hit. The earlier claim that it ran "before any dice" was wrong. No undead row states relevant anatomy, so none is excepted.
  - *Recovery.* These are all refused for a nonliving creature, before payment or dice: Mend and other heal spells (single target and group), medical stabilization, and natural HP recovery on rest.
  - *Unchanged.* Living plants (thorn maw, verdant elemental, elder treant) and the shade elemental have `living: true` and are unchanged.
  - *Blocked.* The life state at 0 HP for a nonliving body is a new blocked facet, C-LIFE, on every nonliving creature (see §6). Until it is ruled, the existing zero-HP machinery still runs.
- **(d) Movement modes.**
  - *Mode table.* `MODES` records each authored mode, its speed and any authored medium. 32 creatures have one. The other 68 walk at `movement_m`.
  - *Checks.* The program fails closed if the first mode is not `movement_m`, or if any other speed is no longer stated in the prose. 35 C-MOVE clauses become the mapped family MODE.
  - *Declaring a mode.* A creature's `move` must declare `mode`, plus `medium` where the row restricts one: the badger burrows only in "loose soil". Characters may not declare a mode.
  - *Missing speeds fail closed.* A mode without an authored speed is refused. This covers flight-only and aquatic rows with no ground figure (giant bat, wraith, paper familiar, shark, world turtle and others).
  - *Persistence.* The creature's current mode persists on its sheet and sets the round allowance; sprint doubles it.
  - *Changing mode within a round.* The used share of the allowance is converted at the new speed, rounded up, so a change never grants movement. This is my reading, since the source states no transition cost.
  - *Unchanged.* Hampered half pace, restrained refusal, stride and slow behave as before.
  - *Still blocked.* Passage effects stay C-MOVE: rat-sized openings, wraith walls, the stone elemental in gravel, the thorn maw's root range and the frost elemental on ice.
- **(e) Shade elemental:** unchanged (C-STATE).
- **(f) C2 ability readings:** not approved. They are provisional interpretations awaiting the player (§6). My earlier note claiming the approval covered them was wrong, and DECISIONS.md is corrected.

**Tests:** `tests/test_m8_creatures.py`, 13 tests. Four are new or rewritten:
- `test_battle_movement_uses_the_authored_speed`: flight to ground conversion, a fail-closed ground mode, burrow medium, a refused character mode, and a changed row failing closed.
- `test_rewards_are_a_bounded_once_only_ceiling`: one resolution identity.
- `test_harvest_*`: a cross-harvester retry refused, a retry basis, spoilage, interrupted and resumed work, tools, and the full declaration.
- `test_nonliving_bodies_take_no_biological_recovery`: the wound class, Mend, rest and stabilization.

**Regression:** 334 tests OK on Python 3.12.3 and 3.13.18 (`python3.1x -B -m unittest discover -s tests -p 'test_*.py'`). `review/m8/gen_production.py --check` exits 0. The ledger was regenerated into a fresh, named directory (parent d75e644): 100 creatures tested.

## 4t. Batch C3a · on-hit riders, grapples and restraints

All 28 clauses in these three families are mapped: 7 RIDER, 14 GRAPPLE and 7 RESTRAIN. Every term is checked against the pinned prose: DC, dice, metres, rank, MP, escape terms, duration and target count. A changed row fails closed.

**Riders.** A rider fires only when the natural attack actually dealt HP damage to a living target.
- *Resisted riders.* The target resists with the authored attribute and DC. The skill is the resistance skill for that attribute (VIT Endurance, AGI Acrobatics, SPI Spiritual Attunement, STR Athletics). The check runs through the shared check bridge in the `resistance` context, so a resistance effect the target holds, such as Bless, applies when claimed in `rider_resistance` and is spent.
- *Refactor.* The C2 wight's fear now uses the same bridge, with `against: "fear"`.

| Creature | Rider |
|---|---|
| Snake | VIT DC12 or 1d4 poison at the start of the target's next turn |
| Giant centipede | VIT DC14 or 1d6 poison at the start of the target's next turn |
| Rime wolf | No resistance; −2 m movement until the wolf's next turn starts (the spell slow channel) |
| Ghoul | VIT DC15 or −2 m through the target's next turn |
| Carrion crawler | VIT DC15 or disadvantage on the next physically demanding check (`numbed`) |

- *Venom harm terms.* The attack must declare `rider_harm` for venom, before any RNG. The venom die is rolled when the target's turn starts. If the battle ends first, owed venom resolves at `end_battle`. Outside a battle, where there are no turns, it resolves at once.
- *Stacking.* Riders from the same creature type do not stack. They group by source, like spell sources, so two ghouls still take 2 m.

**Grapples.** These use the ordinary grapple maneuver: opposed STR + Athletics, outcome restrained, the normal escape.
- *Authored rank.* Where the row states a rank, that rank governs both the grab and the hold against escape: bear 3, crocodile 3, giant eagle 2, giant crab 3, mire lurker 3, reef kraken 4, drowned dead 2, mimic 3, thorn maw 3, weaver automaton 2. The giant frog states none and uses its sheet rank.
- *Reach and medium.* Authored reach: frog 5 m, mire lurker 3 m, thorn maw 3 m; otherwise 1 m. The crocodile grapples only when the DM declares "water". The frog's pull of up to 3 m is declared feasible and recorded.
- *Other creatures.* A creature without authored grapple terms uses the plain maneuver. The giant eagle's "movement while carrying" stays blocked (C-CARRY).

**Restraints.** These are `creature_ability` actions with a `targets` list. Each target resists separately with its own claims. A failure leaves the target restrained.

| Creature | Hold |
|---|---|
| Giant spider web | 5 m, AGI DC14, escape STR + Athletics DC14, no stated duration, so it lasts until escaped |
| Vinecat vines | 5 m, existing vines, VIT DC15, escape DC15, 4 MP, concentration up to 1 min |
| Verdant elemental roots | 5 m, existing roots, VIT DC16, escape DC16, 4 MP, concentration up to 1 min |
| Elder treant roots | Up to three targets within 10 m, existing roots, VIT DC22, escape DC22, 11 MP, concentration up to 1 min |
| Basilisk glare | 10 m, visible target, VIT DC17, until the end of the target's next turn, with no escape |

- *Concentration holds* use the existing effect-linked condition, so ending concentration or expiry ends every hold.
- *Holds without concentration* (web, glare) use a new condition cause, `creature`, which the audit validates against the source creature's program.
- *Escape* is an action: the authored attribute + skill against the authored DC.
- *Blocked.* The web's HP 4 DR 0 is recorded in the result, but destroying the web needs object state (C-OBJECT).

**Readings to confirm (§6).**
- "Until next turn start" (rime wolf) is the attacker's next turn. Read as the target's, it would never affect the target's movement.
- "Through next turn" (ghoul) and "until next turn end" (basilisk) are the target's next turn.
- VIT resistance uses Endurance, and so on by attribute.
- Venom outside a battle resolves at once, and owed venom resolves at the end of the battle.

**Tests:** `tests/test_m8_creatures.py::Riders` (3), `::Grapples` (1) and `::Holds` (2).

**Regression:** 340 tests OK on Python 3.12.3 and 3.13.18. `gen_production.py --check` exits 0. The ledger was regenerated into a fresh, named directory (parent 16a48b7).

## 4u. Batch C3b · defensive actions, recovery, sweeps, the volley and heals

All 17 clauses in these families are mapped. Each authored number is checked against the pinned prose, and a changed row fails closed.

**Defensive actions (DEFEND, 3 clauses).**
- *Ironback boar, `stone_hide`.* Once per encounter, an action and 4 MP give +2 DR until its next turn starts. The once-per-encounter use is recorded on the sheet and refreshes at `start_battle`.
- *Cinder tortoise, `shell`.* An action withdraws it: +3 DR, and movement, attacks and other abilities are refused. Its next `shell` action releases it.
  - The source states no duration, so the shell has no expiry and is held only within a battle. `end_battle` releases it, and the audit allows an expiry-less shell only on an active combatant.
- *Bronze guard, built-in shield.* It uses the `shield_block` reaction at the standard 2 SP, adding +2 to defense. "Directional" means the DM must declare `interceptable: true`. It needs no shield item.
- *How the DR applies.* The surge and shell DR is added to the creature's DR in `protect()`, for armor-eligible components only.

**Recovery (REGEN, 2 clauses).**
- *Cave troll.* At the start of each turn it regains 2 HP if it is alive, above 0 HP and took no fire damage since its previous turn. "Fire damage" means a fire component that dealt HP after mitigation. Recovery is capped by the recoverable ceiling, so vitality debt is never recovered, and it never starts from 0 HP.
- *Revenant.* "No regeneration from injuries" restates the ordinary rule and is now a NOTE.

**Sweeps (MULTI, 3 clauses).**
- *Marsh hydra:* two natural attacks on distinct adjacent targets, declared `adjacent`.
- *Reef kraken:* two natural attacks on distinct targets within 5 m.
- *Both:* one action and 4 SP, with each attack resolved through the shared attack path (reactions, DR, riders).

**Volley (VOLLEY, 2 clauses).** The manticore's spine volley is a natural attack profile (`profile: "volley"`):
- Archery, AGI, rank 4, 2d6 piercing, with no attribute damage;
- a hard 20 m limit and 3 SP added to the attack's cost;
- through the shared path, so dodge, parry, shields and ward reactions apply.

**Heals (HEAL, 5 clauses).** Each is a touch (0 m) heal of a living target within the recoverable ceiling, through the shared `restore()`:
- sunwing: willing target, 1d6 + SPI, 2 MP;
- phoenix: 4d6 + SPI, 11 MP;
- radiant elemental: 2d6 + SPI, 4 MP.

A dead target is refused ("no resurrection"), and a nonliving one is refused under R-M8-08 (c). The mercy serpent's poison suppression stays blocked (C-HEAL), because the engine has no poison state to suppress.

**Defect fixed (found while reading `damage()`):** a concentrating creature that took damage crashed the concentration check, which looked up the creature id as a spell. A creature's innate hold has no spell, so no current focus applies. The new test in `Holds` fails without the fix (verified by reverting the line).

**Tests:** `tests/test_m8_creatures.py::Actions` (4 tests).

**Regression:** 344 tests OK on Python 3.12.3 and 3.13.18. `gen_production.py --check` exits 0. The ledger was regenerated into a fresh, named directory (parent 665ea04).

## 4v. Batch C3c · scoped creature checks

11 of the 12 C-CHECK clauses are mapped; the night court stag's "magical resistance +2 vs fear" stays blocked (fear is not tagged on attacks against magical resistance).
- *Claiming a scope.* The DM claims a creature scope for a check (`creature_scope`), before RNG. The engine verifies three things: the creature has that scope, it covers this skill, and it covers this kind of check.
- *Rank scopes.* A stated rank stands in for a lower sheet rank and never lowers one. These are the fox, stag, elk, hound, giant elk, night owl and weaver automaton.
- *Bonus scopes.* A stated +N is added: the mule, orchid mantis, revenant and stone golem.
- *Forced movement.* "Against forced movement" (giant elk) and "to forced movement" (stone golem) apply to the defender's side of a shove.
- *Resistance claims.* The revenant's "+2 resistance against fear" applies only to a resistance check declared against fear. It also rides a creature-imposed resistance claim, such as the wight's fear, through the shared bridge.
- *Night owl.* "Stealth rank 4 in flight" needs flight, but the row authors no flight mode, so the scope is refused (fails closed). It is listed in [CREATURE-AUTHORING-REQUESTS.md](CREATURE-AUTHORING-REQUESTS.md).

**Creature clauses now:** 190 of 257 mapped (13 of them notes) and 67 blocked. ChatGPT counted 134 mapped at 16a48b7.

The 67 blocked clauses need state the engine does not have:
- concealment (14);
- object state (7);
- teleport (7);
- senses (8);
- areas (6);
- passage (6);
- charge (5);
- carriage (3);
- location (3);
- poison suppression (2), DM-adjudicated vulnerability (2) and one each of pack, reach, incorporeal state and fear-tagged resistance.

**Authoring requests:** [CREATURE-AUTHORING-REQUESTS.md](CREATURE-AUTHORING-REQUESTS.md) gives the exact pinned rows for:
- the modes without a speed;
- the night owl's flight;
- the shade elemental's state;
- the two attack-block conflicts;
- the nonliving categories for C-LIFE.

**Tests:** `tests/test_m8_creatures.py::Scopes` (2 tests).

**Regression:** 346 tests OK on Python 3.12.3 and 3.13.18. `gen_production.py --check` exits 0. The ledger was regenerated into a fresh, named directory (parent 491ae8e).

## 4w. Correction · pre-roll injury eligibility (ChatGPT host QA M8-01, report 8941bfa)

**Defect, confirmed.** An anatomically ineligible injury class (for example `hemorrhage` or `acute` against a skeleton) was checked only in `creatures.protect()`, which `damage()` calls after the attack roll. A forced miss committed; a forced hit consumed RNG calls and was then refused. ChatGPT's paired probe reproduces on the prior engine, and so does the new test below.

**Correction (rule compliance under the approved R-M8-08 (c), not a new rule).**
- `creatures.injury_eligible(db, target, terms)` holds the two authored checks: `no_bleeding` refuses `hemorrhage`; a `living: false` body refuses every class but `structural` and `catastrophic`.
- `encounter.harm_for(db, target, terms)` is shape validation (`harm_terms`) plus that check. Every entry point that declares harm now calls it before the action is consumed, any payment is made or any die is rolled:
  - physical `attack` and `trauma`, including a creature's natural attack and its venom `rider_harm`;
  - a creature's damaging `creature_ability`;
  - a sweep (`multi`): every head is checked before the action and SP are paid, so one lawful head cannot roll ahead of an ineligible one;
  - single-target damage `cast`, now validated before `consume_turn` (it was after);
  - area `cast`: every exposed creature, before payment.
- `validate_delayed` checks venom terms against the sheet that carries them, so restored delayed venom cannot hold an ineligible class.
- `protect()` keeps the same check as a backstop. HP damage, structural damage and every mitigation are unchanged.

**Tests** (`tests/test_m8_creatures.py`, class `PreRoll`). A test-only recording RNG forces face 1 and face 20 on identical requests. For each path above: the same refusal both times, zero RNG calls, revision unchanged and the watched sheets unchanged. Controls: a structural strike on a skeleton commits and consults the attack die on a miss and on a hit, and so does a hemorrhage strike on a living character. My own C2 wight test had relied on the defect (default `acute` on a nonliving target with a missing die); it now declares `structural`. With the engine changes stashed, `PreRoll` fails at the QA's first probe: a forced miss commits.

**Not tested, disclosed.** `decisive` writes its own injury (`acute` for stable/dying outcomes, `catastrophic` for dead) with no harm terms, so it is not this path; the nonliving outcome of `decisive` belongs to the R-M8-10 zero-HP state and will be validated there. `overload.harm` damages only the caster with fixed `acute` terms; casters are created characters, not creature sheets. I did not run a separate negative control per path on the prior engine: the test stops at the first path that fails.

## 4x. Batch M8C-1 · perk programs, shared trait resolver and perk tree

**Scope.** All 150 rows of `review/Caldris-Perks-v0.1.zip` (catalogue sha256 `d42238b4…`) now have a pinned program in `catalogue_map.PERKS`. Each row's digest is held in `PERK_PINS`; a changed row fails closed with "perk source revision needs mapping review". The shared machinery and the ancestry integration boundary are published in [M8C-SHARED-CONTRACT.md](M8C-SHARED-CONTRACT.md).

**Counts.**

| Status | Perks | Meaning |
|---|---|---|
| complete, purchasable | 41 | every facet executes |
| complete, locked | 2 | Living Index and Master Manipulator; each prerequisite (Archivist, Whisper Network) is partial |
| partial | 12 | some facets execute; not purchasable |
| pending | 74 | the consumer exists but is not wired yet: P-COMBAT 43, P-MAGIC 9, P-ONCE 10, P-CRAFT 6, P-MEDICINE 4, P-TRAVEL 3, P-PROGRESS 3, P-REST 2 (facet counts) |
| blocked | 21 | no native primitive: research, rituals, timed activities, preparation state, maneuvers, object state, stealth pace, grip, per-item load |

**Purchase rule (my reading, flag if you disagree).** A perk is purchasable only when nothing in it is pending or blocked. I did not sell partial perks: a point buying a fraction of an authored effect would misrepresent the perk. Partial and locked perks show their executable and missing facets in the perk tree.

**Executable facets.**
- *Maxima.* HP, SP, MP, carry, personal capacity, concentration slots, Fleetfoot's base battle allowance (before armor, load and hampered penalties), hourly MP regeneration, and extra rest HP. Rapid Recovery and Seasoned Body each round down separately, as each text says. The injury-resistance roll (Resilient) and the D05 maintenance roll (Steady Mind) are also covered. Raising a maximum never heals.
- *Check scopes.* `character_check` and creature resistance checks accept `trait_scopes`, in DM transactions only. `characters.trait_checks` verifies ownership, skill, attribute, context and `against`. Stacking: different sources add; authored "replaces", "not cumulative" and "highest applies" become `excludes` (highest applies); Weathered with Resilient is capped at +3; advantage grants are never additive.
- *Purchase and creation* share `perk_cost`, which enforces executability, prerequisite order, natural minima (effective stats never count), aptitude and point budget. Respec (D13) is unchanged; tested with a cascade quote and refund.
- *Player view.* `perk_tree` (optionally filtered by tree), with a text fallback. It shows learned, available or locked with reasons, cost, prerequisites, natural minima, aptitude, implementation status and missing facets. It is removed from the unsupported list.

**Readings to review.**
1. A scope whose text names no skill ("checks to identify which contact", "detect inconsistencies ... using an appropriate single skill") is `("any",)`, for one skill the DM chooses.
2. "Physical resistance" (Iron Constitution) is VIT, and the resistance context.
3. Surefooted and Steady March cover both active and resistance checks, because landing safely and extended travel can be either.
4. Steady Mind's +2 applies automatically to the D05 maintenance roll. A claimed scope covers other disruption checks.

**Historical controls updated.**
- The M3 test that no catalogue perk can be bought now asserts the refusal on a still-pending perk (Second Wind).
- The M7 view test now checks `perk_tree` renders, and that crafting queues stay unsupported.

**Tests.** `tests/test_m8_perks.py`, 17 tests:
- Coverage and pins, and fail-closed on a changed or borrowed row.
- Purchase controls: natural minimum (including a +3 effective modifier), prerequisite, pending and partial perks, aptitude, points, duplicate, and exact retry.
- Maxima and consumption.
- Scope verification, DM-only, stacking and exclusion.
- Rest rounding, regeneration, the Fleetfoot allowance, and the injury and D05 rolls.
- Triple Focus slots.
- Respec cascade and refund, tree and text.
- Creation and restore.
- A per-entry test that qualifies a fresh character through real advancement for each of the 41 purchasable perks, buys its prerequisite closure, and runs every facet with positive and negative controls.

**Not done in this tranche.** Combat, magic, once-per-use, crafting, medicine, travel and rest consumers (the P-codes above). The ancestry integration in contract §5, which waits for Codex's adapter per that contract. R-M8-09 is implemented in §4y–§4z, and R-M8-10 in §4aa.

## 4y. R-M8-09(g) · exact fractional movement across mode switches

**Rule (binding 09g).** A mode switch keeps the exact fraction of the round's movement budget already spent. Only the final legal metre count is rounded down. Before this change, each switch converted the remaining metres and rounded the used allowance up, so every switch could lose up to 1 m.

**Engine.**
- A combatant creature may carry `round_used` = `[num, den]`, the exact share of the round spent in earlier modes. `validate` requires integers ≥ 1 with num ≤ den, and a combatant row.
- On a switch, the share spent in the old mode (`moved / old budget`, which already includes the hampered, slow and stride terms) is added to `round_used`. In the new mode the creature may move `floor((1 − used) × new budget) − moved`.
- `round_used` clears at the next round start and at `end_battle`. It survives export and restore.
- Authored speeds, medium, sprint, hampered and restrained rules are unchanged. No transition cost is invented.

**Test.** `test_repeated_mode_switches_conserve_the_exact_round_share`. An eagle (flight 18 m, ground 4 m) flies 5 m, then walks 1 m. The recorded share is 5/18, and the restored archive carries the same value. Flying 9 m is refused. Flying 8 m is accepted (17/36 × 18 = 8.5, floored); the superseded round-up conversion would have left 4 m. A further metre of walking is refused, since 4/36 of 4 m is no legal metre. The share clears at the next round and at battle end.

## 4z. R-M8-09(a–f, h) · rider and venom lifetimes, confirmations

**09b (encounter-bound riders).** Wight dread, shade hindrance and carrion numbing have no timer. Each is spent by the next qualifying act, or ends when the encounter terminates.
- Expiry is NULL. The audit accepts these rows only while the encounter guard is active ("orphan encounter rider").
- Applying one with no declared encounter is refused before any RNG or payment ("declare the encounter first"). This covers the creature ability and the natural-attack paths.
- Termination: a plain `end_battle` ends the encounter and its unspent riders. `end_battle` with `encounter_continues: true` keeps the guard and the riders, so stopping and restarting combat cannot erase them. The `encounter` op with `active: false` ends the scene and its riders.
- *Correction (follow-up to 48dfee1).* `start_battle` used to clear once-per-encounter uses every time, so a continued encounter that was stopped and restarted refreshed them (the boar's surge, for example). They now clear only when an encounter begins from an inactive guard or terminates. A test covers continue → restart → refused, and terminate → new encounter → available.
- *Terminal cleanup boundary (R-M8-10).* When a body is destroyed, only its own self-effects, the holds it sources, its concentration and the venom it carries end. Its dread on another creature, and another combatant's slow on it, remain; a test covers both.
- *Limit, flagged.* The engine cannot know whether an encounter is truly continuous. It requires the DM's explicit declaration and records it in the receipt.

**09d (turn-bound riders).** These have no timer in battle:
- the rime wolf's slow, until the wolf's next turn start;
- the boar's DR surge, until its next turn start;
- ghoul chill and basilisk glare, through the target's next turn end.

Each row's expiry is an inert (resolved) scheduled anchor whose `due` is the application second, so world time never fires it. The audit requires a current combatant and a past second.
- A battle that ends before the boundary converts the anchor to a world boundary at application + 6 s, in the same way as 09(f). If that point has already passed, the rider ends at once.
- *Reading, flagged.* Outside any turn order, a turn-bound rider lasts one 6-second turn-equivalent from application, the 09(f) convention.

**09f (delayed venom).**
- In battle, venom still resolves at the start of the target's next turn. Each item now records its application second.
- Battle end, whatever the resolution (a truce cancels nothing):
  - venom whose six seconds have already passed settles at once, with real dice;
  - otherwise it waits on world time at application + 6 s, never restarted, as a visible blocking `venom/<id>` decision;
  - an in-battle item from an older archive, with no recorded application, settles at battle end as before.
- `answer` with `choice: "settle"` rolls it, and any other choice is refused. Outside combat, a bite schedules the same event six seconds after application.
- Venom on world time does not resolve at turn starts. A round transition that reaches its due time stops at the decision boundary, through the existing machinery.
- Validation: a world-time item needs its matching unresolved event, and every `venom/*` event needs a carrier ("orphan venom event").
- *Limit, flagged.* While a declared encounter holds world time, world-time venom waits until time can advance again.

**Confirmations, no behavior change.**
- 09a: the 11 source-explicit INT + rank formulas omit affinity, and each creature row stays pinned.
- 09c: astral colossus force blast remains single-target, 5d6 + SPI, 11 MP, 15 m.
- 09e: resistance pairs are VIT/Endurance, AGI/Acrobatics, SPI/Spiritual Attunement and STR/Athletics. A new test checks each pairing with distinct ranks and refuses a fifth attribute.
- 09h: harvest stays solo checks with finite opportunities, with no assistance system.

**Tests.**
- `Lifetimes`: encounter lifecycle, the continue/restart anti-reset, the scene end, the audit, and restore; exact wolf and glare/chill boundaries across a round; battle-end conversion when already due and when not yet due; the outside-battle turn-equivalent.
- The rewritten venom test: battle-to-world transfer, restore while waiting, a refused decline, settlement, a bystander already due, the outside-combat delay, and tamper checks for a missing event and an orphan event.
- `test_resistance_checks_pair_each_attribute_with_its_approved_skill`.
- The earlier dread, numbing and scope tests now declare their encounter.

## 4aa. R-M8-10 · typed nonliving zero-HP state

**Rule (binding R-M8-10).** At 0 HP, a nonliving body enters its typed terminal state at once:
- *Constructs* (10 rows) become an inert `wreck`.
- *Every other nonliving row* (elementals, undead, the astral colossus and the salt horror; 18 rows) is `destroyed`.

There is no dying countdown, stabilization, ordinary Mend, rest revival or regeneration. The shade elemental is authored living and keeps the biological window, as does every living creature.

**Engine.**
- Each creature program now carries `remains`: None for a living row, otherwise `wreck` or `destroyed` from the row's `category`. The C-LIFE blocker is retired.
- `set_life` intercepts every non-alive transition of a nonliving creature, so attack, trauma, decisive, cast, HP payment and any other path reach the same state. The transition:
  - records `life: "dead"` and `creature.remains`;
  - stops concentration and its own grapples (as before);
  - removes creature-caused holds it is the source of, and ends effects it holds on itself;
  - clears delayed venom it carries, together with that venom's world-time events;
  - never creates a survival deadline.
- A decisive outcome on a nonliving body records a structural (or catastrophic) wound, never a biological one.
- *Fail-closed restore.* A nonliving sheet must be `alive`, or `dead` with the matching `remains`. A dying, stable or untyped dead state from an earlier build is refused ("nonliving zero-HP state needs adjudication"), and is not silently converted. Remains on a living row, or of the wrong category, are invalid.
- *Harvest and rewards* keep their single identity. Harvest reads the terminal state as remains, within the finite ceiling, and the reward stays once-only.
- *No repair or reconstitution method is authored, so none exists.* Any future repair needs a separately authored, compatible method, and must not award XP again.

**Tests (`ZeroHP`, 3).**
- Attack (skeleton), trauma (stone golem), decisive stable (bronze guard: wreck, structural wound) and cast (flame elemental, astral colossus, salt horror) each reach the category state, with no survival row. The wolf and the shade elemental keep the dying window. The audit and restore pass.
- The weaver automaton's grapple ends when it is wrecked. Its voluntary action, Mend, stabilization and rest are all refused. Reward and harvest stay finite.
- Legacy and mistyped states fail closed.

## 4ab. Approved authoring A1–A5 · versioned creature amendments

**Mechanism.** `creatures.AMENDMENTS` holds reviewed revision-2 deltas over the exact pinned revision-1 rows, and `AMENDMENT_PINS` holds the sha256 of each resulting row text.
- `import_population` imports v1 unchanged, then adds the v2 records derived from the imported v1. Content stays immutable and the head moves to v2. `population_record` accepts revision 2 only against its pin.
- New spawns must use the head revision ("superseded creature revision"). A sheet already pinned to v1 keeps validating against v1, so historical saves and receipts are untouched.
- The original archives, `m6-pins.json` and the v1 records are unchanged. No file is added, so the portable layout and old readers are unchanged.
- An existing save imported before this change keeps v1 only: no migration is added, per the standing direction.

| ID | Row | v2 change (only these fields) | v2 pin |
|---|---|---|---|
| A1 | night_owl | prose gains "Flight 18 m" as its first clause; mode flight 18, no ground speed | `206ba0d7…` |
| A2 | paper_familiar | none needed: v1 is already flight 8 m only | v1 |
| A3 | world_turtle | "Aquatic" becomes "Amphibious: swim 12 m, ground 4 m" (ground 4 m is newly authored, not source-derived) | `b0a5350f…` |
| A3 | giant bat, thunderhawk, sunwing | not authored: approved only if needed, and no consumer needs a ground speed | v1 |
| A4 | shade_elemental | none; incorporeality stays blocked (C-STATE) | v1 |
| A5 | ember_hound, thunderhawk | attack block becomes physical: 1d8 piercing, 2 m, STR + Unarmed rank 3, 0 MP. The Flame/Storm ranged abilities are unchanged (10 m / 15 m, 2d6 + SPI, 4 MP, rank 3) | `b376d355…`, `9215a6e2…` |

**Tests.**
- `test_reviewed_amendments_keep_revision_one_and_change_only_their_fields` checks:
  - the field-level difference between v1 and v2 for each row;
  - superseded v1 spawns are refused, and v1 still parses with its original blocker;
  - A5 attack terms and an actual physical hit with no MP paid;
  - the unchanged magic;
  - the movement modes of the owl, turtle and familiar;
  - the non-authored winged ground speeds, and A4 still blocked;
  - a changed v2 row fails its pin, and the archive restores.
- The owl's "Stealth rank 4 in flight" scope now applies; before, it failed closed.

## 5. Next batches

1. **Done:** S2, S1b, S3, S4, S5, A1, R1, O1, P1, P2, P3, E1, and the QA tranches (see §4b–4p).
2. **Done:** the half-pace journey for hampered walkers.
3. **M8E creatures:** C1 sheets (§4q), C2 innate magic (§4r), R-M8-08 (§4s), C3a (§4t), C3b (§4u) and C3c (§4v) are done. From here, the families that need missing state stay blocked: concealment, teleport, area, senses, object state, carriage, charge, pack, reach, location and DM-adjudicated vulnerability.
4. **Perk and ancestry modifiers:** check modifiers are done for perks (§4x) and ancestries (M8.1). Still to do: engine-generated opposition paths that consult `trait_scopes` (`A-OPPOSITION`), the Steady Heart item-scope consumer (`E-HOOK-A`), and the five blocked ancestry traits.
5. **Anti-magic under R-M8-06** (now approved): counterspell, dispel tier reach, the pinned opposition basis (schema 9 or a side table) and the retry limit.
6. **Later:**
   - persistent and recurring areas;
   - object state (R-M8-03);
   - detection senses;
   - rituals;
   - administering consumables to another creature;
   - facility records (authoring by ChatGPT).

## 6. Rulings and open questions

Updated 2026-12-20 so that already-approved rulings are not requested again. DECISIONS.md is the authority; this section only indexes it.

**Ruled and binding** (implementation status in brackets):
- R-M8-01 to R-M8-05, spell rulings [§4b–§4p].
- R-M8-06, anti-magic [approved; not yet implemented, see §5].
- R-M8-07, sight, Pottery and shield STR [§4p].
- R-M8-08 (a)–(e) [§4s; the pre-roll anatomy correction is §4w].
- R-M8-09 (a)–(h) [§4y–§4z]:
  - (a) authored formula, entry by entry;
  - (b) encounter-bound riders;
  - (c) single-target force blast;
  - (d) exact turn boundaries;
  - (e) resistance pairs;
  - (f) venom conversion;
  - (g) exact fractional movement;
  - (h) no general harvest assistance.
- R-M8-10, the nonliving zero-HP state [§4aa].
- R-M8-11, mixed heritage [implemented in production M8.1].
- A1–A5, creature authoring [versioned amendments in progress; A4 stays blocked].

**Open: player decision requests.** These are recommendations only; ChatGPT holds the alternatives.
- **Q-M8-12, turn-bound non-venom riders outside an active turn order.**
  - *Current provisional reading, not approved.* The wolf slow, ghoul chill, basilisk glare and boar surge last one 6 s turn-equivalent from application when no turn order exists. A battle that ends before the boundary converts the same way.
  - *Alternatives.*
    - End at battle end.
    - Persist until the next turn-defined boundary, if a battle in the same encounter resumes.
    - Last for the scene, as in 09(b).
  - *Consequence.* Only conditions that matter outside a turn order are affected: glare's restraint, and nothing else in practice. In-battle source boundaries are unchanged under every alternative.
- **Q-M8D-01 to Q-M8D-03:** reservoir capacity and donor access, loss and removal, facility access and capacity. See NEXT_CLAUDE_M8_SHARED_INTEGRATION.md §4 and M8D-SHARED-CONTRACT.md.

**Implementation limits flagged for review (not new rules).**
- *Encounter continuity* is the DM's explicit `encounter_continues` declaration; the engine cannot detect it otherwise. A continued encounter refreshes nothing: neither riders nor once-per-encounter uses.
- *Venom on world time inside a declared encounter* waits until world time can advance, because the guard holds time.

**Deferred, not rulings.**
- Arcane Probe's opposed path, since nothing can yet be intentionally concealed.
- Sanctified Threshold and Consecrated Bastion, which need boundary state and creature tags.
- Sever Malediction and Unbinding, which need curse, possession and binding state.
- The workshop facility records, authored by ChatGPT. The fixed-station contract is in M8D-SHARED-CONTRACT.md.
