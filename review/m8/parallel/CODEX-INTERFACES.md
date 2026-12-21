# Stream B shared interface requests

Baseline `8d5e4b90328de7d43299d6b83750a85ab3ad021b`. Requests are for Claude to disposition and wire. Existing Stream A ownership applies.

## B1 — DM authority for thrown consumables

Request `professions.dispatch(db, action, aid, slot, rng, *, dm=False)` with the authenticated kernel flag. Also require DM authority in the transaction's pre-replay predicate when a `use_item` action contains an area declaration, following existing item scope precedent. No request boolean grants authority. Stream B owns pinned dose terms, exposure preparation and use, calls the shared area harm validation and damage path, and stores no additional tables. Proposed declaration is a named impact point, measured throw distance, unique present exposed targets with measured impact separation, evidence and predeclared D08 harm, and bounded exclusions with reasons. Fixed AGI/VIT resistance DC and half damage stay source-owned. Validate authority, all geometry, harm eligibility and the active action before any roll, inventory debit or damage, including later targets. Details and adversarial cases will accompany the implementation.

## B2 — Opposition and environmental provenance

Request a defender-only typed scope on the existing maneuver declaration. Validate both sides before either roll. For Dwarf Grounded Stance require actual shove displacement while on solid ground, not a rote bonus on all shoves or grapple. The source does not authorize applying the Orc ordinary-impact involuntary grip-loss bonus to every intentional Disarm maneuver. A future grip-loss consumer should distinguish the two. Pass native cause to a Stream B ancestry scope guard. Keep active-check scopes on the existing DM-only path. Separately support typed circumstances for environmental heat/cold, footing, footsteps, and visual concealment; free-text checks or sight-dependency alone cannot attest those causes.

## B3 — Defensive item and dose triggers

Request shared pre-roll hooks for a sight-dependent attack against an eligible Mirror Guard bearer, and for magical fear/confusion resistance against Clear Thought. Neither changes the approved Deflection Band path. Validate exact worn vessel, Kindled eligibility if any, usable charge, true native trigger and reaction availability before spending or rolling. Windlift and Fallcatch require a single typed ordinary/uncontrolled fall lifecycle; an arbitrary trauma labelled fall cannot stand in for beginning and landing. Thermal Shunt remains gated. No shared schema change is requested for this tranche.

## B4 — Durability and repair treatment

Stream B proposes specific `ordinary_heat` and `ordinary_rain` events on existing item wear, with the same damage bounds as incidental exposure. These are explicit cause declarations on the existing wear path, not a new environmental hazard simulator. Leather Wax can use a per-lot expiry stamp that follows the physical lot, and expires by comparison to world time. No SQL tables required. Preserve older reader layouts via the consolidated build/version disposition. Repair Resin needs a qualified inorganic ordinary repair and persistent evidence that it was consumed for this repair. Keep distinct from any fixed-facility or rent policy.

## B5 — Implemented Stream B adapter signatures

- `ancestry.opposition(db, actor, claim, skill, attribute, *, cause)` returns the existing `(bonus, advantage, applied)` tuple. Accepts exactly the Dwarf solid-ground displacement or Orc ordinary-impact grip loss cause/purpose pairing. Restores the origin-eligible package, including Mixed Heritage, and rejects source substitutions. Claude owns the opposed roll call site and the typed cause. Pair with other author-approved scope contributions through the existing shared resolver policy.
- `bindings.scoped_candidate(db, actor, lot_id, ref, purpose, *, cause)` returns the existing item scope dictionary for seven exact rows. The native caller establishes the higher-level circumstance and actual use first. The adapter proves immutable source, item ownership, health, count, energy, suppression, aptitude and vessel form. Both claimed purpose and trusted cause must agree. The candidates lack saved prebound mappings pending cause and compatibility handoff. A claim cannot make a staged effect attachable.
- `professions.dispatch(..., dm=False)` has the gated area path. `area` accepts `point`, `distance_m`, `exposed` and optional `excluded`. Each exposure has `target`, `basis`, `separation_m`, `harm`. Each exclusion has `target` and `reason`. The adapter uses current effective presence, authored range/radius/attributes/DC, source damage dice, quality before resistance and D08, and one action/dose. No stored feature or separate payload authority. The kernel must forward `dm` and require it before returning exact retries. Keep those three source rows staged until the actions run through the production transaction.
- Existing wear events retain their bounds. `wear_item` can now carry optional `cause` (`ordinary_heat` or `ordinary_rain`), only with `ordinary` or `exposure`. If desired for independent DM durability events, add the same optional field to the existing `damage_item` wrapper in the shared kernel. No way for the profession action to modify another owner's equipment.

## B6 — Incidental wear authority amendment

B5's optional player-operation cause was replaced. The existing DM-only `damage_item` already forwards its `event` to the owned durability handler. That path accepts `ordinary_heat`, `ordinary_rain`, `exposure_heat`, and `exposure_rain`, inheriting the corresponding `ordinary` or `exposure` bounds. Ordinary player `wear_item` refuses all four, so a request cannot relabel an impact or forge a trusted cause. No kernel handoff is needed for this family.

## B7 — Independent baseline reproductions for Stream A

Exact tested base `8d5e4b90328de7d43299d6b83750a85ab3ad021b`. See [reproducer](reproduce_stream_b_baseline.py) and [output](evidence/baseline-reproductions.json).

1. **High · Animal Vigor eligibility.** A legal Learn/cast fixture targeting the sapient Elder Treant created a live effect and spent 4 MP. Reject unqualified recipients before any costs or effects. Wolf is the positive control. Keep marginal categories under Q-M83-03 until ruled. Stream A owns this spell and its native caller.
2. **Medium · malformed opposition draws from the live RNG.** Invalid defender terms in a shove rejected the transaction after one attacker draw. State, stamina and dice records rolled back. Prepare and validate both term objects, attributes, skill, bounded modifier, scope and feasibility before either draw. Add a zero-draw assertion on a malformed second participant, alongside a paired successful control. This also applies to B2's proposed ancestry hook placement.
