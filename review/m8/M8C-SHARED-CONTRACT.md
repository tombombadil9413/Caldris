# M8C shared character contract: perks, ancestry and the shared resolver

2026-12-20. Owner: Claude (shared machinery and integration). Consumers: Claude's perk tranches and Codex's ancestry module on `m8-ancestry`.

Governing decisions are `DECISIONS.md` as of this commit, including D03, D05, D13, R-M8-08(c), R-M8-09, R-M8-10 and R-M8-11 (mixed heritage).

This contract describes hooks that exist and are tested on `m8-catalogues` at the commit that adds this file. Where a hook is still a proposal, it is marked **proposed**. Any change to a signature below gets a new section here, with its commit pin and a migration note, before code depends on it.

## 1. Who edits what

| Area | Owner | Files |
|---|---|---|
| Creator, derived values, check terms, shared resolver, rest and regeneration consumers | Claude | `engine/characters.py`, `engine/encounter.py`, `engine/kernel.py` |
| Perk programs and pins | Claude | `engine/catalogue_map.py` (`PERKS`, `PERK_PINS`, `perk_program`, `perk_status`) |
| Readiness, audit, portable layout, views | Claude | `engine/scope.py`, `engine/portable.py`, `engine/views.py` |
| Ancestry programs, pins, choices, projection, ancestry tests and evidence | Codex | `authoring/ancestry_program.py`, `tests/test_m8_ancestry.py`, `review/m8/ancestry/*` |

Codex does not edit Claude's files. To ask for a change, write an adapter proposal under `review/m8/ancestry/` naming the exact hook.

Claude does not change ancestry source IDs, pins or trait readings. A fidelity concern becomes a review note to Codex and ChatGPT.

## 2. Typed trait lookup (exists)

A trait source is a held, source-pinned record:
- **Perk:** a reference in `actor["perks"]`.
- **Ancestry:** at integration, the actor's normalized ancestry selection (§5).

Lookups resolve the pinned program for that exact revision, never the head:
- `catalogue_map.perk_program(ref, data)` returns the reviewed program for a catalogue perk, or `None` for a native fixture perk.
  - It raises `perk source revision needs mapping review` when the stored row's digest differs from `PERK_PINS[id]`.
  - It also raises when the version is not 1, or when the row carries another ID.
- `catalogue_map.perk_status(program)` returns one of:
  - `complete`: every facet executes;
  - `partial`: some facets execute, others are pending or blocked;
  - `pending`: none executes yet, but the native consumer exists;
  - `blocked`: none executes and a primitive is missing.

Only `complete` is purchasable. A partial perk is never sold as if it were complete.

Program shape. It contains no prose and no free-form numbers:

```python
{"maxima": {facet: int},              # see §4
 "checks": {purpose: scope},          # see §3
 "pending": {facet_text: P-code},     # consumer exists, not wired yet
 "blocked": {facet_text: C-code}}     # missing primitive (catalogue_map.PERK_BLOCKED)
```

Ancestry programs must reduce to the same `checks` scope shape (§3) and may not carry `maxima`. Codex's FACETS.md records no authored maxima or budget changes for any ancestry.

## 3. Contextual eligibility and stacking (exists)

### Claims

A check carries optional `trait_scopes`: a list of up to 8 entries, each `{"source": {"id", "version"}, "purpose": str}`.

- `trait_scopes` is accepted on `character_check` only inside a DM transaction. The kernel refuses it from a player transaction with "DM adjudication required".
- Creature-imposed resistance checks accept it through `creatures.resist(..., declared={"trait_scopes": [...]})`.
- The DM declares the circumstance. A player-side integer bonus, or prose, never creates a scope.

### Resolver

