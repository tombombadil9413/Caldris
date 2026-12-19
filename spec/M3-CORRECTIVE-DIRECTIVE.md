# Caldris 6.0 — M3 critique and corrective directive

**Reviewed build:** `6.0-master-M3.1` (SQLite schema 3)  
**Disposition:** Conditional engineering acceptance; not release acceptance.  
**Current development:** M4 — Equipment and Professions may continue wherever unblocked.  
**Campaign state:** Inactive. No Sophia migration.  
**Authority:** Previously approved master specification and binding M2 rulings remain authoritative. Section 3 contains recommended new rulings, submitted for player authorization. If the player forwards this directive as authorization, record those rulings as binding; otherwise retain them as proposals. Do not silently resolve additional ambiguities.

## 1. Executive assessment

The independent M3 review reproduced all 56 packaged regression tests and verified restoration of the delivered checkpoint. The embedded master specification matched the original byte for byte. The previously approved M2 rulings D03, D13 and D14 and their associated semantic-validation corrections were verified within the tested scope.

Independent combat benchmarking with 10,000 unrelated characters and 10,000 scheduled events produced the following p95 committed-action times:

| Operation | Codex reported | Independent review | Target |
|---|---:|---:|---:|
| Standard attack | 4.315 ms | 2.572 ms | <200 ms |
| Learned healing spell | 3.859 ms | 3.252 ms | <200 ms |
| Offensive spell | 4.290 ms | 2.446 ms | <200 ms |

Cold CLI p95 was 967.18 ms (small fixture) and 756.33 ms (large fixture) independently; this includes process startup and should be distinguished from mechanical handler latency. The independent review did not separately reproduce the M3 foundation benchmark or migration of the original M2 checkpoint. The delivered M3 checkpoint did restore successfully. These are results of the preceding independent review, not new benchmark runs performed while drafting this directive.

The architecture is satisfactory within the measured paths. Do not redesign it or introduce global scans in pursuit of these fixes. The five defects below concern enforcement of existing rules across subsystem boundaries. They were reproduced on disposable development databases; the campaign was not activated.

Catalogue import status: 320/320 spells staged, 8/320 executable; 150/150 perks staged, six candidate numeric mappings, none available for purchase in M3. This is not equivalent to catalogue implementation or release readiness. Full integration remains M8 work unless a particular handler is required earlier.

## 2. Required defect corrections

Source locations below refer to the reviewed M3.1 snapshot; use the equivalent locations if M4 has already moved the code. Reproduce each failure before changing it and add a regression test that fails on the old implementation. Fix at the shared authoritative boundary rather than patching only the reported example.

### M3-01 — Major: world-clock bypass during combat

**Evidence:** `engine/kernel.py:116–118` routes the ordinary advance operation directly to the scheduler. `engine/encounter.py:366–395` separately handles encounter turn and round advancement. In the independent probe, a live encounter accepted a 3,600-second advance while remaining at round 1.

**Required fix:** All ordinary time advancement while an encounter is active must respect the encounter controller. Only legitimate encounter transitions and explicitly authorized exceptional DM operations may advance time, with recorded justification. Ordinary combat rounds consume six seconds. Preserve partial round advancement when the scheduler reaches an actual interrupt; do not duplicate elapsed time, skip due events, refresh turn budgets twice, or permit expiry/death checks to be bypassed. Ending an encounter must be a genuine adjudicated transition, not a workaround for the clock guard.

**Acceptance tests:**
- Reject a direct one-hour advance during battle without changes to clock, rounds, resources, pending events or revision.
- Complete a normal six-second round; refresh the correct budgets once.
- Interrupt a round on a due decision, resolve it, then complete only the remaining seconds.
- Resolve expiry and survival events at their actual due timestamps, including inside a round.
- Outside battle, retain efficient ordinary aggregate time advancement.

### M3-02 — Major: downtime permitted during combat

**Evidence:** `engine/encounter.py:556–571` awards mastery through timed spell practice and directly calls the world scheduler. A one-hour practice action succeeded and granted mastery during combat.

