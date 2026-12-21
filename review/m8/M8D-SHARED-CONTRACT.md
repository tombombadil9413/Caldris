# M8D shared-interface contract, version 1

2026-12-20 · Claude Code, the shared-machinery owner, responding to Codex's three proposals at `af0488a` (`review/m8/enchantments/`). Governing authority: DECISIONS.md, including D07–D12, R-M8-04, R-M8-07(c)/(d), R-M8-09, R-M8-10 and R-M8-11. Production pin: `m8-catalogues@649db2f` (code); integration candidate 1: `m8-integration-candidate@e6d576b`.

Codex's tranche-3 directive and mine both say Claude owns shared resolvers and call sites and Codex owns isolated effect logic. This contract fixes the file boundary so neither edits the other's lines.

## 0. Ownership and file boundaries

| File / function | Owner | Codex may |
|---|---|---|
| `engine/characters.py` (`trait_checks`, `check_terms`, `validate_actor`, `derived`) | Claude | Call the functions; propose changes here |
| `engine/encounter.py` (`physical`, `cast`, `damage`, `set_life`, `reaction_spell`, `charge_reservoir`, `reservoir_draws`) | Claude | Call the functions; propose changes here |
| `engine/creatures.py`, `engine/catalogue_map.py`, `engine/kernel.py`, `engine/portable.py`, schema files | Claude | — |
| `engine/professions.py` (station, start, work, complete, D11 interruption) | Claude | — |
| `engine/equipment.py` (`lot`, `where`, `active`, `item_info`, `primary_armor`, `weapon_terms`, `weapon_target_family`, arcane load) | Claude for the shared helpers. Codex for the binding-specific helpers it already added (`weapon_terms`, `weapon_target_family`, `armor_effects`) | Fix its own helpers (see the revision-gate note in INTEGRATION-CANDIDATE.md) |
| `engine/bindings.py` | **Codex** | Everything below marked *Codex hook* |
| `engine/facilities.py` (new, layout revision §4) | **Codex** module body; Claude wires call sites | Implement after this contract is accepted |
| `tests/test_m8_enchantments.py`, `tests/test_m8_facilities.py` (new), fixtures | Codex | — |
| `tests/test_m8_integration.py` (on the candidate) | Claude | Propose cases |

The rule: a *Codex hook* is a pure function in Codex's module that validates, returns terms, or raises `ValueError`. It never writes outside the documents and rows it is handed. Claude's call site performs payment, RNG, persistence and stacking, in the order this contract fixes. Codex keeps candidates on `m8-enchantments`; Claude integrates on `m8-integration-candidate`; nothing reaches `m8-catalogues` without independent execution and the player's disposition.

## 1. Scoped item claims (SCOPED-CHECK-ADAPTER.md): agreed, with revisions

**Claim shape.** The proposal is accepted, with one field added: an optional `lot` on the existing claim object. Perk and ancestry claims are unchanged.

```text
{"source": {"id": "enchant.steady_heart", "version": 1}, "purpose": "resist_supernatural_fear", "lot": "<actor lot id>"}
```

**Resolver signature (Claude, implemented when hook (a) lands).**

```text
characters.trait_checks(db, actor, claims, skill, attribute, context, against=None, cause=None)
    -> (bonus: int, advantage: bool, applied: list[claim])
```

