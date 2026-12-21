# M8 parallel integration gate, Phase 1 report

Status: integrated and verified on synthetic saves. **M8 is not complete.** Nothing here is promoted to production, no
alpha is started, and the real campaign is not authorised. Phase 2 (Codex QA) and Phase 3 (ChatGPT and player gate) follow.

## 1. Pins and histories

| Item | Value |
| --- | --- |
| Gate spec | `spec/M8_PARALLEL_INTEGRATION_GATE.md` at `652c020` |
| Branch | `m8-parallel-integrated` |
| Claude delivery (first parent) | `86bf124d58dd0bc4edf94737e265ee8401f8d86f`, runtime `d9c49a9` |
| Codex delivery (second parent) | `c482aa37bb76512f95a04f86cb7679161e369a0f`, runtime `5a182bc942532a2b1552b94d586c5011876d041c` |
| Common ancestor | `8d5e4b90328de7d43299d6b83750a85ab3ad021b` |
| Merge commit | `2b67c215a1217ca7e7b5cf12f5224967d013772c` (both histories retained; textually clean, `catalogue_map.py` auto-merged) |
| Integrated runtime (last commit touching `engine/`) | `bba82fa47ffbdea0b19f589e3544b6e352d56dd8` |
| Build / schema | `6.0-master-M8.4` / schema 11 |
| Runtime fingerprint | version 1, 50 members, sha256 `0ba0a9b5ecd1f47bd09b2b83c55cb5dfbdbbc900a6650f5632bc4fe920f83b18` |
| M8.4 member set | `engine/antimagic.py`, `engine/m84-schema.sql`, `engine/zones.py` (`portable.M84_FILES`, unchanged by this gate; the integrated fingerprint covers 50 members) |

No force-push, production merge, source-branch rewrite, private activation or superseded-branch merge occurred. Production
docs head `6f6bd7c`, accepted runtime M8.2 `e7ab3f8` at `90a73ec`, are untouched.

Accepted `(build, schema)` tuples for restore, exactly: `(M8.4, 11)` read as is; `(M8.3, 10)` upgraded through
`antimagic.upgrade` (no basis row is invented for pre-existing effects, so they cannot be dispelled: fail closed); every
earlier verified chain M8.0 to M8.2 and issues #17/#18 unchanged. **Explicitly refused:** a schema 10 archive that already
holds any of `fixed_facility`, `facility_grant`, `facility_claim`, `zone`, `zone_hit`, `effect_basis`, `dispel_attempt` (the
Stream B branch installed its workshop relations on top of schema 10; never an approved format). Before this gate that
case failed with a raw `table fixed_facility already exists`; it now raises `unapproved intermediate layout` and creates no
destination (verified against a real `c482aa3` export). Saves from the Claude round-two runtime `d9c49a9` (schema 11) are
accepted (verified by hand in this phase, not in the kit). The prior readers `271e3b7` and `7e24772` (build M8.3) refuse a schema 11 archive with
`incompatible version` and create no destination (in the kit).

## 2. Seams, what was done and how it was proved

Native integration, not mocks. Every capability flag below is `True` in shipped code and the Codex and Stream A tests that
patched flags or mocked adapters now assert the shipped values.

**Facilities (B12).** `kernel.transact` routes `FACILITY_DM_ACTIONS` to `professions.facility_admin` and `dm_actions()` includes
them, so the pre-replay predicate refuses a player before any receipt lookup. `atlas.interrupt_site` settles fixed claims
when a place closes (reached from both `stories` and `timeline.apply_feature`). `antimagic.audit` calls
`professions.audit_facilities` in place of requiring empty tables. The Keen Edge proof runs through a granted synthetic bench
(`learn_recipe`, exact quartz/MP/work/DC, `start_project` with `station=fixed`, `queue_project`, `finish_project`); a portable
station and a missing grant are refused before any payment. Only `binding.keen_edge` on `weapon.dagger` at `bench` is
executable; the other 99 techniques still refuse (`recipe needs executable terms`).
Tests: `test_integration.Facilities`, `test_m8_round2_b` (expiry, revocation, capacity, settlement, no implicit rent),
audit tamper (altered claim; deleted claim).