`characters.trait_checks(db, actor, claims, skill, attribute, context, against=None)` returns `(bonus, advantage, applied)`. For each claim it verifies:
1. The source is held.
2. The purpose exists in that source's pinned program.
3. The scope covers the skill (`skills` = a tuple of skills, or `("any",)` when the source names no skill, for a single skill the DM chooses).
4. The scope covers the attribute (`attributes` = `None` or a tuple).
5. The scope covers the check context: `active`, or `resistance` for a resistance check (DM only).
6. The scope covers `against`, where the scope names one.

The same `(source, purpose)` cannot be claimed twice.

### Scope shape

```python
dict(purpose=str, skills=tuple, contexts=tuple, attributes=None | tuple,
     grant="bonus" | "advantage", amount=int, against=None | str,
     excludes=tuple_of_source_ids, group=None | str)
```

### Stacking semantics

- Flat bonuses from different sources add. This includes a perk with an ancestry trait, a spell effect, a consumable dose or an item. Master VII: different compatible effects stack.
- `excludes` lists sources that do not stack with this one on the same check. Claims are taken in descending amount, and an excluded source is dropped, so the highest applies. Exclusion is checked in both directions.
- `group` sums are capped by `catalogue_map.PERK_GROUP_CAPS`. Weathered with Resilient is capped at +3.
- Advantage grants do not add. Disadvantage combines with them under the existing check rule.
- Spell and consumable `effects` claims keep their own path (`spell_modifiers`): identical sources do not stack, and they are verified on the effect row.
- A creature's `creature_scope` keeps its own path.
- **Proposed for ancestry:** a source may declare `excludes` only from an authored "does not stack" or "replaces" statement. No ancestry row in FACETS.md currently states one, so an ancestry scope stacks with perks.

## 4. Resource recalculation and maxima (exists)

`characters.perk_bonuses(db, perks)` sums maxima facets. For a catalogue perk the source is its pinned program; for a native fixture perk it is the authored `bonuses`. Consumers:

| Facet | Consumer |
|---|---|
| `hp`, `sp`, `mp` | `derived()["maxima"]` |
| `carry_kg` | carrying capacity and encumbrance bands |
| `capacity` | personal Arcane Capacity only, never item capacity |
| `extra_concentration` | concentration slots at cast; D05 still checks each effect independently and caps at 3 |
| `movement_m` | the character's base battle allowance (Fleetfoot), before armor, load and hampered penalties |
| `mp_regen` | added per eligible hour in `recover_mana`; no regeneration while concentrating or in combat, as before |
| `rest_hp_pct` | an extra share of maximum HP per safe 8-hour block; each perk is rounded down separately (`perk_values`), and the result is capped by D02's declared injury limit and the recoverable maximum |
| `injury` | the VIT injury-resistance roll in `damage()` (Resilient) |
| `concentration` | the D05 maintenance roll (Steady Mind) |

Raising a maximum never refills the pool, and lowering it clamps under D03 (`clamp`). A character's starting pools equal its maxima at confirmation.

## 5. Creator and ancestry integration hooks (proposed; Claude implements, Codex supplies the module)

These are the agreed boundaries for the integration commit. They are not yet in the engine.