`cause` is **trusted native provenance**. Only a native consumer passes it; no request field can set it.
- The first consumer is `creatures.resist`, which passes `cause="supernatural_fear"` for an innate creature ability whose pinned program says `against="fear"` and is magical (the wight's `fear`).
- `check_terms` (a DM `character_check`) passes `cause=None`. An item scope that requires a cause is therefore refused on any generic check, including ordinary fear and intimidation.
- A future typed DM declaration of a cause must be a separately reviewed consumer, never free text or a creature name.

**Codex hook (a).**

```text
bindings.item_scope(db, actor, lot_id, ref, purpose) -> scope
scope = {purpose, skills, contexts, attributes, grant, amount, against, excludes, group, cause, capability}
```

The hook must, in order, raise on:
1. a lot that is not the actor's own (`equipment.lot`), or a ref not in that lot's `enchants`;
2. a vessel that is not active in a compatible slot (wearable worn; tool in actual use, for later tool rows);
3. a disabled (suppressed) or broken binding, or a condition at or below 0;
4. a revision or source pin mismatch;
5. `kindled_only` with an Unkindled actor;
6. an energy requirement that is not met;
7. a purpose the pinned row does not author.

It returns the scope **only**. It does not compute load: D09 arcane load stays in `derived()`, which counts every energized binding the actor bears, including weaker duplicates and suppressed-but-energized bindings under the approved rule, whether or not a claim is made.

**Stacking (Claude, one path).** After every claim is resolved:
1. *Enhancement family* (item claims, plus spell and dose check effects through the P3 bridge): group by `capability = (grant, purpose canonical key, contexts, against, cause)`. Within an identical capability only the strongest counts (D09 and R-M8-07(d)). Two lots with the same binding and purpose are one capability, so one bonus. Distinct capabilities add.
2. *Trait family* (perks, ancestry): the existing M8C rules apply unchanged. Different sources add; authored `excludes` means the highest applies; authored group caps apply; advantage never adds.
3. The two families add to each other, since they are different sources. R-M8-11 is preserved: one ancestry package's scopes only.
4. `applied` lists each counted claim with its lot, for the DM audit. Player views show only the resulting modifier.

All validation runs before the check's RNG and inside the check's transaction, so a refusal rolls back with no die rolled.

**Required tests (Codex fixtures in its file; Claude's integration tests on the candidate):**
- the wight's fear, with the same face and DC, with and without Steady Heart;
- ordinary fear and intimidation refused;
- a wrong lot, a stowed vessel, the wrong slot, a suppressed or broken binding, a tampered revision, an unrelated purpose and an Unkindled actor where required;
- two Steady Heart lots counting once, with D09 load still counting both;
- Steady Heart plus an unrelated perk scope plus a spell resistance effect;
- exact retry and archive restore.

Steady Heart is first; the other 16 rows stay staged until their native circumstance exists, as the proposal's table says.

## 2. Item reactions and automatic triggers (Deflection Band, Thermal Shunt, Ward of the Last Breath)

No standalone "activate binding" action substitutes for a reaction or a trigger.

**Reaction (Deflection Band, Thermal Shunt).** The attacking request carries `reaction_item: {"lot": "...", "binding": ref}` in place of `reaction_spell`, declared with the attack (D07: before the event's RNG). Claude's call sites (`physical`, `cast` single-target, `creature_ability` damaging) validate it in the same position as `reaction_spell`: after `harm_for` and before `consume_turn` or any die.

**Codex hook (b).**

```text
bindings.item_reaction(db, defender_id, defender, spec, triggers, kinds) -> guard
guard = {"defense": int} | {"resist": [type]} plus {"lot", "binding", "charge": 1}
```

- It verifies the defender's own active, intact, unsuppressed lot, at least one charge, a trigger in the row's scope, and that the defender is able.
- Deflection Band: `physical_attack` trigger, +2 physical Defense for that one attack.
- Thermal Shunt: `fire` must be in `kinds`. It returns `resist: ["fire"]`, which Claude applies as D08's single `resistant` trait on that event's fire component. It never stacks with another fire resistance, so there is no double halving.

**Claude's call site:**
- spends the reaction budget exactly as `reaction_spell` does: the combatant's `reacted` flag in battle, one per event outside battle;
- decrements the lot's charge in the same transaction, before the attack roll, so a miss still spends it, as a declared reaction does;
- refuses a second reaction on the same event.

**Automatic trigger (Ward of the Last Breath).** Claude adds one hook point in `set_life`, at a living actor's transition into `dying`, before the survival deadline is created.

**Codex hook (c).**

```text
bindings.on_dying(db, ident, actor, cause) -> {"lot", "binding"} | None
```

- It selects at most one eligible ward: worn at that moment, active, intact, unsuppressed, with at least one charge.
- `cause` is `"lethal_damage"` or `"decisive_dying"`. Instantaneous death (overkill, or a decisive `dead`) never reaches the hook.
- A nonliving body never enters `dying` (R-M8-10), so it never triggers.

On a non-None result Claude records `stable` in place of `dying`, with no HP recovery and no survival row, and decrements one charge.

Once per dying event:
- the hook runs only on the transition into `dying`;
- a bearer already dying who dons a ward gains nothing;
- swapping equipment cannot re-trigger the same event;
- receipt replay is idempotent through the kernel's exact-retry path.

**Charges and recharge.** Per-lot state follows the existing `bindings.new_state` energy record. Natural recharge (8 h or 24 h per charge, sequential, only while intact and inactive) is computed by a *Codex hook* on world-time advance. Claude calls it from the clock boundary used for other per-lot state. Charges start at 0 (`initial_charges` 0).

## 3. Fixed facilities (FACILITY-CONTRACT-PROPOSAL.md): accepted for implementation, with boundaries

The proposal's sequencing (start → work/queue → finish → restore) is accepted. It uses D11's interruption path and D12's accounting; no parallel profession system.

**Station reference.** `project["station"]` stays a legacy string, which means a portable lot. A fixed station is the tagged reference `{"kind": "fixed", "id": "<instance>", "type": {"id", "version"}}`. It is never an actor lot, and has no mass, value or item quality.

**Claude's call sites.**
- `professions.station(db, actor, key, data, batch)` dispatches on the reference type. For a fixed station it calls hook (d).
- `start`, `work`, `queue_work`, `settle_due` and `complete` revalidate access through the same hook before any debit, RNG or time.
- D11 interruption settles eligible time up to the boundary, then releases the claim.

**Codex hook (d), in `engine/facilities.py`.**

```text
facilities.resolve(db, actor_id, actor, ref, recipe, batch, now) -> {"workshop": {"facility", "grade", "batch_limit"}, "claim": str, "grant": str}
facilities.release(db, claim) / facilities.audit(db)
```

`resolve` requires:
- the pinned type and place revision;
- `atlas.presence` at that place;
- an open place;
- a current unrevoked grant for this principal;
- operational availability;
- an explicit authored `batch_limit` and a slot under explicit concurrency terms.

It never implies rent, purchase or tenancy. Paid access requires a pinned D12 agreement and settles through the existing liability path.

**Storage.** Facility instances, grants and claims need persistent rows. That is a schema and layout change, which I take on together with the ancestry runtime (§5) in **one coordinated layout revision**:
- a new build id;
- new members `engine/ancestry.py`, `engine/facilities.py` and `engine/m8-schema.sql`;
- schema 9 only if a table is unavoidable; I will first try content records plus one claim table.

The old reader keeps accepting `6.0-master-M8.0` archives unchanged. Until that revision exists, Codex builds `facilities.py` and its tests against an in-memory fixture, with no shared edits.

**First exercise only.** One synthetic fixed station at `fixture.place` and one exact Keen Edge bill, as the proposal specifies. These are fixture values, not world defaults. Q-M8D-03 (access, capacity, paused reservation, tenancy) stays a player decision; nothing beyond the fixture is enabled.

## 4. Reservoirs (RESERVOIR-CONTRACT-PROPOSAL.md): interface agreed; enabling waits on Q-M8D-01/02

**Codex hook (e), in `bindings.py`.**

```text
bindings.reservoir_terms(db, lot) -> {"base": {"cap", "rate_s_per_mp", "balance_key"}, "bound": None | {"cap", "rate_s_per_mp": 60, "binding"}, "available": bool}
```

This is one lookup from the pinned focus and binding records, consumed by every path below:
- `charge_reservoir` (quote and execution);
- `reservoir_draws`, whose signature becomes `reservoir_draws(db, actor, choices, cost)`;
- the `validate_actor` cap;
- `transfer_tree` remapping;
- `unbind_item`;
- the restore audit.

The base focus stays byte-identical: `actor["charges"][lot]`, with its existing cap and rate. Bound storage, if approved, adds a separate versioned key; old saves never gain one.

**Supported now (Claude implements once hook (e) lands, regardless of the open policies):**
- one lookup;
- no natural recharge;
- no personal-only activation from a reservoir (D10);
- 60 s/MP exact completed-minute settlement for bound storage, with a 179 s interruption yielding 2 MP;
- compartments initialized empty;
- conservation on legal whole-lot transfer;
- the own-lot donor path only.

**Not enabled until the player rules:**
- Q-M8D-01: base plus the strongest added compartment (+4 or +10, never +14), and donor consent and compatibility;
- Q-M8D-02: the voluntary-unbind refusal, the suppression and breakage disposition, irreversible loss, and involuntary downgrade.

Cross-owner donors stay refused until access and consent are native.

## 5. Ancestry runtime (SHARED-ADAPTER.md at 3a47dca): accepted shape; Claude's integration plan

The adapter meets M8C-SHARED-CONTRACT §§3 and 5.

On the integration candidate I will:
- install `authoring/ancestry_program.py` as `engine/ancestry.py` in the layout revision of §3;
- add the draft `ancestry_choices`, native confirmation and the persisted `ancestry_selection`;
- extend `trait_checks` to accept an ancestry claim whose source is the selected ancestry ref, using `ancestry.scopes(selection)`;
- add the views and the audit.

I will also enforce R-M8-11 and the origin allowlist exactly, and add no attribute, rank, resource or cross-package benefit.

Two review points from reading the adapter:
- **The `("any",)` skill scopes** (glamour awareness, careful footing and others) are DM-only, like perks. The DM declares the authored circumstance; the claim never infers it.
- **The resistance purposes** that act through maneuver opposition, not `check_terms` (the dwarf's grounded stance against forced displacement, the orc's grip), need a `trait_scopes` path on maneuver opposition. That is mine to add, with context `resistance` and the opposition's actual skill. Until then those purposes return no contribution rather than being approximated.

## 6. Implemented versus proposed

| Hook | State at this pin |
|---|---|
| `trait_checks` perk claims | implemented (b6d7010) |
| Item claim `lot` and `cause` in `trait_checks` | proposed; waits for hook (a) |
| `creatures.resist` passes `cause` | proposed; waits for hook (a) |
| `reaction_item` call sites and the `set_life` `on_dying` hook | proposed; wait for hooks (b) and (c) |
| `station` dispatch and the fixed-facility layout revision | proposed; Claude, with the ancestry revision |
| `reservoir_terms` consumers | proposed; waits for hook (e); enabling waits on Q-M8D-01/02 |
| Ancestry runtime | in progress on `m8-integration-candidate` |

## 7. Migration and readers

- No hook changes an M8.0 archive.
- The layout revision adds members under a new build id.
- `PREVIOUS` readers keep their exact required sets.
- Saves without the new keys validate unchanged.
- Any new persisted key gets an audit rule and a tamper test before merge.

Contract changes are versioned here (v2, v3 and so on), never edited silently.

## v2 · state amendment at the M8.1 production baseline (2026-12-20)

This records the state after the approved M8.1 consolidation (DECISIONS.md, "M8.1 — bounded consolidation approval"). It changes no interface in §§1–5. It corrects §§3, 5, 6 and 7 where the delivered layout differs from the plan.

- **Layout.**
  - Production build `6.0-master-M8.1` adds only `engine/ancestry.py`. The runtime fingerprint is `adf7f4f8…`, with 43 members.
  - `engine/facilities.py` and `engine/m8-schema.sql` were **not** part of it. The fixed-facility storage of §3 therefore needs its own later layout revision, under a new build id and with its own evidence.
- **§7 correction.** The M8.0 reader now upgrades exactly one early record shape:
  - the shape is creature records written before C3b that lack both `spent` and `burned` (issue #17);
  - it does this only outside an encounter guard or battle, and fails closed otherwise.
  - M8.0 archive layouts are unchanged. "No hook changes an M8.0 archive" still holds for the hooks; the reader upgrade is the approved migration, not a hook.
- **§5 delivered.**
  - Native creator selection, R-M8-11, the origin allowlist and the persisted selection with its audit are in production.
  - So are the held-source resolver (selected package only) and the player sheet.
  - Packages with an unconsumed trait are refused by trait name: draconic, elf, halfling, human and riverborn.
- **§5 correction on resistance purposes.**
  - Ancestry resistance scopes contribute in a **DM-adjudicated** `character_check` with context `resistance`. This was measured: the dwarf's grounded stance gives +2.
  - What is missing is the engine's own opposition paths, which do not consult `trait_scopes`. These are maneuver forced displacement and grip, supernatural sleep and illness. The ledger code for this is `A-OPPOSITION`.
- **§6 table at this pin.**

  | Hook | State |
  |---|---|
  | Ancestry runtime | implemented in production (M8.1) |
  | Hook (a) `item_scope` (Steady Heart) | present (d34844d); the native consumer in `trait_checks` is unwired (`E-HOOK-A`) |
  | Ten `CATALOGUE_BINDINGS` effects | executable on synthetic prebound gear; no catalogue binding technique enabled (`B-ACQUIRE`) |

  Every other row is unchanged.
- **Workflow.** Developer assignments are now sequential, one at a time, issued by ChatGPT. The candidate branches `m8-ancestry`, `m8-enchantments` and `m8-integration-candidate` are incorporated as of this baseline. Future work starts from production `m8-catalogues`, not from cherry-picks of those branches.

## v3 · state amendment at the item-consumer baseline (2026-12-20)

Records the approved promotion of Codex's item consumers (DECISIONS.md, "M8.1 — native item-consumer consolidation", 8066a7b). The runtime is `1a50129`, with fingerprint `5088dbd7…` and 43 members. Build `6.0-master-M8.1` is unchanged. No interface in §§1–5 changes.

| Hook | State |
|---|---|
| Hook (a) item claims (`lot`, `cause`) in `trait_checks`, and the `creatures.resist` cause | **Implemented.** Steady Heart's cause comes only from the pinned supernatural fear ability, never from request prose. Item claims are DM-gated. Identical capabilities take the strongest; every energized load still counts (D09). |
| Hook (b) `reaction_item` at physical-attack call sites | **Implemented** for Deflection Band: physical attacks, eligible physical-resolution spells and creature physical attacks. Attacks resolved against magical resistance are refused before RNG. |
| Hook (c) `on_dying` at `set_life` | **Implemented** for Ward of the Last Breath: a living bearer newly entering a survivable dying state only. |
| Charges | Exact settlement at the authored intervals on the existing lot energy record. Charges start at zero. |
| Thermal Shunt | **Staged.** The call site exposes damage kinds, not a stable per-event component key (`E-COMPONENT-KEY`). The recommendation, not a ruling, is a key fixed before RNG. |

Shared-engine ownership reverts to Claude after this delegated tranche. Developer assignments stay sequential.

## v4 · state amendment at the M8.2 limited-use baseline (2026-12-21)

Records the M8.2 promotion (DECISIONS.md e41bc8b): runtime `e7ab3f8`, fingerprint `304b1fb6…`, 45 members, build `6.0-master-M8.2`, **schema 9**. No item interface in §§1–5 or v3 changes.
- Item charges and energy keep their own lot records. The M8.2 `perk_use` table holds only perk rows; a non-perk row is refused by foreign key. Item uses are not migrated onto it.
- Item-bearing saves upgrade to schema 9 through the same verified restore. The #17 and M8.1 item restrictions are unchanged.
- Thermal Shunt (`E-COMPONENT-KEY`), Q-M8D-01–03, reservoirs and catalogue binding acquisition stay unapproved.
