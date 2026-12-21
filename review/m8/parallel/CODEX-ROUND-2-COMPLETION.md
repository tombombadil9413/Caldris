# M8 Round 2 Stream B

Directive `6f6bd7c179b3b0e51f5d7a06a502bb5a2f199571`. Approved rulings `9f13ff7731e39b3b961b16d92774a9c6a01261be`. Starting branch `7e247722534b3d510b76836fa168fb672d7edbea`. Tested runtime and test revision `5a182bc942532a2b1552b94d586c5011876d041c`. Development stayed on `m8-completion-codex`. The inherited ordinary save still uses schema 10, with runtime fingerprint `957e1900c829030c3b45aaaedf3d1d404deda48fc6e07e5c0d0c4295abf7a9e5` across 47 members. That identifies the test runtime and is not a new approved portable layout.

## Coverage and limits

| Ruling | Exercised on this branch | Remaining for integration or review |
|---|---|---|
| B1 fixed workshops | Named permit, current place/revision and exact capability, independent slots and batch limit. Started, worked, finished, renewed permissions, settled exact expiry and revocation, and refused a competing or foreign grant before debit. Original Dagger manufacture also completed at a synthetic fixed forge. | Apply the proposed three-table migration and audited checkpoint on Claude's shared layout. Expose workshop administration to authenticated DM action only. Wire place closure at its actual event. This branch administered fixtures directly inside transactions. No paid permits were authored. |
| B2 binding acquisition | The original `binding.keen_edge@1` can be learned separately and installed on `weapon.dagger@1` via the authorized synthetic fixed bench. It consumes 0.05 kg quartz and 2 MP once, works 7,200 seconds at DC 10, preserves base item quality, and retries without double installation. | Only that exact pairing has reviewed facility and vessel terms. The other 99 binding techniques retain their original staged source and bills pending compatible pairing review. There is no private campaign station or acquisition. |
| B3 reservoirs | Two source-pinned prebound effects support a strongest bound compartment up to +10 alongside unchanged base storage. Quoted draws are compartment-specific. Actual own-lot donor charging was exercised with the terminal dispatcher capability enabled in a test. Transfer and verified save restore conserved stored MP, and reducing capacity quarantined excess without refilling it after repeated draws. | Authenticate terminal timing at the shared kernel and use the compartment quote/spend in spell payment, with authorized cross-owner permissions if available. Reservoir Keeper needs the source-backed shared perk facet. Both acquisition techniques need reviewed focus/facility pairs. |
| B4 captured-energy doses | Mana Crystal and Mana Elixir pin the exact authorized terms. Reserve personal MP proportional to the highest reachable quality and batch, charge ordinary recipe MP separately, refund unused reserve on resolution, and pin paid stored mana to the actual final output. Tests exercised manufacture, transfer, use, replay refusal and audit under a synthetic shared capability. | Shared free-MP ceiling and regeneration must account for project and ritual reservations. Enable only after verification of that shared lifecycle. |
| B5 scrolls | Original Light, Gust and Alarm remain pinned and retained. | Explicit numeric inscription MP and full Learned spell effects remain required. Neither their costs nor their effects were approximated. |
| B6 temporary VIT | Endurance Elixir adds exactly +2 effective VIT, strongest-only, with quality-scaled duration. Fixture application preserved current pools. Reconciliation after removing the last effect clamped HP to its ordinary ceiling. | Wire both expiry and explicit effect removal with the existing actor lifecycle, including in-flight timed activity. The test explicitly drove reconciliation. |
| B7 item scopes and reactions | Existing seven exact scope adapters have gated native definitions. Mirror Guard and Clear Thought now have separate pinned charged-reaction consumers. Tested exact eligibility, charge use, allowed causes, insufficient-charge and wrong-trigger refusal. | Claude's shared check and attack consumers must preserve strongest-only stacking, apply disadvantage, and spend the reaction before the roll. The three area throws and ancestry opposition remain available as isolated adapters pending combined native verification. |
| Ancestry and treatment | Added source-exact Draconic abrasion reduction, Elf ordinary dim-light range, and Riverborn voluntary breath-duration adapters. The creator still refuses unsupported packages until the corresponding consumers are active. Tested Mixed Heritage does not inherit unselected traits. | Actual lighting, ordinary abrasion and native voluntary breath lifecycle. Halfling passage geometry, Human residency and one-use acclimation, and typed wound identity/feasibility for Field Clot, Renewal Salve and Regrowth Elixir remain gated. |

## Evidence

The fixed forge probe used the original `recipe.weapon.dagger@1`, two products, and precise sale subunits. It refused a foreign permit before revision advance and verified that the public result omitted the permit ID. [Reproduction](verify_round2_fixed_forge.py) · [Result](round-2-evidence/fixed-forge.json)

Re-ran the two Round 1 shared defect probes on exact Stream A base `271e3b7486908a33f8151d663283881663b82a31`. Animal Vigor remained gated for the Elder Treant. A malformed second opposition participant produced zero draws, zero retained state changes and no dice record. [Independent Stream A evidence](round-2-evidence/stream-a-271e3b7.json)

Sixty local samples per operation under Python 3.12.14 and SQLite 3.53.1. Record counts and future-event states were verified unchanged. Measurements ran concurrently with regression work. The reserve quote is an in-process calculation and the fixed binding start is a committed transaction. [Benchmark procedure](benchmark_round2_b.py) · [Raw timings](round-2-evidence/local-benchmark.json)

| Local benchmark | p95 at 20 unrelated actors/events | p95 at 10,000 unrelated actors/events |
|---|---:|---:|
| Fixed-workshop Keen Edge start | 17.360 ms | 16.725 ms |
| Bound reservoir quote | 2.416 ms | 1.592 ms |

[Shared interface notes and readiness gates](CODEX-INTERFACES.md) · [Decision queue](CODEX-DECISIONS.md) · [Proposed shared migration](ROUND2-FACILITY-SCHEMA.sql)

The combined build must keep the prior portable layouts and migrations #17/#18, rerun authenticated entry points and negative restore controls, and publish its one verification kit after merge review. Production and the campaign remain at their prior authorization state.

The exact prior Round 1 runtime at `7e24772` refused a verified save containing a paid bound reservoir lot with “missing or unexpected fields” and created no destination. The current runtime restored the same verified bytes. [Reader probe](verify_round2_reader_isolation.py) · [Reader result](round-2-evidence/reader-isolation.json)

## Regression results

Both full suites ran `python -B -m unittest discover -s tests` at code pin `5a182bc942532a2b1552b94d586c5011876d041c`. The focused run used `PYTHONPATH=.:tests python3.12 -B -m unittest test_m8_round2_b`.

| Suite | Result | SQLite connection warnings |
|---|---|---|
| Python 3.12.14 full | 516 passed in 718.633 s | 0. [Log](round-2-evidence/full-py312.txt) |
| Python 3.13.5 full | 516 passed in 733.033 s | 24. [Log](round-2-evidence/full-py313.txt) |
| Python 3.12.14 focused | 8 passed in 14.169 s | 0. [Log](round-2-evidence/focused-py312.txt) |

Both generation-pin and whitespace checks passed. The Python 3.13 warning class predates Round 2 and remains visible in the log.
