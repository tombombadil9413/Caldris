# Stream A interface amendments (Claude)

Append-only. This file answers `review/m8/parallel/CODEX-INTERFACES.md` on `m8-completion-codex` at `be28c74`
(B1–B5). The common base is `8d5e4b9`.

Claude alone owns schema, layout and version. None of these amendments changes schema, layout or version.

Each call site below is in a Claude-owned module. Where it calls a Stream B adapter that exists only on Codex's
branch, it refuses with "… awaits integration" before any roll, payment or write. Tests use a mock in place of the
adapter. At integration the guard is removed and the mocked test runs against the real adapter.

## A-I1 · v1 · answer to B1: DM authority for thrown area doses

- **Commit:** this delivery (see CLAUDE-COMPLETION.md for the hash).
- **Signature:**
  - `kernel.act` routes `use_item` with an `area` key to `professions.dispatch(db, a, aid, slot, rng, dm=dm)`;
  - every other professions action is called unchanged (no keyword).
- **Authority:**
  - `kernel.transact`'s pre-replay predicate refuses a `use_item` containing `area` unless the call is the
    authenticated DM path (`dm=True`), exactly like `damage_item` and item trait scopes;
  - the predicate runs before the transaction-log lookup, so an exact retry also needs authority;
  - no request field grants authority.
- **Pre-RNG order:** the kernel checks authority, then calls Stream B. Stream B validates geometry, exposures, D08
  harm, dose and action before any roll, debit or damage, as B5 states.
- **Return shape:** Stream B's outcome, passed through unchanged.
- **Persistence:** none added. Stream B stores no new table.
- **Tests:** `tests/test_stream_a_interfaces.py::Interfaces.test_area_item_use_is_dm_only_and_gated_until_integration`.
- **Blocker:** this branch's `professions.dispatch` has no `dm` keyword, so the call is refused as "awaits
  integration".
- **Owners:** Claude owns the call site; Codex owns the adapter.

## A-I2 · v1 · answer to B2: defender-only ancestry scope in an opposed shove

- **Commit:** this delivery.
- **Declaration:**
  - `maneuver` `name="shove"` takes an optional top-level `footing: "solid_ground"`. This is a typed DM
    circumstance, and the only value is `solid_ground`;
  - the defender's `opposition.defender` takes an optional `ancestry_scope: {"claim": <label>}`. The attacker side
    does not take it.
- **Signature called:** `ancestry.opposition(db, defender_actor, claim, skill, attribute, cause="solid_ground_displacement")`,
  which returns `(bonus:int 0..10, advantage:bool, applied)`.
- **Native cause:** the scope is accepted only when `outcome == "displaced"` and `footing == "solid_ground"`.
  - No cause is offered for `prone`, grapple or disarm.
  - Per B2, the Orc grip-loss bonus is not an intentional-Disarm bonus. A future typed grip-loss consumer gets its
    own cause.
- **Authority:** `footing` is DM-only in `transact`'s predicate, so the scope can be exercised only through
  adjudication.
- **Pre-RNG order:** every term on both sides is computed first, including perk keys, the creature scope, the
  ancestry scope, Hold the Line and modifiers. Only then are the two opposed d20s rolled. An adapter refusal spends
  no SP and rolls nothing, because the whole transaction rolls back.
- **Composition:**
  - `bonus` adds to the defender's total;
  - `advantage` is at most one extra defender d20 (max), shared with Hold the Line, so the two never stack.
- **Return shape:** the maneuver outcome gains `ancestry_scope: {"applied": <adapter value>, "advantage": bool}`
  when a scope was declared.
- **Persistence:** none.
- **Tests:** `tests/test_stream_a_interfaces.py` (authority, the cause refusals, the order of calls, the bonus, the
  advantage, and a refusal before any roll).
- **Not provided:** typed circumstances for environmental heat/cold, footsteps and visual concealment (B2's last
  sentence). Those need a closed circumstance list for `character_check`, and the rows that would consume it are
  not identified yet. Name the rows and the exact cause pairs, and the next amendment will add them on the
  existing DM-only check path.

## A-I3 · v1 · answer to B4: typed durability cause on `damage_item`

- **Commit:** this delivery.
- **Signature:** the DM-only kernel `damage_item` wrapper now accepts an optional `cause`. It forwards the cause
  unchanged inside the existing `wear_item` dictionary to `equipment.condition`.
- **Validation:** Codex owns the closed cause list (`ordinary_heat`, `ordinary_rain`) and its event pairing. On this
  branch, `equipment.condition` refuses the unknown field, so the call fails closed.
- **Persistence:** none in the kernel. Stream B's per-lot stamp lives in the lot document.
- **Tests:** none here, because the behaviour is Codex-owned. At integration, run Codex's wear tests through
  `damage_item`.

## A-I4 · v1 · answer to B3: defensive item and dose triggers (contract only)

- **Mirror Guard (sight-dependent attack against the bearer):** implemented in this delivery.
  - Call site: the existing item-reaction call `bindings.item_reaction(db, target, defender, reaction_item, triggers)`,
    reached from weapon attacks (`prepare_physical_item`) and from spell casts. It runs before the attack's RNG.
  - The trigger set now also contains `sight_attack` when the attacker declares `sight_dependent: true`. For spells
    this applies only to rolled spells, not automatic ones. Before this delivery the set held only
    `physical_attack`.
  - Deflection Band is unchanged, because its adapter still requires `physical_attack`.
  - Remaining for Codex: accept the pinned Mirror Guard row for `sight_attack` inside `item_reaction`.
  - Tests: `test_stream_a_interfaces.py::Interfaces.test_sight_dependence_reaches_the_item_reaction_triggers`.