**Required fix:** Use a common encounter/downtime guard for timed training, study, research, rest, ordinary noncombat activity, crafting, production, repair, commercial downtime and reservoir transfers as relevant to the action. A defined combat action or reaction remains legal if it meets its own action/time/resource requirements. Do not prohibit legitimate instant awards or independent background events merely because the player is fighting. Ensure the guard executes before time, RNG, awards, reservations or payments are consumed.

**Acceptance tests:**
- During combat reject spell practice, study, ordinary rest and other implemented downtime paths; verify unchanged clock, XP, mastery, inventory and resources.
- Demonstrate that legal combat actions and their legitimate use-based advancement still work.
- After combat, the same eligible downtime operations work normally.
- Apply the guard to new M4 crafting/enchanting/repair handlers; verify interrupted work credits only actual work and does not double-consume inputs.

### M3-03 — Major: inconsistent life state passes validation

**Evidence:** `engine/characters.py:519–520` allows `alive` regardless of HP; `engine/encounter.py:645–664` checks survival linkage but not the reverse HP/life invariant. An actor with zero HP and life state `alive` passed comprehensive validation.

**Required fix:** Validate life state, actual HP, recoverable HP ceiling, survival deadline and incapacitation together. In the current four-state representation, `alive` requires positive HP; `stable`, `dying` and `dead` at zero HP follow their respective semantics. If implementing a distinct positive-HP incapacitation condition, keep it separate from these life-state meanings. A dying actor has exactly one valid unresolved survival deadline; non-dying actors must not retain an active survival deadline. True death is terminal and cannot be reversed by healing. All ordinary mutations, imports, checkpoint export, restore and migration must enforce the relevant invariants. Do not silently repair a corrupt checkpoint or reinterpret old records without an explicit migration rule.

**Acceptance tests:**
- Reject alive/0 HP; reject non-alive/positive HP in the current model.
- Reject orphan, duplicate, expired unresolved, or resolved-but-active survival deadlines.
- Accept legitimate stable, dying, and dead states; verify that safe healing transitions living patients correctly without reviving the dead.
- Exercise last-HP vitality casting and a recoverable ceiling of zero without creating an inconsistent state.
- Repeat malicious hash-consistent snapshot tests at restore and migration boundaries.

### M3-04 — Major: unrestricted removal of combat conditions

**Evidence:** `engine/encounter.py:509–516` requires a living requester, reason and matching target condition, but then deletes the condition without validating the source, authority, timing, range, cost or resolution. A third unrelated character removed another character's restrained condition for free.

**Required fix:** Store condition source, target, cause, applicable duration/expiry and permitted termination routes. Distinguish voluntary release by the grappler, escape attempt by the restrained actor, external assistance, applicable ability/dispel, automatic expiration, and explicit exceptional DM adjudication. Only permit an appropriate route and enforce its action/resource/check requirements. Generic free-text reasons are not sufficient authority. Do not allow arbitrary removal of a different source's condition. Remove conditions on source loss only when their definitions require it.

**Acceptance tests:**
- Reject the reproduced unrelated third-party free release; preserve state and resources.
- Permit authorized voluntary release; enforce a meaningful opposed escape and a defined assistance route.
- Verify timing, action expenditure and failed escape persistence; test multiple distinct condition sources.
- Verify expiry and source-dependent termination, including across save/restore.

### M3-05 — Moderate: public rolls missing from committed turn output

**Evidence:** `engine/encounter.py:402–404` writes actual roll records to the audit table but returns only the action result or concealed marker. Public attack and spell outcomes omitted the associated public dice.

**Required fix:** Return structured public dice alongside their committed action result: dice faces, relevant modifiers, threshold or opposed total if public, final total and outcome. Include damage/healing magnitude rolls and other consequential public rolls. Use the original recorded rolls, never re-roll for presentation. Preserve secrecy at roll/field level; a public action need not expose a concealed defense, secret DC, hidden modifier or concealed event. Maintain action IDs and deterministic replay/audit consistency. Do not require an extra retrieval for each ordinary attack.