**Unified mana (B4/B6/B11 with A-I6).** One account: `mana_ceiling = actual maximum − open capture escrow (already
withheld)`; `spendable_mp = current − ritual reservation (reserved, not debited)`. Regeneration, meditation and transfer
capacity stop at the ceiling; payment, transfer, bound charging, project start and personal-mana activation spend only
spendable MP; a ritual quote is paid once at completion. All spell, alchemy, anti-magic, feature and ritual payers use
`equipment.quote_reservoir_draws`/`spend_reservoir_draws` with an explicit `base` or `bound` compartment; the receipt keeps
the legacy `reservoirs` map and adds `compartments`. `charge_bound_reservoir` is a terminal action (partial receipt, Keeper
speed, own-lot access, quarantine, transfer, unbind via the Codex suite). `CAPTURE_ESCROW_V1` and `BOUND_CHARGE_V1` are now advertised.
**Design decision, reasoned, revising A-I6:** A-I6 suggested subtracting the ritual reservation from the ceiling. That
would double-count against a reservation that is not debited and would shrink the maximum a regenerating caster may reach.
The reservation lowers only what can be spent; the kernel lock stops other production during a ritual. Tests:
`RitualMana` (reservation unchanged MP, completion paid once across personal and bound compartments, ceiling clamp, refund
clipped to the ceiling), the capture and bound-charge Codex tests. **Not covered natively:** a capture project running
*while* a ritual is open (the kernel lock makes the two mutually exclusive in play; the arithmetic is covered in memory).

**Temporary VIT (B7).** `reconcile_endurance`/`reconcile_stored` run on `clamp`, on `save` and on effect stop/expiry, so a stale
in-flight copy is corrected; strongest only, HP/SP clamped, no refill, vitality debt untouched. `ENDURANCE_EXPIRY_V1`
advertised. Test: native `advance` past expiry with no helper call.

**Items and opposition.** Area doses are DM-only before replay and prevalidate every exposed target before the first draw
(`AreaDoses`: player refused, malformed second target refused with the elixir untouched, exact DM retry, unauthorised replay
refused). Dwarf grounded stance reaches `ancestry.opposition` for a Dwarf and a Mixed Heritage that chose Dwarf; an Orc is
refused with zero draws and unchanged revision; Orc is not added to Disarm. Clear Thought is wired into the creature fear
resistance (`creature_ability` takes an optional `resistance_reaction`): validated before payment and RNG, +3, one charge,
one reaction, a duplicate is refused. Mirror Guard works on the rolled spell path and now on the weapon path.
**Defect found and fixed here:** the weapon path applied the item reaction's defence but not its disadvantage (only
a reaction *spell*'s). `ITEM_REACTION_V2` is advertised.
**Not advertised (no proven native consumer):** `ITEM_SCOPE_CAUSES_V2` (the seven scoped causes: dim-light stealth,
footsteps, ice, loose earth, environmental cold, plant abrasion, appraisal) and `ANCESTRY_NATIVE_TRAITS`
(`incidental_abrasion`, `twilight_illumination`, `voluntary_breath_seconds` exist as adapters but no engine path calls them).
These candidates and the Draconic, Elf and Riverborn packages stay gated. Clear Thought against *magical confusion* has no
creature consumer either (only the fear ability exists); the adapter accepts the cause, nothing calls it.

**Shared lifecycle retests** (M8.3 destruction and seal, Animal Vigor wolf/Treant/ambiguous markers, 40 minors, ten sensory
spells, rituals, anti-magic, Fire Shield, Thunderclap, five zone rows, Q-R2-01 to 11, perk graph and partial acquisition)
are the original suites, unchanged, passing on the merged runtime.

## 3. Original tests changed, with rationale

| Test | Change | Why / equivalent coverage |
| --- | --- | --- |
| `test_m8_round2_b.workshop`, `.admin` | no longer executes the facility SQL; admin goes through `kernel.transact(dm=True)` | schema 11 already contains the tables; the real DM path is stronger than a direct call |
| `test_m8_round2_b` bound/capture/endurance | `patch.object(flag, True, create=True)` kept but preceded by `assertIs(flag, True)` | the shipped flag is now the subject |
| `test_m8_production` unpinned formula | loop reduced to `alchemy.scroll_light` | Mana Crystal is executable under B4; its gate is covered by `capture` tests |
| `test_m8_enchantments` | Keen Edge technique now expected executable; Mirror Guard and Clear Thought now map | the approved pairing and `ITEM_REACTION_V2`; asserts exactly one executable technique |
| `test_stream_a_interfaces` (×2) | "awaits integration" guards replaced by the real adapter refusals (`ancestry scope not held`, dispatcher field check) | the guards guarded absent code; full native area and dwarf coverage is in `test_integration` |

