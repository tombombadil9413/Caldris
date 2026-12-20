# M8D tranche 3 handoff

Directive `bd626f4e07a8b3c117bf131fa1432920e1c2f9b2`. The independent implementation is `d815ea4`. The production comparison at fetch was `e043ad4c436794a44a24906d8d9078c187a5eb68` (runtime `48dfee1`). That comparison includes the rider/venom change at `5b494fb` and the terminal-life change at `48dfee1`. Claude owns the native shared resolver, life, timing, character and production files. This delivery is on `m8-enchantments` and applies no production merge. No campaign or milestone gate was activated.

## Detached replay

Replay the complete isolated sequences in a fresh detached worktree:

```sh
git worktree add --detach "$replay" e043ad4
git -C "$replay" cherry-pick --no-commit 6dd8ebf dc1b836 b2d5a91 3a47dca d815ea4
git -C "$replay" diff --cached --check
(cd "$replay" && python3.12 -B -m unittest discover -s tests)
(cd "$replay" && python3.13 -B -m unittest discover -s tests)
```

Replaying the ancestry tip alone raises a modify/delete conflict because Claude's tree does not contain its isolated base files. Replaying its implementation commit `b2d5a91` first resolves that dependency without editing shared files. The full sequence applied cleanly. The equipment patch touches the attack and typed mitigation paths. It leaves the pre-RNG injury check ahead of action consumption, and the upstream turn/lifetime, venom settlement, movement, terminal cleanup, perk, and portable branches in place. Tests exercise these existing consumers alongside the candidate files. Ancestry runs through the isolated adapter; the creator and portable layout still await Claude's runtime integration.

The new [native terminal replay test](../../../tests/test_m8d_replay.py) uses both weapons' bindings on one actual lot. The pinned wraith takes a single radiant rider plus reduced mundane damage and becomes destroyed. The construct receives only mitigated physical damage and becomes a wreck. Misses, repeated terminal attacks, survival timers, exact hit/award receipts, duplicate rewards and trusted save restoration are checked. The test runs on the detached combination and is intentionally skipped on the older isolated branch, which lacks R-M8-10.

## Item contract response for Claude

[Isolated programs](../../../authoring/m8d_item_programs.py) and [tests](../../../tests/test_m8d_candidates.py) specify proposals for exact lot, source revision and canonical digest, capacity/load, operation eligibility and event identity. `prepare` projects a trait scope or an intent from native-supplied facts. The tests pass local fixture-approved vessel refs/positions and project energy by exact lot and binding identity. They do not submit a scope or spend/activate an item in the native engine. The shared entry points must own the cause, use the live inventory and energy projection, verify authority and act in the same transaction.

| Program | Native consumer and required integration |
|---|---|
| Steady Heart | Wight's pinned innate supernatural fear through the resistance consumer. The cause must be raised by that native ability, never by generic fear prose or a player-supplied field. Pass the returned exact M8C scope to the common resolver. Use source and purpose for duplicate grouping so two identical lots cannot give +4, but retain full energized load from both. |
| Deflection Band | One incoming physical attack, before its roll, using the bearer’s reaction opportunity. Apply +2 to physical Defense for the exact attack. A legal miss does not refund a charge or reaction. No effect on a generic magic-resistance contest. |
| Thermal Shunt | One eligible fire component identified before damage, then project `resistant` once into shared D08 mitigation after applicable DR. No second halve beside another resistance. Bind to a unique component key even when two fire components occur. |
| Ward of the Last Breath | A newly entered, stabilizable dying transition on a living bearer. No reaction cost, no HP restore, no effect on an instantaneous death, wreck, destroyed state or already-processed transition. The native life operation closes the survival timer. |

For reaction and automatic triggers, the intent uses `(event ID, bearer ID, source ID)`. One transaction must settle the authoritative event receipt, reaction (when needed), exact projected per-lot energy debit and effect. Repeated claims by swapping a lot keep the same event/source key. Existing receipt retry must return the recorded outcome. Lifetime is the check, attack, component, or transition itself. Continue to use D10 charge projection and distinct storage. Both reaction rows start empty and recharge sequentially at 8 hours per charge (max 3); Ward starts empty and recharges at 24 hours (max 1). One charge when used. The shared owner must verify the intact/inactive conditions and auditable once-use registry. No session-local trigger lock qualifies.

Before native activation, run an integration fixture using a verified wearer, an eligible perk and ancestry package, an active spell and dose, and a valid claimed item on a compatible check. Include source-specific scope exclusions, independent expiry and unrelated-skill refusals. A Steady Heart Wight-fear control compares the same skill, die and DC with zero, one and two independently energized items and includes Unkindled allowed use, stowed, broken, foreign and suppressed lots. If selected spell and dose offer the identical capability, count only the strongest under R-M8-07(d) while preserving all lifetimes and load. Use separate compatible effects for the addition control. Exercise a failed allowance or wrong component before RNG, stamina or charge change; restore each exact event receipt. These mixed native cases are still blocked on the runtime ancestry resolver and item hooks.

## Remaining effect audit

The [100-row matrix](matrix.csv) retains both effect and technique readiness, exact source SHA-256, original capacity/load/timing/bill and explicit remaining native dependency for every staged row. There are 10 native effects exercised on prebound fixtures, 4 isolated candidates within the 90 staged effects, and 100 staged techniques. The columns reproduce from the original catalogue plus the pinned reviewed mappings. Eleven-family audit:

| Family | Next dependency |
|---|---|
| Weapon hit/penetration, armor/resistance | The 10 mapped effects exercise these two families. Ghost Edge is an event family: a sight-dependent first melee attempt must be keyed per attacker/target across weapons, and remain consumed through the same unresolved encounter. No live history holds that meaning yet. |
| Scoped checks | Native shared item-lot bridge and exact context/provenance for each of the 17 rows. Forged Memory remains in the object family since it needs actual heat provenance on durability events, distinct from generic exposure. |
| Reactions/triggers | Three isolated item intents above. Other rows need their exact sight, magical confusion, falling duration or timing conditions. Standalone activation has no reaction budget or event identity. |
| Bodily state | R-M8-10 supplies terminal gating; it does not supply the authored breath, rest, physiology or specific healing/life treatment facets. |
| Senses/light/illusion | Requires bounded light, geometry, disclosure, directed query or concealment support with the particular authored limitations. |
| Targeted abilities | Requires native activation, target/range and authored opposed or release effect. Spell inspiration does not authorize substitution. |
| Authored objects/environment | Requires consequential object state, scope and precise clocks, amounts, or environmental provenance. Forged Memory also needs ordinary heat distinguished from impact, other exposure and repairs. |
| Movement/gates | Creature mode/round timing does not implement wearer movement, vehicle wind or paired anchor geometry. |
| Spatial containers | Native ordinary nesting cannot represent the authored space, limits, mass exception and nested-spatial ban. |
| Reservoir storage | Exact transfer and rate are source-backed, while shared storage layout and open decision handling still gate the new capacity. |

## Fixed facility and reservoir handoff

[Detached fixed-facility module](../../../authoring/m8d_fixed_facility.py) validates explicit type/place revisions, operational state, qualified grantor and date interval, capability/grade/batch limits and separate active-slot contention. It computes eligible elapsed work at a trusted interruption boundary. It keeps authorization independent of ownership. The only `bench` capability outside the authored eleven is explicitly allowed for the existing test fixture. The owning transaction still needs indexed reservation insert/release, real world presence/access and exact timed event, D12 consent/settlement, pinned recipe and vessel resolution, restore validation, and receipt semantics. No default policy, persistence or economy was added.

First native test sequence when ownership and schema are confirmed: use the existing synthetic Keen Edge recipe and fixed bench, separately granted to the maker. Prove a wrong venue, false access or expired grant and a second simultaneous claim cannot debit. Start with one exact 0.050000 kg quartz and 2 MP debit. Earn 1,800 seconds, revoke access, export, reload and regain access; earn the remaining 5,400 seconds. Deny finishing while away or while the station is inoperable. Allow one reviewed completion and one installed binding. Retry the exact successful receipt. Test its original portable synthetic bench control separately. Paid tenancy needs its own reviewed fixture and D12 settlement.

Reservoir I/II stay staged, including base vs added capacity, consent/compatibility, cap reduction and involuntary loss. A fixture should attempt three MP with an interruption at 179 seconds and show two MP leave the donor and enter storage, preserving the legacy focus balance/rate. Follow with exact restore/retry and legal lot transfer; check off-lot/foreign, Unkindled and incompatible donor refusal, capacity boundaries, spell/Alchemy consumption, suppression/breakage and explicit cap reduction policy. The fixtures for open alternatives need reviewed dispositions; they cannot be treated as implementation outcomes. Q-M8D-01–03 and Q-M8-12 remain pending, including the non-venom out-of-turn lifetime question. Issues #3 and #5 stay open.

After shared integration, a host kit should identify the exact combined runtime, engine build/layout, synthetic DB, trusted archive receipt, installer/verify commands and public/DM projection expectations. It should exercise a real ancestry selection, legal perks, verified bound gear, creature lifetimes, and the fixed workshop only if accepted. It is for a separate ChatGPT verification. No private campaign fixtures or changes to the QA branch, PG archives or M11 are included.

## Recorded verification

- The full detached production/ancestry/M8D combination at the replay above passed **401 tests** on Python 3.12.14 in 253.683 seconds and **401 tests** on Python 3.13.5 in 250.217 seconds. Python 3.13 emitted SQLite connection `ResourceWarning` messages. [3.12 output](tranche3-full-py312.txt) · [3.13 output](tranche3-full-py313.txt)
- On the isolated branch, seven candidate tests passed per interpreter; the R-M8-10 native replay test skipped there and ran on the detached combination. [3.12 output](tranche3-isolated-py312.txt) · [3.13 output](tranche3-isolated-py313.txt)
- The published M8.0 synthetic seed fails trusted restore on the current production reader, even without the candidates, starting at `3a0e9bb`. The M7.2 control restores. The original M8.0 reader also restores the same frozen seed. Checkpoint/restore compatibility is a separate outcome from the full test suite. [Reproducer and repair proposal](LEGACY-RESTORE-FINDING.md) · [Issue #17](https://github.com/tombombadil9413/Caldris/issues/17)
- The matrix regenerated byte for byte on the isolated branch and the replay. On the detached combination, the local benchmark measured 100 attack-path and SQLite-statement samples per scenario after 20 warm-up observations. Conditional combat scenarios ranged from 9.300 to 12.174 ms at P95 on Python 3.12.14 and SQLite 3.53.1, alongside the full test runs. It excludes top-level commit, CLI and ChatGPT. [Benchmark code](benchmark_weapon.py) · [Recorded result](tranche3-benchmark.json)
- Production advanced to `2e405b0` during this work with a decision-register-only change approving a separate controlled alpha. The runtime compared here is the same. The controlled-alpha directive at `476eb8c` assigns its build and portable candidate to Claude and calls for independent verification; issue #17 applies when reusing the frozen M8 seed. New compatible synthetic state and historical-reader repair are separate possible release tasks. No alpha kit is claimed by this tranche.