**Acceptance tests:**
- Public attack, critical, opposed check, spell attack and healing return relevant public dice matching audit entries.
- Concealed checks and secret fields cannot leak through result, error, replay or player-facing summaries.
- Duplicate transaction submission returns the same committed result without consuming RNG or resources again.
- Benchmark payload/latency after adding public roll projection.

## 3. Recommended mechanical rulings for D01, D02, D04–D08

These resolve the seven open decision categories from `DECISIONS.md` within the approved framework. Record their authorization status and cite this directive in the decision register. If a ruling conflicts with an explicitly approved catalogue record, flag the conflict for the designer rather than silently rewriting the record.

### D01 — Binary outcomes and degree shifts

- Binary opposed checks use actual totals; ties favor the defender/status quo. Binary concentration and resistance checks succeed when total meets DC.
- Natural 1/20 shift degree and corresponding consequences, not binary success or failure. Standard attack natural 20 doubles base damage dice only on a successful hit; natural 1 is not an automatic miss.
- Learning and other explicitly degree-defined procedures retain their approved outcome tables.
- Test natural 20 one short of threshold, natural 1 exactly at threshold, opposed ties, and degree-defined learning.

### D02 — Injury, survival, and sacrificial casting

- A lethal reduction to 0 HP creates a survival deadline 18 seconds after the injury. Resolve at the actual due time; this is not a choice to live or die. Permit only genuine intervening actions that can affect survival.
- An additional damaging hit while dying shortens the remaining window by six seconds. If the shortened deadline is at or before the current time, resolve immediately.
- Catastrophic overkill is eligible for immediate death if excess damage beyond the HP available immediately before the hit reaches half the target's maximum HP. This is eligibility, not mandatory death from every such hit; the established exceptional-damage classification and circumstances govern. Record the declaration before RNG; don't change it after seeing the roll.
- Feasible nonlethal incapacitation is stable at 0 HP. Last-HP vitality casting completes and leaves the caster stable/incapacitated unless an independent lethal condition exists. Existing binding D03 (2 HP per missing MP, recoverable ceiling, eight safe hours) remains in force.
- Track separate injuries, including separate anatomical injuries of the same category. Record severity/type, location, immediate threat and structural consequences where appropriate. Reassessment/bleed timing is per injury or authored rule; do not invent a universal bleeding meter.
- Mend inherently stabilizes a living dying target, treats acute injury/hemorrhage and heals within the recoverable ceiling. Structural injuries may remain until appropriate treatment. True death is irreversible.
- Test exact death deadline, successive damage, nonlethal incapacitation, overkill threshold just below/at, separate fractures, last-HP casting and interaction with healing/recovery. Flag any unresolved simultaneous-injury or authored bleed details separately.

### D04 — MP cost, modification, and Overcast

For a paid spell: start with listed base mana cost; add functional modification surcharge; apply eligible affinity, mastery, perk and focus discounts; multiply by approved Overcast intensity (1, 1.5, 2, 3); round upward once. Maintain paid-spell minimum and free minor baseline. The previous review's example treated the discounted paid cost as at least 1 before Overcast; implement that interpretation (and final minimum 1). Do not apply affinity repeatedly to hybrids; it applies once only when all required currents match. Explicit discount eligibility and stacking come from source records. Use exact intermediate arithmetic.

Formula for the reviewed interpretation: `ceil(max(1, adjusted_paid_cost) * overcast_multiplier)`, with `adjusted_paid_cost = listed_cost + applicable_surcharges - applicable_discounts` for flat discounts. Any percent-discount ordering/interaction not yet defined by a source remains a decision, not an implicit new rule.

