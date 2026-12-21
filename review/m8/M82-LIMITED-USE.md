# M8.2 · limited-use lifecycle and native perk consumers

This is an unapproved candidate for ChatGPT's review. It is not merged, not self-approved, and starts no campaign.

**Corrected by [M82-MIGRATION-FIX.md](M82-MIGRATION-FIX.md) (issue #18):** the runtime is now `e7ab3f8`, fingerprint `304b1fb6…`. An inherited encounter's incomplete defeat history now ends at its genuine close. The pins below are the original candidate's.

## Heads

| | Branch / commit | Build · schema | Runtime fingerprint |
|---|---|---|---|
| **Approved production** | `m8-catalogues` at `786b15d` (runtime `994719b`) | 6.0-master-M8.1 · 8 | `8c492e2c…` · 43 members |
| **M8.2 candidate (unapproved)** | `m82-limited-use`: runtime `61786cf`, followed by the docs/evidence commit | 6.0-master-M8.2 · 9 | `26a3cca4e899ae60db534c54386dda5904f586e9b12adb0d2ecd0791384306e3` · 45 members |

The two new layout members are `engine/limited.py` and `engine/m82-schema.sql`.

## 1. Lifecycle

**One record.** Each spent use is one row of `perk_use`. Its key is the actor, the pinned perk id and version, the perk's authored scope and that scope's native identity. Foreign keys bind the actor and the perk; a non-perk row is refused. The scope is derived from the mapped effect key (`catalogue_map.USE_SCOPES`, one per perk). A caller never supplies it.

| Scope | Native identity | Advances when | Rows deleted when |
|---|---|---|---|
| turn | `B<battle>:R<round>:T<position>` | `end_turn` | the battle ends |
| round | `B<battle>:R<round>` | the round boundary | the battle ends |
| encounter | `E<n>` | the encounter guard rises from 0 to 1 (the `encounter` op, or `start_battle` when none is active) | the encounter ends (`encounter` false, or `end_battle` without `encounter_continues`) |
| rest | `C<n>`: the actor's completed safe 8-hour blocks (the native rest `blocks`) | a safe rest completes a block | the next block completes |

**What does not reset a use.** None of these resets anything:

- restarting a battle inside a continuing encounter;
- re-declaring an active encounter;
- respec followed by rebuying the perk;
- equipment swaps;
- export and restore;
- an exact retry, which replays its receipt from `transaction_log`;
- a rejected batch, which rolls back;
- pausing.

No universal day or timer exists. Rows are deleted only once their scope cannot recur, so the audit admits only rows of a live scope.

**Atomicity.** Validation, RNG, the debit, the use row, the effect and the receipt share the kernel's single `BEGIN IMMEDIATE` transaction. A refusal leaves the actor documents, the uses and the revision unchanged; this is tested.

**Audit** (`limited.audit`, run by `portable.validate` from schema 9). It refuses:

- a missing or duplicate scope identity;
- an active encounter or battle without one;
- an incomplete defeat-history flag outside its encounter;
- a use outside its authored scope;
- a use outside the current encounter, battle or rest cycle;
- a future round, turn or revision;
- a non-canonical identifier such as `R01`;
- a defeat outside the current encounter.

Foreign keys refuse an unknown actor or perk, or a non-perk row.

**Defeat history.** The `defeat` table records each creature taken from alive to 0 HP inside the current encounter, whatever the cause. It is native event history, not a perk use. Relentless Assault reads it.

## 2. Consumers (all on native triggers)

| Perk | Trigger and state | Scope |
|---|---|---|
| Second Wind | The `use_perk` op inside an encounter. Takes the action in battle (`consume_turn`), needs consciousness, recovers up to 4 SP within the maximum. | encounter |
| Hold the Line | The target declares `hold_the_line: true` before the roll, on a shove or a grapple that declares `pull_m`. Costs 1 SP and the reaction; the defender's opposed roll gets advantage (a second d20, keep the higher). Spell displacement has no target resistance roll; no creature ability knocks prone. | reaction |
| Immovable | Its +2 is already live. It now also makes Hold the Line cost 0 SP; the reaction is still spent. | — |
| Refuse Death | Automatic in `set_life`: the first dying window from `lethal_damage`, after a ward has declined to stabilize, is 18 + 12 s. It needs an active encounter and an actor that was alive. Later damage keeps D02's −6 s. Decisive or instant death and stabilization are untouched. | encounter |
| Indomitable | `indomitable: true` in the target's harm terms, declared before the event's dice. Spent only if the injury check is made and fails; the reroll uses the same terms. | encounter |
| Relentless Assault | `relentless: {"reason": …}` on a melee attack. This is DM-only (`kernel.relentless_claim`): the DM rules the target a hostile, meaningful, non-staged threat. Checked natively before RNG: managed battle; combatant target alive above 0 HP; not `defenseless`; not already defeated this encounter; complete defeat history. Spent only when this attack reduces the target to 0 HP; recovers up to 3 SP. | round |
| Opportunist | Automatic: a weapon hit (finesse or ranged) with net advantage on the roll. Adds 1d6 as its own roll before DR, never doubled. | round |
| Quick Draw | A weapon or focus moved between hand and carried, once the round's native free draw is spent. With that draw it completes one switch; never packed items or armor. | turn |
| Unflagging | Automatic on the first paid physical maneuver of the turn costing ≥2 SP after discounts and surcharge (heavy or called attacks, `maneuver`): −1 SP, minimum 1. Reactions and magic are excluded. | turn |
| Mana Nexus | The `meditate` op: 600 s, outside any encounter, no concentration, Kindled. Terminal and a downtime op. Interrupted meditation restores nothing and spends nothing. Restores up to 8 spent personal MP. | rest |

Quick Draw unlocks Precision Strike and Dual Weapon Expert, and through Precision Strike, Opportunist. Hold the Line unlocks Immovable. Natural minima, PP costs, aptitude and the dependency graph are unchanged. Respec cascades are tested.

The `limited_uses` field appears on the viewer's own sheet only, with each use available, spent or out of scope. It shows no scope ids and no other actor's uses. The DM protocol (`dm/PROTOCOL.md` §4) documents the declarations.

## 3. Delta

**Perks (ledger):**

| Status | M8.1 | M8.2 |
|---|---|---|
| tested | 60 | 72 |
| locked | 6 | 4 |
| partial | 13 | 11 |
| pending | 50 | 38 |
| blocked | 21 | 25 |

Complete perks: 66 → 76. P-ONCE pending 11 → 0; P-COMBAT pending 28 → 24.

**Newly complete and purchasable (12):** second_wind, hold_the_line, immovable, refuse_death, indomitable, relentless_assault, quick_draw, unflagging, opportunist, mana_nexus, plus the unlocked precision_strike and dual_weapon_expert.

**Still locked (4):** living_index, master_manipulator, trailblazer, master_artisan.

**Newly blocked (4 perks plus 1 facet):** second_offer, legendary_presence, rally, sanctified_endurance, and Acrobatic Recovery's stand facet. Acrobatic Recovery stays partial: its +2 against prone is live.

**Out of this cohort:** the other 24 P-COMBAT facets.

## 4. Source questions (blocked; not ruled)

| Code | Perk(s) | Native gap | Alternatives | Recommendation |
|---|---|---|---|---|
| C-NEGOTIATION | Second Offer, Legendary Presence | No native negotiation or social-encounter identity | (A) A DM-opened native negotiation record with an engine-issued id, closed by a ruling; a materially distinct negotiation means a new record, and renaming cannot reset it. (B) Scope to the encounter guard. (C) Stay blocked. | **A** as a later tranche. B conflates scenes with negotiations. |
| C-FEAR | Rally | Native fear (dread) is a 6 s, next-attack rider. No ongoing fear permits a new resistance check. | (A) Treat dread from a resisted fear ability as ongoing and retry against the originating DC. (B) Wait for authored ongoing fear. | **B**. A retry against a one-round rider is nearly empty, and A would invent a retry. |
| C-ONGOING | Sanctified Endurance | Which resistance checks are "to an ongoing supernatural effect" is not established. | (A) Failed resistance to a creature's resisted magical ability with a lasting rider. (B) Escape checks against a maintained supernatural hold (R-M8-05 spell escape, creature holds). (C) Both. | **B**. Only there is the effect unambiguously already ongoing; under A, the check resists its application. |
| C-PRONE | Acrobatic Recovery (stand facet) | Native standing (release route `recover`) costs the action, not movement. | (A) Rule that the perk waives the action once per turn. (B) Add a movement cost for standing, then waive it. (C) Stay blocked. | **C**, unless the player rules on standing. A and B both change a rule. |

## 5. Interpretations to review

These are within existing rules; none is a blanket ruling.

1. **Pre-declared reactives.** Indomitable and Hold the Line are declared before the dice, as reaction spells are under D07. A declaration whose use or reaction is unavailable is refused.
2. **Conditional vs reactive.** Perks typed conditional apply automatically (Refuse Death, Opportunist, Relentless once claimed). Reactive perks need a declaration.
3. **Relentless threat ruling.** Whether the target is a meaningful threat is a DM ruling, flagged `adjudicate`. Every checkable condition is native. Unarmed attacks count as melee. A creature first defeated by anyone in the encounter never qualifies again.
4. **No battle, no turn or round.** Opportunist, Unflagging, Quick Draw and Relentless do nothing outside a managed battle (fail closed).
5. **Second Wind at full SP.** It is allowed and recovers 0; the source does not forbid it.
6. **Refuse Death, initial window only.** It applies only when a living actor first drops. Re-dropping from stable does not trigger it.

## 6. Migration and readers

**Schema 8 to 9.** `limited.upgrade` runs at restore for every fingerprinted schema-8 build (M7.0–M8.1); M8.0 runs the #17 `upgrade_m80` first. It runs after the exact older layout validates, and again inside `migrate-m4…m61`.

- No limited-use perk was executable before M8.2, so the use history is established as empty.
- An encounter active in the old save gets identity 1, and an active battle gets battle identity 1.
- That encounter is marked `defeats=0`, so Relentless Assault refuses inside it ("defeat history predates M8.2"). Its genuine close (`end_encounter`) leaves complete neutral history, which is the #18 fix at `e7ab3f8`. The next encounter is complete.
- A battle outside an encounter is refused.
- The M6.1 legacy path is unchanged apart from now ending at schema 9.

**Readers.**

- **Direct file opens.** A raw schema-8 `state.sqlite` opened directly with `--db` is refused (`incompatible foundation database`). The supported transfer is the archive.
- **Old reader.** The M8.1 reader bundled in the perk kit (`994719b`) explicitly refuses the M8.2 archive (`incompatible version`) and the schema 9 file (`incompatible foundation database`). The kit's `SOURCE.json` records both.

**Existing restrictions.** The #17 controls, frozen M8.0 seed, M7.x checkpoints, ancestry, Steady Heart, Deflection, Ward, QA-006/007, purchase/respec and travel suites all pass unchanged.

## 7. Evidence (`review/m8/limited-use/evidence/`)

**Full suites at `61786cf`, clean checkout.** 477 tests OK on 3.12.3 (0 warnings) and 3.13.18. On 3.13 there are 52 `ResourceWarning` lines from unclosed test-harness connections at GC; the M8.1 full run had 44. The logs are `full-py312.txt` and `full-py313.txt`.

**Focused tests.** `tests/test_m82_limited_use.py` has 22 tests. They cover:

- each consumer, positive and negative;
- first use, second refusal, correct reset, and no reset from an unrelated scope;
- continued battle versus a new encounter;
- adjacent turns and rounds;
- mid-scope save, restore and replay;
- rollback and conflicting retry;
- respec and rebuy;
- wrong actor, trigger or perk;
- costs and the prerequisite cascade;
- view secrecy;
- tamper;
- the schema-8 upgrade;
- the frozen M8.1 perk-kit seed restoring and continuing.

Consumer tests place held perks with the native validator (fixture placement). `Acquisition` uses `buy_perk` only.

**Kit.** `Caldris-M82-Limited-Use.zip`, SHA-256 `56c18e37103d6f305aad556cbd82d7d6260952fa17cdc649d6a93b07c8e5028b`. It is built from the M8.1 perk-kit seed (`28d1ae7a…`) with explicit `--db` and no new world. It verifies unattended on 3.12 and 3.13 (`kit-py312.json`, `kit-py313.json`):

- refusal outside an encounter;
- one Second Wind;
- refusal of a second use;
- sheet state;
- export, verified restore and exact receipt replay;
- refusal after restore;
- a new encounter.

**Ledger.** `ledger.json` and `summary.json` are regenerated (parent `61786cf`), and `gen_production --check` passes.

**Not done.** No artifact-transfer workflow is available beyond committed files. CI is unchanged. Q-M8D-01–03, Q-M8-12 and Thermal Shunt are untouched. There is no formal M8/M9/M10/M11 activity.