`test_m4` (original `encounter.reservoir_draws(actor, choices, cost)` call) is **unchanged**: the three-argument form is kept for
the base compartment; the four-argument form takes the database for bound compartments.

## 4. Coverage (shared ledger regenerated once, parent `3fced6a`; reproducible, `gen_production.py --check` exits 0)

1426 records, 1420 identities. "Tested" means a native program consumes the pinned row and an entry-specific test names it;
it does not mean the whole family is playable.

| Family | Records | Executable and tested/ready | Mapped | Partial | Locked | Pending | Blocked | Staged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Spells | 320 | 139 (131 tested, 8 ready) | | | | | | 181 |
| Perks | 150 | 76 | | 15 | 5 | 32 | 22 | |
| Enchantments | 100 | 11 | 7 | | | | | 82 |
| Binding techniques | 100 | | | 1 (Keen Edge, synthetic bench and dagger) | | | | 99 |
| Ancestries | 10 | 1 | | 4 (resistance scopes await opposition consumers) | | | 5 (Draconic, Elf, Halfling, Human, Riverborn) | |
| Creatures | 100 | 100 | | | | | | |
| Recipes / equipment / formulas / consumables | 150 / 336 / 80 / 80 | 150 / 336 / 75 / 27 | | | | | | 0 / 0 / 5 / 53 |

Acquisition: enchantment bindings are `synthetic prebound` (17) except Keen Edge, which is acquired at a synthetic
fixed facility (1); 82 have no executable program. Ancestries: 5 selectable (`creator`), 5 not.
The transitive perk prerequisite graph and approved limited partial-perk acquisition are unchanged.

## 5. Blockers, queues and warnings

- Queues retained verbatim: Claude Q-R2-01 to 11 (`CLAUDE-DECISIONS.md`); Codex queue (`CODEX-DECISIONS.md`: Q-M8D-01 to 03,
  Q-M8-12, the 99 technique/facility pairings, Scroll creation cost, Field Clot/Renewal/Regrowth diagnosis, Halfling passage,
  Human acclimation, Thermal Shunt, Windlift/Fallcatch).
- New queue items from this gate: **Q-INT-01** a native consumer or typed DM cause is needed for each of the seven scoped item
  causes before `ITEM_SCOPE_CAUSES_V2` can be advertised; **Q-INT-02** the Elf, Draconic and Riverborn adapters need engine
  callers (light, abrasion, breath); **Q-INT-03** a magical-confusion resistance consumer for Clear Thought.
- Warnings: the suite emits `ResourceWarning: unclosed database` from existing test helpers (present before this gate; no
  new category). No migration expansion was made beyond the intermediate-layout refusal.
- Not verified: anti-magic payment from a bound compartment (the shared payer is exercised with base compartments in
  the Stream A anti-magic tests and with a bound compartment only in the ritual test); a capture project concurrent with a ritual.

## 6. Tests run