- Quote cost, eligible payment sources, effect changes and relevant risk before committing/RNG. Voluntary potency reduction does not reduce price unless explicitly authorized.
- Failed functional modification consumes the quoted cost by default; an explicit research/preparation rule may specify otherwise. A rejected invalid request consumes nothing.
- Extreme Overcast requires a control check only when the spell or circumstances justify it, declared before rolling. No universal random backlash. Spell-specific scaling, target distribution and magnitude remain authoritative.
- Test ordinary affinity cost, discounted Tier I Overcast, modified spell surcharge, partial vs complete hybrid affinity, free minor technique, failed modification payment, and insufficient resources with/without authorized vitality casting.

### D05 — Concentration and anti-magic

- For each maintained effect, independently resolve concentration after a damaging event using d20 + SPI + Concentration vs `max(10, floor(final_damage/2))`. Failure ends that associated effect. A successful effect survives even if another fails.
- Normal capacity is one effect; approved perks may raise it. Player chooses which effects to dismiss on replacement. No ordinary mana regeneration while any concentration effect remains.
- Counterspell interrupts a cast, dispel removes an eligible existing effect, suppression temporarily disables an effect without inherently ending it. Specify eligibility, cost, timing, duration and contest in each appropriate handler/catalogue entry; no invented global formula. Resolve suppressed duration/expiry according to entry and clock; suppression is not a free extension of duration.
- Test mixed success with multiple concentration effects, replacement, final-effect termination restoring regeneration eligibility, expiry and save/restore. Preserve distinct public/hidden roll treatment.

### D06 — Learning, research and hybrid advancement

- Exceptional successful learning awards 3 additional current SXP; extraordinary successful learning awards 5; ordinary success awards no additional current SXP under this bonus rule. Preserve ordinary earned study/practice awards where already applicable. Do not duplicate an award when settling pending records.
- Divide a hybrid current SXP award equally among its participating currents, preserving exact fractional credit. Do not multiply total SXP by current count. Use the existing exact-progress representation or a lossless extension if necessary.
- Individual spell mastery remains separate and follows its normal qualifying awards and 0/20/60 thresholds. Preserve learning vs practical-use distinction; do not grant mastery just for learning unless expressly specified.
- Preserve accumulated study, approved extra-work consequences, research stages, time and eligibility; declare experimental costs and resolution before RNG. No arbitrary loss of prior progress.
- Test all bonus outcomes, exact hybrid splits, deferred-award settlement idempotency, interrupted study and research registration.

### D07 — Combat action timing

- Heavy adds one die of the weapon's base damage size (2d6 becomes 3d6 before critical handling). Preserve approved attack penalty and SP cost, and double the appropriate base dice on a successful critical; never double flat damage modifiers.
- Defensive reactions declared before incoming attack RNG, using the eligible reaction budget. Reactions refresh at the start of each combat round. Preserve existing parry/dodge/shield rules.
- Offhand suppresses positive attribute damage modifiers but retains negative modifiers. Sprint consumes the action and doubles movement allowance at the approved SP cost. No universal opportunity attack for traversing enemy reach; an appropriate ability or established circumstance may permit one.
- Exact shield-technique timings, reload and any remaining weapon-specific ambiguities must follow approved records or be raised separately. Do not import unapproved D&D bonus-action/reach mechanics.
- Test multi-die Heavy and criticals, reaction declaration order, round reset, offhand at negative/positive attributes, movement interruption and sprint.

### D08 — Damage mitigation and Armor Handling

- Calculate raw typed damage; apply applicable penetration; subtract applicable DR; apply susceptibility; apply final HP loss and evaluate injury.
- Immunity takes precedence. Matching resistance and vulnerability cancel; identical resistances do not stack. Apply approved resistance/vulnerability rounding (floor final component) and never produce negative damage.
- Shared armor DR is applied once per damage event, distributed proportionally across eligible typed components rather than subtracting the full DR independently from each. Use a deterministic integer allocation preserving the total DR actually applied; propose and document remainder/tie handling for review if not already defined. Avoid wasting DR on ineligible damage types or producing negative components. Do not change the approved ordering to fit an existing handler.
- Armor Handling proficiency applies once alongside the underlying skill on an armor-impaired check. Distinct cumulative rank benefits remain; don't sum the rank bonuses themselves. Preserve the approved armor/shield rules and flag outstanding shield-training details.
- Test mixed damage, penetration, immunity/resistance/vulnerability, rounding, zero damage, injury threshold after mitigation, and cumulative Armor Handling benefits. Cross-reference M4 equipment and material rules.

