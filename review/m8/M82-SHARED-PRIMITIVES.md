# M8.3 shared primitives (unapproved candidate)

Assigned in `spec/NEXT_CLAUDE_M82_SHARED_PRIMITIVES.md` phase 2 (929ef84). Branch `m82-shared-primitives`, on top of
the production M8.2 baseline `90a73ec` ([M82-CONSOLIDATION.md](M82-CONSOLIDATION.md)). **Not approved, not
promoted.** Production stays M8.2. No campaign is started, and M8/M9/M10/M11 are not formally activated.

## Identity

| Item | Value |
|---|---|
| Candidate runtime | `0370e6545f52905b1488512938794abdc2e96f3b` |
| Build and schema | build `6.0-master-M8.3`, schema 10 |
| Fingerprint | `8511df49c886db06fe3124480e128664d1c7477d18b731b592886a78a2fb9332`, 47 members (M8.2 had 45; adds `engine/features.py` and `engine/m83-schema.sql`) ([runtime-identity.json](m83/evidence/runtime-identity.json)) |
| Full suites at the pin | 498 OK on Python 3.12.3 (0 warning lines) and 3.13.18 (48 `ResourceWarning` lines from test-harness connections) ([full-py312.txt](m83/evidence/full-py312.txt), [full-py313.txt](m83/evidence/full-py313.txt)) |
| Other checks | `gen_production.py --check` exits 0. Ledger and summary regenerated at the pin. |

## The primitive: bounded persistent features (R-M8-03)

There is one table, `feature` (schema 10). Each row has a stable engine-issued id, kind, origin, pinned source and
version, owner, place, subject, label, authored HP/DR, canonical terms and a revision. Each row has exactly one
lifetime anchor, and its foreign key cascades:

- **`hold`: a restraint that carries authored HP (R-M8-05).**
  - Covers Arcane Snare, Ice Prison and Stone Snare (the HP recorded on the effect row) and the giant spider's web
    (HP 4, DR 0).
  - Its id is the restraint condition's id. Escape, concentration loss, expiry, dismissal or dispelling deletes the
    condition, and the feature with it.
  - Destroying it ends the condition through the same native path (`stop_effect`, or the creature hold's removal).
- **`object`: a DM-introduced object.**
  - Kinds: container, mechanism, door, surface or workpiece, at one authored place, at most 64 per place.
  - HP and DR exist only where the DM authors them for that object. There is no generic object HP or destruction
    table.
- **`seal`: Arcane Seal on a closed container object.**
  - Anchored to its effect row, so it ends with expiry, dispelling or the container.

**`strike_feature` (a DM operation; players request it through the DM).** Everything below is validated before
payment or RNG:

- the feature, and that the striker is present at it;
- the hit basis: `automatic` with a stated basis, or a DC from 5 to 30 with its justification;
- the means:
  - a damage spell whose authored target is "one creature or object";
  - or a held melee weapon with its authored skill and attribute.

Damage is the authored dice, plus SPI or the attribute, with critical doubling of base dice only. It is then
mitigated under D08 against the feature's DR and penetration. At 0 HP the feature is destroyed.

**Persistence and safety:**
- **Audit:** each row must match its anchor, its pinned source program, its authored HP and DR, its owner, canonical
  terms, its revision and the place bound. Every HP-bearing restraint and every seal effect must have its feature.
- **Upgrade:** a verified schema 9 (M8.2) save upgrades on restore. Live holds receive features at full HP, which is
  exact: nothing could damage them before. An M8.0/M8.1 save chains 8→9→10, and a legacy migration ends at schema 10.
- **Player view** (in scoped context): label, kind and holder only. HP, DR and seal strength stay DM state.

## Mapped rows (digest-pinned) and exact coverage change

| Family | Before → after (regenerated ledger) |
|---|---|
| Spells | tested 59 → **64**, staged 253 → 248, ready 8 (unchanged). New: `arcane.arcane_seal`, `flame.warmth`, `verdance.animal_vigor`, `radiance.comfort`, `radiance.shared_mend` |
| Spell facets | "destroying the restraint by damage" unblocked on Arcane Snare, Ice Prison and Stone Snare. "Object targets" (B-NONLIVING) narrowed on 7 damage spells (force/fire/ice/stone dart, spark, force lance, glacial spear): a feature with authored HP is now struck; objects without authored durability stay on R-M8-03 |
| Creatures | 100 tested (unchanged). Giant spider "web HP4 DR0" clause mapped (C-OBJECT 5 → 3 with Siegebreaker) |
| Perks | complete 76 → **77**, blocked 25 → 24. Siegebreaker is executable on DM doors and surfaces but prerequisite-locked (Laborer's Strength pending), so 72 purchasable and 5 locked |
| Ancestry, enchantments, techniques | unchanged (1 tested, 4 partial, 5 blocked; 13 executable, 87 staged; 100 staged) |
| Blocked facet codes | R-M8-03 19 → 24 (7 relabelled from B-NONLIVING and narrowed, −3 restraints, +1 Warmth's object target), B-NONLIVING 9 → 2, C-OBJECT 5 → 3. Net −4 blocked facets |

**Per-row behaviour of the new mappings:**
- **Arcane Seal:** the DM declares an opening attempt on a present closed container, by force or by lockpicking. The
  strongest active seal raises that check's DC: +3, or +5 at Mastered; 8 h, or 24 h from Refined. A recast replaces
  the caster's own seal.
- **Warmth:** +2 to checks against ordinary cold exposure, active or resistance context.
- **Animal Vigor:** +2 to ordinary Endurance checks. The target must be a living creature sheet, never a character.
- **Comfort:** the pain-condition penalty on checks is reduced by 1 (2 from Refined), never below 0. Only the strongest
  relief counts, and a recast replaces.
- **Shared Mend:** the existing group restoration (one payment, then a separate die and SPI per named recipient).

## Interpretations to review

Each is the conservative reading. Alternatives are noted.

1. **Hit basis.** R-M8-03 says the DM declares bounded feasibility before RNG. A strike is therefore either
   automatic, or a declared DC 5–30 with its basis. No creature defence applies to an object.
2. **Unauthored restraint DR is 0.** Snare, Prison and Snare state only HP. The web's DR 0 is authored.
3. **Riders against features.** Perk and binding riders do not apply to features. Typed binding damage is refused.
   The weapon's intrinsic bonuses and penetration do apply.
   - **Siegebreaker** is the only exception, because it is authored for structures. It applies to doors and surfaces
     only: not containers, mechanisms or workpieces, and not restraints, which are magical barriers or a creature's
     web.
4. **Strikes still blocked**, each awaiting authored object terms:
   - ranged, thrown, reloading and unarmed strikes;
   - modified or Overcast spells;
   - concentration damage spells;
   - spells with a rider (Water Jet's push).
5. **Last-HP payment.** Strikes and seals never spend the caster's last HP. No sacrificial outcome is offered.
6. **Seal anchor.** The seal's effect row targets its caster, because the effect table has no object target. Dispelling
   that effect ends the seal.
7. **Hold place.** A hold's feature records its subject's place at creation. A strike requires the striker to be
   together with the held creature.

## Source questions (new)

- **Q-M83-01 · Glacial Spear against Ice Prison.**
  - Source: "armor penetration 2 against physical ice component only".
  - Reading (a): an Ice Prison feature is a physical ice component, so penetration 2 applies to it.
  - Reading (b): R-M8-02 left the component undefined, so it never applies.
  - **Recommend (b)** until a ruling defines ice components.
  - Affects `frost.glacial_spear` and `frost.ice_prison`. With DR 0 the difference is currently nil.
- **Q-M83-02 · Comfort and attack rolls.**
  - Source: "reduce pain-related check penalty by 1".
  - Reading (a): checks only (implemented).
  - Reading (b): also the pain penalty on attack rolls.
  - **Recommend (a)**, the literal reading.
  - Affects `radiance.comfort` and `umbra.phantom_pain`.
- **Q-M83-03 · Animal Vigor eligibility.**
  - Source: "one willing animal touched".
  - Reading (a): any living creature sheet (implemented). The DM confirms the authored target among the casting
    requirements.
  - Reading (b): only the wildlife and giant-fauna categories.
  - **Recommend (a)** with the DM confirmation. Constructs and characters are refused either way.
  - Affects `verdance.animal_vigor`.

## Audited and deferred (not padding)

- **Force Cage.** The HP is authored, but what the enclosure does to its occupant or contents is not ("hostile capture
  requires distinct spell"). A feature with no consequence would be inert. Needs a source answer.
- **Barriers** (Force Barrier, Ice Bastion, Stone Wall, Glacial Bastion). Their segment HP and DR are authored, but the
  mechanic that matters (blocking passage or sight) needs scene geometry.
- **Grouped effects beyond restoration** (The Unseen Procession, Air Passage). Ritual and travel-speed consumers do not
  exist yet. A grouped check modifier would reuse `_buff` once a group cast for modifiers is reviewed.
- **Senses** (Detect Magic and the environment senses). "Within 10 m" needs a DM-declared subject scope and a typed
  answer. Designed, not built, to keep this candidate to one new persistent shape.
- **No Q-M8-12 riders, C-codes or reservoirs** were touched. Thermal Shunt, the overcast ordering and bracing are
  unchanged.

## Evidence and kit

- [m83/KIT-START-HERE.md](m83/KIT-START-HERE.md) has the fixture, digest and receipt, an explicit database path and
  the requests.
- [reproduction.json](m83/evidence/reproduction.json), at `0370e65`, covers in order:
  - the upgrade of the frozen M8.2 fixture (built by the production reader `90a73ec`), creating both features exactly;
  - an out-of-bounds DC refused, with the revision and features unchanged;
  - a strike on the snare (12 → 8) and its exact retry, which is identical;
  - the web destroyed, releasing its target;
  - validate, export and a verified re-restore;
  - the M8.2 reader refusing the M8.3 archive (`incompatible version`, no slot created).
- `tests/test_m83_features.py` has 18 tests:
  - lifecycle: escape, concentration, expiry, destruction;
  - presence, DM-only routing, bounds, the player view and context;
  - the seal: DC, recast, expiry, and the container's destruction;
  - weapon terms, Siegebreaker and the ranged refusal;
  - the four spell mappings;
  - export, restore and exact retry;
  - seven tamper cases;
  - the M8.2 fixture upgrade, the schema-9 connect refusal and the CHECK bounds.
- **Regressions preserved.** These suites still pass unchanged apart from version pins: item, perk, travel, ancestry,
  #17, #18, limited use, QA-006/007 and creatures. Five existing tests changed only their build, schema or count
  pins: test_m5, test_m7, test_m82_limited_use, test_m81_perk_tranche and test_m8_perks.