Clean worktree at the ledger commit `7e6d460` (engine and tests identical to this report's commit): `python -W default -m
unittest discover -s tests -p 'test_*.py'`: **631 tests OK on Python 3.12 and 3.13** (before integration: 557 Claude, 575 on the
bare merge with 4 failures and 2 errors, all resolved above). Focused: `test_integration` 56 tests. Kit self-verification passes
on 3.13 (see the delivery note for the published kit and its SHA-256). Original zero-draw, exact retry, unauthorised replay,
export/verify/restore and audit tamper controls are in `test_integration`, `test_m8_round2_b` and the kit.

## 7. Phase 2 corrections (independent QA `fda6cfb`, findings QA-P2-01 and QA-P2-02)

Both findings were reproduced with the independent probe (`review/m8/parallel/independent_probe.py`, copied unchanged from
`fda6cfb`) and are fixed. The earlier kit `Caldris-M8-Integration-Phase1-Kit.zip` (`c59018a6…`) and its evidence are preserved
untouched; the corrected kit is a new file.

**QA-P2-01 (Counterspell and Dispel bypassed effective presence).** Accepted. A claimed `distance_m` and a local
`sense:active_magic` result never established co-presence. `antimagic.prepare_counter` now calls `atlas.together` on the
counterspeller and the live caster, and `antimagic.dispel` calls the new `anchored()`, before the sensory check, quote, payment
or any draw. `anchored` requires the dispeller to share presence (same place, or the same travel encounter) with the effect's
affected creature, or, for a zone, to be at the zone's fixed place. Observed mode (`sense` or DM `attested`) cannot override it.
Probe result after the fix: both remote actions are refused (`different locations`), zero draws, no revision change, no MP spent,
Barkskin intact.

**QA-P2-02 (checkpoint omitted captured-dose reconciliation).** Accepted. `portable.validate` (schema 11 path) now calls
`professions.audit_captured_doses` after actor documents are validated, so `validate`, `export` and `verified_restore` all refuse an
unpaid, unreceipted, over-supplied (summed across owners), incomplete-project or mislabelled dose; the audit also rejects a malformed
capture record as a `ValueError`. Probe result: `checkpoint_rejected: true` (`capture has no paid manufacturing receipt`).

**Regression tests** (`tests/test_integration.py`, `AntiMagicPresence`, `CapturedDoseCheckpoint`): remote Counterspell refused with
unchanged revision, dice, both casters and target; co-located Counterspell still works and pays from a bound compartment; remote Dispel
by sense and by DM attestation refused with the effect and attempt table untouched; co-located Dispel works and a departed target is
refused; a zone effect is anchored to its place; valid capture validates, splits, transfers, exports, restores and replays; absent
maker, absent project, incomplete project, over-supply across two owners, wrong quality and wrong entry are refused at `validate`, with no
destination from a restore; a trusted restore preserves capture escrow, spendable MP and ceiling. **Not independently exercised:** an
incompatible *travel* presence (it uses the same `atlas.together` already covered by the travel suites); a counter or dispel from a
bound compartment is covered only for the counter.

**Tests rerun.** Clean worktree at the corrected pin: both full suites on Python 3.12 and 3.13 (results in the delivery note
`review/m8/parallel/integration-evidence-2/KIT-DELIVERY.md`), `gen_production.py --check` 0, ledger regenerated (three reservoir rows
gained entry-specific tests; no status regression). The corrected runtime commit is the last commit touching `engine/` listed there.

## 8. Residual QA-P2-01 (independent retest `a886529`): Arcane Seal anchor, and the anchor audit

Accepted. Arcane Seal's `effect` row names the caster as its target; the seal lives on a `feature` row bound to the sealed
container. The section 7 fallback therefore checked the dispeller against the sealer. Reproduced with the retest probe
(`review/m8/parallel/independent_seal_probe.py`, copied unchanged): before the fix the remote dispel drew two dice, spent 3 MP and
removed the seal; after it, it is refused with zero draws, zero MP, no revision change and the seal intact, and the same-place
control still succeeds.

**Audit of every dispellable (basis-pinned) persistent effect.** `antimagic.pin_basis` has exactly four callers, so these are the only
effects Dispel can reach:

| Effect kind | Created in | `effect.target` | Authoritative anchor | Before | Now |
| --- | --- | --- | --- | --- | --- |
| Persistent spell effect on a creature (Barkskin, buffs, conditions) | `encounter.py` cast path | affected creature | that creature's effective presence | correct | unchanged |
| Ritual recovery effect | `encounter.py` recovery | recipient | recipient's effective presence | correct | unchanged |
| Persistent area zone | `encounter.py` → `zones.py` | **caster** | `zone.place` | correct (section 7) | unchanged |
| Arcane Seal | `features.py` seal | **caster** | the seal `feature` and its subject container's place | **wrong** | fixed |

Retaliation and burden sub-effects, creature riders, dose effects and production effects carry no basis and cannot be dispelled
(fail closed, unchanged). M8.3 enclosure features are defined in the schema but created by no spell. Restraint holds anchor to a
condition, not an effect.

**Correction.** `antimagic.anchor` resolves, in order: a zone row (fixed place); a feature row naming the effect (its place,
which must agree with its subject container's place, or its subject creature); otherwise the affected creature. A `zone:` or `seal:`
channel with no anchor row, a zone and a feature both claiming one effect, or a seal whose container disagrees is refused
(`missing effect anchor` / `inconsistent effect anchor`). The check runs before the sensory check, quote, payment, action use and
any draw. Counterspell is unchanged (it opposes a live cast, which is anchored to its caster).

**Regression tests** (`SealAnchor`): the anchor of a seal is the container although the row names the sealer; a dispeller who left
with the sealer is refused with revision, dice, actor and seal unchanged and no attempt recorded; a dispeller at the container
succeeds while the sealer is elsewhere, the non-DM attestation is refused before replay, the DM retry is exact and an unauthorised
replay gets no receipt; a disagreeing and a missing seal anchor fail closed. Creature, zone, counterspell, bound-reservoir and capture
controls from section 7 are retained. The kit verifier also runs the seal probe.

Results: see `review/m8/parallel/integration-evidence-3/KIT-DELIVERY.md`. The section 7 kit and the original kit are preserved.

## 9. Consolidated corrective pass: QA-P2-03 to QA-P2-08 (independent report `5335086`)

All six findings were reproduced with Codex's probe (`review/m8/parallel/independent_phase2_completion.py`, copied
unchanged) and are accepted. The sections 7 and 8 corrections (QA-P2-01 anchors, QA-P2-02 capture audit) are unchanged.

| ID | Cause | Correction | Related consumers audited |
| --- | --- | --- | --- |
| 03 | The kernel checked a waiting decision only before the batch, and the terminal-action list was a static set of ops that missed timed `use_item`. | Between actions, a waiting decision or any change of the world clock refuses the whole batch, which rolls back. The check is on elapsed time, not op names, so timed item use and any future timed op are terminal. | Every caller of `kernel.advance` and `timed_activity`: all are now covered by the clock check. A single timed use still stops at the decision, keeps it visible, and retries exactly. Instantaneous and ordinary batches are unchanged. |
| 04 | `zone_exposure` compared the stored document `place`, which stays at a traveler's origin. | Zone exposure uses `atlas.fixed_place` (effective presence). A traveler is never at a zone, and the refusal comes before any draw. A zone cast also needs the caster at a fixed place. | All raw `place` comparisons: area cast, thrown area dose, item transfer, condition assistance, linked benefits. The area cast and item transfer were already refused upstream by the kernel's actor-presence check (`different locations` / `no shared travel encounter`), as the new tests show. Zone exposure has no acting creature, so it was open. All five now use `atlas.colocated` as well, as defence in depth. Condition assistance and linked benefits were not separately exercised with a traveler. Shared-travel encounters keep their meaning through `together`. Commerce already excluded travelers. |
| 05 | `spend_resource` bounded MP by current MP only. | Voluntary MP spend ≤ spendable MP (current less the ritual reservation). | Every voluntary MP debit (binding activation, Mana Transfer, production bills, capture escrow, spell payment) already used spendable MP. Involuntary loss is still the separately ruled interruption path. Two ritual tests used `spend_resource` to simulate that loss. They now assert the refusal and then simulate the loss on the document. |
| 06 | The bound path read a key no perk authors (`reservoir_transfer_speed`). | It reads `reservoir_transfer_pct`, like the ordinary path: whole MP only, time rounded up, transfer conserved. | Every perk-effect key the engine reads was checked against the authored mapped perks. No other key is unauthored. |
| 07 | The inventory view returned the raw lot, including `capture.maker` and `capture.project`. | The player projection of a captured dose is `{"mp": n}`. The save keeps the full record, and the checkpoint audit still reconciles it. | Other lot fields (`experiment`, `energy`, `bound_mp`, `enchants`) carry no actor or project identities. |
| 08 | The generator credited only `CONSUMABLE_PROGRAMS` and `ALCHEMY`. | Capture formulas count when `CAPTURE_ESCROW_V1` is set. Area, captured, endurance and repair-catalyst consumables are read from the engine's own dispatch tables. Each row records `executable`, `acquisition` (the mapped formulas that make it) and `restrictions` (DM area authority, self-use, paid capture, repair-only) separately. | All nine rows left `staged`: six are `tested`, and three (`freeze_burst`, `starfire_ampoule`, `alchemy.mana_elixir`) are `mapped` because no entry-specific test names them. 28 already-mapped consumables gained only the `executable` and `acquisition` fields. No other row changed status. |

**Tests.** `tests/test_qa_p2_consolidated.py` (14 tests, one with three subtests) covers:

- the decision at 599, 600 and 601 s;
- a single timed use and its exact retry, with the follow-up held;
- an ordinary batch control;
- a traveler kept out of a zone, including a mixed declaration (0 draws, no hit row), an area cast refused before payment, and the same-place once-per-round control;
- a hand transfer to a traveler;
- reserved and free spends, with the ritual still completing;
- Keeper at 40 s against a 60 s control, and an interrupted Keeper charge earning one whole MP;
- the dose projection and save record, with the checkpoint still validating;
- the ledger rows and their dispatch classification.

The kit verifier runs the Codex probe unchanged and requires every corrected outcome.

**Not done.** The three `mapped` rows need entry-specific tests before they can be credited as `tested`. Involuntary MP loss during a ritual still needs its own ruling. Results: `integration-evidence-4/KIT-DELIVERY.md`.

## 10. Final acceptance corrections: QA-P2-09 to QA-P2-11 (independent report `e190efc`)

All three findings were reproduced with Codex's `independent-evidence-final/recheck.py` (copied unchanged) and are
accepted. The corrections in sections 7–9 are unchanged.

**QA-P2-09 (pre-existing): stale actor writes after scheduled events.** Every time-advancing action loaded its actor
document, advanced the clock (running scheduled callbacks), then saved its own copy. A callback that wrote the same
document in between was overwritten: an arrival, and in principle any expiry or settlement. Several actions also kept
a reference to a sub-object (a lot, the ritual, a study or research record, a project, the harvested remains) across
the advance.

The correction is one shared mechanism, `encounter.hold`. It saves each held document before advancing and refreshes
it in place afterwards, so the action's remaining deltas apply to the post-advance document. Each caller re-fetches
the sub-objects it took before the advance. Rules, costs and interruption semantics are unchanged.

Audit of every caller of `kernel.advance`:

| Time-advancing action | Held document before | Now | Can it span an arrival? |
| --- | --- | --- | --- |
| Timed item use (Leather Wax) | actor, consumable lot, treated lot | `hold` via `timed_activity`; both lots re-fetched | yes (reported) |
| Bound reservoir charge | actor, reservoir lot and balance | `hold`; lot and balance re-fetched | yes (reported) |
| Ordinary reservoir charge | actor, charge map | `hold`; charge map re-fetched | yes (same class, not reported) |
| Ritual continue | actor, ritual record | `hold`; ritual re-fetched | no: `ritual` requires stationary access |
| Activity, study, research, study training | actor; study and research records | `hold`; records re-fetched | no: stationary, or onboard strictly before arrival |
| Training, practice | actor | `hold` | no: stationary or onboard |
| Rest (per eight-hour block) | actor | `hold` each block, then a reload after a recovery effect ends | no: stationary or onboard |
| Project work | actor, project | `hold`; project re-fetched | no: stationary or onboard |
| Harvest | harvester and the remains | `hold` on both; remains re-fetched | no: both must be together at a place |
| Foreground travel | saved before advancing, nothing written after | unchanged | — |
| Meditation | reloads after advancing | unchanged | not a travel-restricted op |
| Round transition, kernel `advance`, delivery | no held document | unchanged | — |

The stationary-access rule already kept most actions off a moving journey. The correction makes the remaining ones
safe without changing which actions are allowed while walking.

**QA-P2-10 (regression from my QA-P2-04 patch).** `atlas.colocated` sent a single creature through the shared-travel
check, which requires a party. A creature is now always co-located with itself. This fixes solo self-escape and the
self-targeted thrown-dose check, which had the same flaw. Assistance between distinct creatures still requires
co-location.

**QA-P2-11 (pre-existing).** `host.next_step` now reads the waiting decision's prompt from its scheduled row when the
decision is player-visible. The turn result, an exact retry and a cold `look` all carry it. Other notices are not
projected. One M7 test that compared the boundary dict exactly now expects the added `prompt` field. The host contract
number is unchanged because the field is additive.

**Batch performance (Codex note).** The batch loop now uses one state read per action for both boundary checks. This
was not re-measured.

**Tests.** `tests/test_qa_p2_final.py` (9 tests) covers:

- wax and bound charging completing at the arrival second, with arrival kept, the lot consumed once, 1 MP conserved, exact retry and a trusted export and restore;
- the existing stationary refusals while walking;
- an interruption before arrival still rolling back;
- the shared `hold` keeping both pre- and post-advance deltas;
- solo self-escape (two draws, full pace, distance kept), with remote assistance refused before dice;
- the prompt through timed completion and ordinary advance, exact retry and cold look, with an unrelated notice kept private.

The kit verifier runs the recheck probe unchanged and requires each corrected outcome.

**Rules question, not changed.** Timed item application and both reservoir charges are allowed while walking. Rest,
activity and training are not. The correction makes the allowed ones safe, but whether they *should* be allowed while
walking is a rules decision for the player. Results: `integration-evidence-5/KIT-DELIVERY.md`.

## 11. Unified stop signal: QA-P2-12 to QA-P2-14 (independent report `e46fbef`)

All three findings were reproduced with Codex's `independent-evidence-corrected-4/shared_timing.py` (copied
unchanged). The corrections in sections 7–10 are unchanged.

**One approach for scheduling, interruption and completion.** `kernel.advance` now reports *why* it stopped early in
a single `stop` field:

- `decision`: a player decision is waiting;
- `pending`: a private consequence must settle;
- `continuation`: the per-call event budget ran out;
- `condition`: a caller-supplied `until` predicate, checked after each due event, says the activity can no longer continue.

The clock stops at the second of the event that caused it, and earned time is kept. Every timed consumer that
completes something gates that completion on `stop`, not on the public-decision flag alone. Completion means a roll,
a payment, a stage or spell gained, or a harvest. The action then resumes from the boundary after the stop is
resolved. The field appears only on an early stop, so uninterrupted receipts are byte-identical to earlier builds.

| Finding | Correction |
| --- | --- |
| QA-P2-12 (high, pre-existing) | Foreground `work_project` passes an `until` predicate that re-runs the same access check the work started with (`resources_for_work`) after each event. A closure, an inoperable facility or a revoked grant ends earned work at the event's second, with `stop: condition`. This matches queued work and the permit cap. Later work is refused until access returns. Paid inputs are untouched. |
| QA-P2-13 (medium, pre-existing) | Spell study, research stages, ritual payment and cast, and harvest defer completion and draw no dice on any `stop`. Earned credit is kept, and the next request after settlement completes once. Harvest can now resume with zero seconds left. The private task's payload is not added to the player result. |
| QA-P2-14 (low, pre-existing) | The rest receipt reports the committed post-clamp resources. |

Two related completion points were deliberately left unchanged and are in the backlog (`review/m8/BETA-BACKLOG.md`):

- a private stop inside a battle round's time transition (BB-03);
- rest-block recovery dice at an interrupted final second (BB-04).

The first touches the interrupted-round resume contract. The second needs a rules reading. Codex's `hold` cost note
(BB-06) is partly addressed: an interval with no due event now skips the save and reload. That shortcut exposed a
latent ordering fault in the section-10 rest correction: when a rest benefit ended, its effect was stopped and the
sheet reloaded before the in-memory reservation release was saved. The rest loop now saves, stops the effect, and then
reloads. No rule or number changed.

**Tests.** `tests/test_qa_p2_beta.py` (10 tests) covers:

- workshop closure before, at and after the end of the work interval, with exact retry, a trusted restore and refused resumption;
- study at a private boundary deferring the roll, refusing the next action until settlement, then learning with one roll;
- an earlier private stop keeping only earned credit;
- research deferring and then advancing its stage;
- a ritual paying and casting exactly once after settlement;
- the rest receipt, the sheet and the exact retry agreeing at an endurance expiry.

The kit verifier runs the shared timing probe unchanged and requires each corrected outcome. Results:
`integration-evidence-6/KIT-DELIVERY.md`.

## 12. Personal-beta live-play blockers (independent gate `fc3aa00`)

All three blockers were reproduced with Codex's `independent-evidence-personal-beta/beta_boundaries.py` (copied
unchanged, with the gate report and its evidence). Scope is limited to these three defects. Sections 7–11 are
unchanged, and so are the other backlog items.

| Finding | Cause | Correction |
| --- | --- | --- |
| QA-P2-12, portable workshop | The foreground stop check from section 11 re-ran only the station check. For a portable station, that checks the gear lot, not the place's local access. | The check now also applies the common local-access gate, used when the action starts, while the worker is at a place. Portable foreground work stops at the closure second with `stop: condition`. Queued work is unchanged. |
| QA-P2-15, exact-stop harvest | The section-11 deferral stored `done == seconds` at a stop on the final second. The remains validator required `done < seconds`, so the whole action rolled back. Introduced in section 11. | `done == seconds` is now a valid stored state: completed, awaiting settlement. Native writes and portable validation accept it, and `done > seconds` is still rejected. After settlement, the next request rolls once, adds no time, and records one attempt. |
| BB-03, interrupted combat round | The round transition branched on the public-decision flag. A private stop or an event-budget continuation fell through and opened round 2 early. | Any `stop` from the transition now uses the existing unfinished-round path. The round keeps its exact remaining seconds, and the next round opens only after every due event, public or private, has been processed. |

**Tests.** `tests/test_qa_p2_live.py` adds 6 tests. All six fail on the previous engine and pass now. They cover:

- portable foreground closure, with restore, exact retry and refused resumption;
- queued portable work as a control;
- harvest at a private stop and at a public decision on the final second: committed with zero draws, restore and exact retry, refused before settlement, one roll after, no further time, and no second harvest;
- validation rejecting work beyond the harvest's duration;
- a private stop at second 2 of a battle round: held with 4 s remaining through restore and exact retry, movement refused, then the decision at second 4 holds 2 s, then round 2 opens at second 6.

The kit verifier runs Codex's personal-beta probe unchanged and requires each corrected outcome. Results:
`integration-evidence-7/KIT-DELIVERY.md`.

## 13. AW-01: launch readiness and authored ancestry packages (independent gate `1954dc4`)

Reproduced with Codex's `independent-evidence-authored-world/authored_world_probe.py`, copied unchanged with the gate
report, the intake checklist and their evidence. Scope is limited to AW-01. The mechanical corrections in sections 7–12
are unchanged, and BB-09 stays in the backlog.

**Cause.** `scope.readiness` treated any starting choice carrying `m6_source` as unmapped. Every imported authored
ancestry carries `m6_source`, which is the pinned provenance the M8 ancestry runtime checks at creation. So a Dwarf
origin that the creator accepts was refused by `world-ready`.

**Correction.** For a starting ancestry that carries `m6_source`, or that uses one of the reviewed ancestry keys,
readiness now calls `ancestry.executable`. That function uses the runtime's own checks and selects or writes nothing:

- the source must be the reviewed one: key, version 1, SHA-256 and identity, the same check as character creation;
- at least one complete selection must be executable:
  - for a single package, it must have no unresolved trait;
  - for mixed heritage, at least two reviewed heritages must be present, one of which has no unresolved trait.

The other paths are unchanged:

- a legacy fixture ancestry follows the old rule;
- spells and gear follow the old rule;
- the baseline pin check still refuses content altered after install (`altered catalogue pin`).

A record that reuses a reviewed ancestry key without its source used to pass as a legacy fixture. It is now refused.

**Result.** Human, Elf, Halfling and Draconic are refused, naming the blocking trait (Human: `acclimation`), as the creator
already does. Dwarf, Orc, Beastkin and mixed heritage are ready.

**Tests.** `tests/test_aw01_readiness.py` adds 7 tests. Six fail on the previous engine; the seventh is the legacy-fixture
control, which passes on both. They cover:

- supported packages ready;
- blocked packages refused;
- the legacy fixture ancestry still ready;
- a package altered before install refused (`unreviewed ancestry source`);
- a reviewed key with its source removed refused;
- a package altered after install refused by the baseline;
- mixed heritage refused when no reviewed heritage can supply an executable package.

**Kit check.** Codex's probe asserted the defect: only the legacy control origin was expected to pass. The kit verifier
first runs it unchanged and requires that it stops only at the now-ready Dwarf origin, before any output. It then runs a
temporary copy that changes only that expectation, so that Human is refused and Dwarf and the control are ready. That
copy must complete Codex's whole staging and opening path: staging import, guarded expansion, a native Dwarf draft,
quest, route, private combat stop, portable crafting, journal privacy, restore and retry. Results:
`integration-evidence-8/KIT-DELIVERY.md`.

The intake checklist (`review/m8/AUTHORED-WORLD-BETA-INTAKE.md`) is Codex's and is unchanged. Its AW-01 paragraph
describes delivery `5316d0f`.