## 4. Deferred capabilities and M4 coordination

M3 is a foundational milestone, not full implementation. Maintain an explicit coverage/status register and assign a target milestone to each item below. Do not label an entry executable solely because its descriptive text was imported.

| Outstanding work | Required coordination |
|---|---|
| Area geometry, multi-target and recurring exposure | Combat/spell handlers, later geography; catalogue integration M8 |
| Reaction spellcasting and trigger windows | Combat action controller and spell-specific eligibility |
| Counterspell, dispel, suppression | D05; spell-specific definitions and handlers |
| Collaborative rituals | Participant authorization, payment, duration, interruption |
| Nonliving targets, object manipulation, detection | M4 object/equipment identities; spell handlers |
| Mixed damage | D08; M4 equipment/armor and attack source integration |
| Individual anatomical injuries and survival automation | D02; core combat state correction |
| Full spell and perk mappings | M8; stage unmapped records and refuse execution/purchase until supported |
| Focus reservoirs, enchanting, consumables, durability and capacity | M4; D03, D09–D11 and authored records |

**M4 integration constraints:** Retain separate personal Arcane Capacity, item capacity, personal MP and stored charge accounting. Intrinsic weapon effects do not count against personal Arcane Capacity; continuous wearer-altering effects follow the approved explanation recorded under D09. Preserve all approved equipment/crafting formulas and transactions. Do not activate an unapproved numerical interpretation for D09–D12; report remaining decisions with options and concrete examples. Apply the shared encounter guard to newly introduced timed actions. Ensure authoritative item properties replace provisional DM-supplied equipment facts where available, without removing legitimate declared contextual adjudication. Do not permit infinite recharge, healing, production, reward or resource loops.

The designer has authored the 100-entry DM enchantment draft separately; it is not assumed to be present in the M3 package. Request the package if needed for M4 schema design. All new authored records remain subject to structural validation, effect mapping and balance testing. Protect discovery secrecy in player-facing projections; do not expose raw catalogue content or quest secrets.

## 5. Completion and acceptance requirements

Proceed with unblocked M4 work. Implement the five corrections in a focused patch or documented M4 sub-milestone before presenting the next review gate. The corrections should not require a restart or migration of the retired campaign. Maintain existing development history and stable IDs. No force-push or publication dependency is implied by this directive.

At the next gate deliver:

1. Updated source/build identifier and change log mapping each M3 defect to its fix and regression test. Mark each fixed/reproduced/deferred item accurately.
2. Updated `DECISIONS.md` recording authorized D01–D08 interpretations and unresolved decisions; no silent rule changes.
3. Complete regression suite results, including the existing 56 tests (or explicit superseding test mapping) and new boundary/adversarial cases. Report exact failures and environmental limitations, not just a pass count.
4. Copy migration and clean restore verification from M3 to the new build, including malformed snapshots, persistent state, exact XP/mastery, deadlines, condition provenance and action idempotency as applicable.
5. Small/large database benchmarks for affected paths, with 10,000 unrelated actors/events, sample counts, p95 latency, query plans and confirmation that unrelated rows remain untouched. Preserve the 200 ms combat/spell target and the 1–2 call gameplay objective; report CLI/process and end-to-end latency separately.
6. Updated catalogue integration ledger (imported vs executable vs staged vs tested) and deferred-capability matrix with target milestone, rationale and dependencies.
7. An inactive, restorable review checkpoint and integrity manifest. No campaign activation, no player character creation and no world generation as part of this engineering review.

**Gate decision:** M3 conditionally accepted as a foundation. No gameplay release approval. M4 may continue in parallel with these corrections. Do not downgrade requirements simply because current fixture tests pass. Escalate new material rule contradictions to the player/design lead while continuing unblocked work.