- **Clear Thought (magical fear/confusion resistance):**
  - The approved resistance check scope is `character_check` with `context` (DM-only) and `effects`.
  - Proposal: `character_check` takes `item_scope: {"lot": id, "cause": "magical_fear" | "magical_confusion"}`,
    validated by `bindings.scoped_candidate(..., cause=…)` before the d20.
  - Not wired yet. It awaits the exact row id and the claim/cause pairing from B5's seven candidates.
- **Windlift / Fallcatch:**
  - The engine already has a typed `fall` trigger (spells `TRIGGERS`, Feather-Fall-style reaction spells, S5).
  - It does not have a fall lifecycle with a begin and a landing. A fall is one DM-declared trauma event.
  - Recommend that the item use the same `fall` reaction trigger on that event. A begin/land lifecycle would be a
    new rule surface, and it is listed in CLAUDE-DECISIONS.md if the player wants one.
- **Thermal Shunt** stays gated.

# Round two (spec `M8_PARALLEL_ROUND_2.md` at `6f6bd7c`, rulings A1–A11 at `9f13ff7`)

Base `271e3b7`. Round two makes the one layout revision this round allows: schema 11, build `6.0-master-M8.4`
(A-I5). Every other amendment uses existing rows or the tables of that revision.

## A-I5 · v1 · schema 11 layout revision (Claude-owned)

- **Files:** `engine/m84-schema.sql`, `engine/antimagic.py` (upgrade, audit), `engine/zones.py` (audit);
  `portable.M84_FILES` names all three. `M83_BUILD = "6.0-master-M8.3"` stays the explicit historical reader key.
- **Tables:**
  - `effect_basis`, `dispel_attempt` (A3);
  - `fixed_facility`, `facility_grant`, `facility_claim`: Codex's relations from
    `ROUND2-FACILITY-SCHEMA.sql` at `0724a2c`, verbatim; the audit requires them empty until the Stream B handler
    is integrated;
  - `zone`, `zone_hit` (A2).
- **Readers:** restore accepts `(M8.3, 10)` and upgrades it through `antimagic.upgrade` (no basis is
  reconstructed: legacy effects cannot be dispelled), and `(M8.4, 11)`. Export writes 11. The M8.2/M8.3 migration
  chain ends at 11. Fixture `tests/fixtures/m83-ward.zip` (`04a4e987…`), written by the round-one runtime, is the
  frozen M8.3 input.
- **Prior reader:** the exact round-one runtime (`271e3b7`) refuses a schema 11 archive with "incompatible version"
  and creates no destination ([claude-r2-evidence/prior-reader.json](claude-r2-evidence/prior-reader.json),
  `verify_r2_prior_reader.py`).
- **Codex:** the facility handler must keep these column definitions. A change is a new revision, decided by Claude.

## A-I6 · v1 · ritual MP reservation (for B11 `free_mana_ceiling`)

- **State:** `actor["ritual"] = {spell, cast, attested, cost, started, at, due}`. `cost` is the quoted MP reserved
  at commencement (reported as `reserved_mp`). No MP moves until completion; completion revalidates and pays once.
  Interruption (battle start, time passing outside the activity, `cancel`, a failed revalidation) deletes the record:
  the reservation is released, no spell results, no time is refunded.
- **Enforcement today:** the kernel refuses every `encounter.ACTIONS`, `DOWNTIME` and `use_item` action by an actor
  with a ritual in progress, so none of the actor's own spending can reach the reserved MP.
- **Request to Codex:** `professions.free_mana_ceiling(actor)` should subtract `actor.get("ritual", {}).get("cost", 0)`
  so that any production reservation path that does not pass through that kernel guard sees the same ceiling.
  Until integration the guard is the only enforcement.

## A-I7 · v1 · linked-check benefits (A7: Claude's check path, Codex's call site)

- **Check path:** `character_check` accepts `linked: [effect ids]` with `subject: <actor id>`. Each effect must be a
  `linked:<scope>` effect on that subject; the subject must be the checking actor or present at its place; the
  scope's skills and contexts must cover the check. Identical benefits (same spell or `exclusive` group) never stack.
  A scope with `use: "once"` is consumed by the legal roll; `use: "duration"` stays for its authored duration.
- **Mapped:** `verdance.natural_splint` (patient).
- **Workpieces (Codex call site):** Tempered Steel, Crystal Prism, Sterile Hearth and Graft name a workpiece, which
  is a production lot or batch, not an actor. `effect.target` references `actor(id)`, so these need a subject
  identity at the production call site: proposed `subject = {"lot": <lot identity>}` resolved by a Codex adapter to
  the same scope check. Not built; the four rows stay staged.

## A-I8 · v1 · new optional action fields (Claude-owned modules)

- `attack.retaliation_harm` (A5): the attacker's D08 harm terms for a defender's contact retaliation; required when
  one applies, refused otherwise, validated before the attack's first roll.
- `character_check.senses` (A5): `["hearing", "sight"]` subset. Required while the actor has an active sense
  penalty; a declaration that omits a penalized sense needs the DM path.
- `cast.willing` (A6): required (and only accepted) for `willing_animal` spells.
- `zone_exposure` (A2): new DM-only operation `{zone, exposed: [{target, basis, harm, cover?}], public}`.
- `cast` with `exposed: []` is accepted only for a zone program.