1. **Runtime placement.** The ancestry module moves to `engine/ancestry.py` in a single coordinated layout revision. The steps:
   - Introduce a new build identifier.
   - Give the new build a layout that adds `engine/ancestry.py` to `portable.M8_FILES`.
   - Keep the M8.0 layout readable exactly as it is, so a published M8.0 archive (for example ChatGPT's kit at `81662289`) still restores.

   Codex keeps the module importable from `engine` with no new dependencies. It must not read the head revision in place of the saved one.
2. **Draft field.** `DRAFT` gains an optional `ancestry_choices`. Legacy fixture ancestries need no new field. Choices stay editable in a draft. A change of ancestry or package marks dependent choices invalid in `draft_view(...)["invalid"]`; it never transfers them silently.
3. **Validation.** `starting_actor` replaces the current `"ancestry traits await mapping"` refusal for `m6_source` ancestries with `ancestry.select(db, ref, choices, origin_ancestries=origin["ancestries"])`.
   - R-M8-11 applies: a mixed-heritage character has two or more distinct heritages and exactly one package, drawn from the selected heritages.
   - The normalized selection is persisted on the actor as `ancestry_selection`, in the confirmation transaction.
   - `validate_actor` revalidates it on every save path and on restore. A digest or choice mismatch fails closed.
   - The selection contributes no attributes, ranks, XP, perks, affinities, resources, gear or currency.
4. **Scopes.** Codex exposes `ancestry.scopes(selection) -> {purpose: scope}`, using the §3 scope shape, with explicit `contexts` and `attributes` for every Check entry.
   - Resistance entries use `contexts=("resistance",)`.
   - An entry whose source names no skill keeps `("any",)` for one DM-chosen skill.
   - `trait_checks` then accepts `{"source": selection ancestry ref, "purpose": ...}` exactly as it does for perks.

   `check_contribution` can remain as Codex's test helper. The resolver will not call it, because stacking belongs to the resolver.
5. **Projection.** `views` gains an `ancestry` section on the creator and sheet views, through `ancestry.player_view` and `player_text` for the viewer's own selection only.
6. **Readiness.** `scope.readiness` accepts an `m6_source` ancestry in an origin only when its pin validates and its blocked facets are listed explicitly for the player. Otherwise the staged gate stays closed.

Blocked ancestry facets stay blocked. FACETS.md lists them: draconic abrasion, elf twilight sight, halfling narrow passage, human acclimation, riverborn breath, plus check purposes that need absent state. No replacement value is invented.

## 6. Creator validation hooks for perks (exists)

- `perk_cost` resolves the prerequisite order, then requires all of:
  - the perk is executable (`complete`);
  - the natural minima are met (effective values never count);
  - the aptitude matches;
  - there are no unresolved requirements.

  The same function runs at draft review, confirmation, `buy_perk`, and every `derived()`.
- Creation and purchase share it. An invalid draft shows `draft_view(...)["invalid"] == "perk not yet executable"` before confirmation.
- Respec (D13) is unchanged: dependency closure, the full quote, the confirmed cascade, refunds of every invalidated point, and the approved prices.

## 7. Player projection (exists)

`views.view(db, {"view": "perk_tree", "viewer": id, "args": {"tree": "VIT"}})`. The `tree` argument is optional.

For each perk it shows:
- state: `learned`, `available` or `locked`, with the reasons for a lock;
- cost, prerequisites (each marked learned or not) and natural minima;
- aptitude;
- implementation status and the facets not yet executable;
- the authored effect text.

There is a plain-text fallback. No DM-only context is included.

## 8. Mixed-actor negative controls (planned for integration)

Once the ancestry branch is integrated, the combined fixture must cover:
- A perk plus an ancestry trait plus a spell or dose on the same eligible check, each counted once.
- An ineligible check refused for each of them.
- Unrelated skills refused for `("any",)` ancestry scopes unless the DM claims that exact purpose.
- Budgets, maxima and stats unchanged by ancestry.
- Restore and exact retry of a creation, and of a check that uses a mixed claim.

Each branch is also verified separately in a detached worktree before the merge.

## v2 · state amendment at the M8.1 perk-tranche baseline (2026-12-20)

Records the approved promotion of the original perk tranche (DECISIONS.md, "M8.1 — original perk tranche acceptance", e8900c7). Runtime `994719b`, fingerprint `8c492e2c…`, 43 members; build `6.0-master-M8.1` and schema 8 unchanged.

- **Effect facets.** A perk program may now carry `effects`, keyed only by the registry `catalogue_map.PERK_EFFECTS`. `characters.perk_effects(db, actor)` resolves them from pinned catalogue rows through `perk_program`; a changed row fails closed. Each key is read once, at its native call site (attacks, maneuvers, escapes, armor surcharge, rest, vitality payment, stabilization, solo travel, mundane crafting). `perk_status` counts effects as live facets.
- **Purchase, refusal, respec.** Unchanged: `buy_perk` and the save validator refuse any perk that is not complete, and any whose prerequisite is missing; natural minima, aptitude and one-point cost come from the row. Six complete perks stay locked behind pending prerequisites. Respec refunds and removes the effect with the perk.
- **Journey `perk_pace`.** A solo traveller's perk pace is pinned in the journey's `terms` at departure and validated by `atlas.pinned_pace` against reviewed values. Absent on older journeys. A declared party keeps group pace.
- **Accepted interpretations, scoped to these perks only:** stationary marksman bonus only in battle; routine native stabilization as qualified treatment; effective STR for armor requirements; Armor Breaker reduces worn armor DR only; extra shove displacement is DM-resolved if space permits; solo travel pace pins with party pace unchanged.
- **Readers.** Prior readers fail closed on saves holding newly executable perks. Reverse compatibility is not promised.

## v3 · state amendment at the M8.2 limited-use baseline (2026-12-21)

Records the approved promotion of the corrected M8.2 limited-use lifecycle (DECISIONS.md, "M8.2 — corrected limited-use lifecycle acceptance", e41bc8b). The runtime is `e7ab3f8`, with fingerprint `304b1fb6…`, 45 members, build `6.0-master-M8.2` and **schema 9**. The new layout members are `engine/limited.py` and `engine/m82-schema.sql`. Details are in [M82-LIMITED-USE.md](M82-LIMITED-USE.md) and [M82-MIGRATION-FIX.md](M82-MIGRATION-FIX.md).

**Limited-use lifecycle (`engine/limited.py`):**
- One `perk_use` row per spent use. Its key is actor, pinned perk id and version, authored scope and native scope identity, with foreign keys to the actor and to a perk content row.
- The scope comes from the mapped effect key (`catalogue_map.USE_SCOPES`, one per perk), never from the caller.
- Identities:
  - turn `B<b>:R<r>:T<pos>`;
  - round `B<b>:R<r>`;
  - encounter `E<n>`, which advances only when the guard rises;
  - rest `C<n>`, the actor's completed safe 8-hour blocks.
- Turn and round rows end with the battle. Encounter rows and defeat history end only at the genuine close: `encounter` false, or `end_battle` without `encounter_continues`.
- No reset by battle restart, re-declaration, respec or rebuy, equipment swap, export/restore, retry, rejected batch or pause.
- One kernel transaction covers the whole use.

**Defeat history.** A `defeat` row records each creature taken from alive to 0 HP inside the current encounter. It is native event history, read by Relentless Assault.

**Audit.** `limited.audit` refuses uses or defeats outside their current scope identity, future revisions or identities, wrong authored scopes, unknown actors or perks, and incomplete defeat history outside an encounter. It runs through `portable.validate`.

**Accepted interpretations, scoped to this cohort only and not blanket rules:**
- pre-declared reactives (Indomitable, Hold the Line);
- conditional perks apply automatically;
- the Relentless threat ruling is DM-adjudicated, with every checkable condition native;
- battle-only scopes fail closed outside a managed battle;
- Second Wind at full SP recovers 0.

**Migration.** Schema 8 to 9 at verified restore and `migrate-m4…m61`, for every fingerprinted schema-8 build. The M8.0 path runs `upgrade_m80` (#17) first.
- The use history starts empty.
- An inherited active encounter gets identity 1 and `defeats=0`. Relentless is refused for the rest of that encounter, including through continuation and restart. It normalises only at the genuine close (#18). No historical defeat is invented.
- A battle outside an encounter is refused.
- Prior readers refuse schema 9 explicitly.

**Still blocked:** C-NEGOTIATION, C-FEAR, C-ONGOING and C-PRONE (not ruled). Perks: 76 complete (72 purchasable, 4 prerequisite-locked), 11 partial, 38 pending, 25 blocked.
