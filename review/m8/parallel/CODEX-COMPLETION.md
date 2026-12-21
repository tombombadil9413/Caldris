# M8 Stream B candidate

Common source base `8d5e4b90328de7d43299d6b83750a85ab3ad021b`. Directive `839d133`. Tested engine revision `2812fa87ff6555358884396f1f41cb1ccf06ee20`. Delivery branch `m8-completion-codex`. Candidate development ran on schema 10 with the inherited M8.3 save format and 47-member runtime. The integration lead owns final layout and build numbering. Production remains on the accepted line and the campaign is inactive.

## Coverage and acquisition

| Family | At baseline | Stream B |
|---|---|---|
| Ancestry | 5 creator-selectable of 10, including Mixed Heritage. Four selectable rows have outstanding facets. | Tested native checks across all five selectable rows. Saved selections now revalidate the original origin allowlist. Dwarf and Orc opposition adapters pass exact source and Mixed Heritage controls. Their shared callers are pending. Five blocked packages stay blocked. |
| Enchantments | 13 of 100 executable on synthetic prebound gear | 14 executable on synthetic prebound gear. Forged Memory halves only qualifying ordinary heat wear, rounds the loss up, and leaves direct impacts, maximum durability and healing unchanged. A suppressed energized catalogue binding retains its personal load. Seven further source-pinned scope adapters are independently tested and await native circumstances. The remaining 79 have dependency classifications. |
| Consumables | 26 self-use programs out of 80 | 27 self-use or lot-targeted programs, including Leather Wax. Repair Resin additionally executes through a compatible native repair project with an authored input definition and a synthetic workshop. Three damaging throws have isolated consumers and await authenticated shared routing. 49 further rows remain staged. Six mapped doses still have partial facets. |
| Manufacturing and alchemy | 150 manufacturing plans and 75 of 80 formulas | Identical totals. Pinned plans now verify the projected manufacturing bill, outputs, facility, skill and work time before production. Full existing end-to-end manufacturing/formula tests cover every pin. Five formula rows remain staged. |
| Binding techniques | 100 independent staged records, no acquisition | Audited 100 exact source digests, independent technique IDs and bills, duration, DC, MP, aptitude, load, energy and inspiration dependencies. No new acquisition; prebound fixtures exercise effects only. |

[The row-level dependency and binding-bill audit](codex-ledger-delta.json) can be reproduced with [codex_ledger_delta.py](codex_ledger_delta.py). Claude still owns the generated shared ledger.

### Native transaction details

- **Leather Wax** uses the source's 10-minute application and 24-hour duration. It attaches to an individual accessible leather item, follows its lot through a transfer, survives verified restore, and reduces one ordinary rain wear event by two points with a zero floor. Duration and reduction are independent of dose quality. Premature application interruption rolls back and leaves the dose available. The existing pause operation preserves accrued production before treatment begins.
- **Forged Memory** consumes no charge and protects one compatible authored craft tool. New events enter through the existing private `damage_item` path. Each reuses the bounds of its matching ordinary or exposure category. Ordinary player wear requests cannot forge that cause. This covers ordinary heat wear projected by the DM, rather than passive environmental simulation.
- **Repair Resin** commits one dose with the project in the same transaction as the existing materials and retains the selected repair bill. It applies the exact 25% initial work reduction and +2 to the first completion check. Subsequent rework uses ordinary timing and checks. Eligibility is conservative: the pinned item profile must name inorganic metal, crystal or mineral, the repair must be ordinary, and the adjusted work interval must be representable in whole seconds. This implementation exercised a compatible seeded repair, not a new catalogue repair recipe.
- **Persistence** uses bounded optional lot/project document terms under the existing schema. Prior saves with absent fields retain their existing behavior. The combined build must disposition archive identity and fail-closed older readers before publishing a new portable release.

### Shared dependencies and decisions

- The scope adapters cover Duskweave, Quiet Sole, Rime Treads, Surefoot Sole, Winter Lining, Briar Guard and Lens of Appraisal. Their hooks prove the owned, active, source-pinned vessel and check family. The shared caller must attest the exact phenomenon or use and preserve strongest-only stacking.
- Area adapters cover Fire Burst, Freeze Burst and Starfire Ampoule. Their own transactions check all target declarations before rolls, require effective presence, and use individual authored resistance/quality damage through D08. Ordinary kernel routing currently refuses them. Claude must wire authenticated DM authority and pre-retry authorization.
- Rank and package state do not stand in for meaningful surroundings. Acclimation needs occupancy over time and a one-use state. Twilight sight, narrow passage, voluntary breathing and abrasion need actual state. Skipping one blocked trait would change the package.
- General sight, exposure and movement, triggered item reactions, and treatment consume the largest clusters of remaining rows. Workshops and bound MP cannot be enabled by converting authored notes into defaults. Three scrolls require the full Learned effect and inscription payment, and the two storage formulas require actual personal MP capture at final quality. [Shared interfaces](CODEX-INTERFACES.md) · [Decision queue](CODEX-DECISIONS.md)

## Adversarial evidence

[Stream B regressions](../../../tests/test_m8_stream_b.py) cover source revisions and projections, unapproved authority, wrong vessel, suppression and load, exact fractional input debit, insufficient materials rollback, interrupted applications, move/restore/replay, required work and scope exclusivity. Existing focused suites also exercise prebound charge budgets and frozen readers.

Independent verification on the common baseline found Animal Vigor accepted the sapient Elder Treant, and a malformed shove defender rolled the attacker's die before refusal. The second case preserved database state and logged no dice row. Both findings are owned by Stream A, with pin, severity and expected behavior recorded in the interface notes. [Reproduction output](evidence/baseline-reproductions.json)

On the separate Stream A checkpoint `44cf6e512d69398af4db567822e9065671c1d336`, the Elder Treant cast was gated before effects and the malformed shove consumed zero draws. Animal Vigor remains staged on that checkpoint. [Independent Stream A retest](evidence/stream-a-44cf6e5-retest.json)

## Local benchmark

The branch runtime fingerprint is `84e60362180764a3f3ed811794b8426e11aa11dcf66687df57d31cd47fd7ac3c` (47 members). Sixty samples per operation, Python 3.12.14 and SQLite 3.53.1. The fixtures used 20 or 10,000 unrelated characters and the same number of future events. Fixtures and per-sample resets were outside timing. Both fixtures verified that unrelated documents and future events were untouched.

| Transaction | Median / p95 at 20 | Median / p95 at 10,000 |
|---|---:|---:|
| Leather Wax application | 11.01 / 21.73 ms | 8.23 / 15.06 ms |
| Forged Memory wear | 10.43 / 19.95 ms | 8.94 / 15.48 ms |

Measured during regression activity on the same host, so the difference between fixture sizes should not be read as a speedup. Neither run measured ChatGPT host, device, or cross-conversation performance. [Benchmark data](evidence/local-benchmark.json)

## Regression results

Both full runs used `python -B -m unittest discover -s tests` against runtime and test revision `2812fa87ff6555358884396f1f41cb1ccf06ee20`. The focused run used `PYTHONPATH=.:tests python3.12 -B -m unittest test_m8_stream_b`.

| Run | Results | Warning output |
|---|---|---|
| Python 3.12.14 full | 508 passed in 697.004 s | 0 unclosed-connection warnings. [Log](evidence/full-py312.txt) |
| Python 3.13.5 full | 508 passed in 727.018 s | 24 unclosed SQLite connection warnings. The existing suite's Python 3.13 evidence also reports this class of warning. [Log](evidence/full-py313.txt) |
| Python 3.12.14 focused | 10 passed in 15.726 s | 0 warnings. [Log](evidence/focused-py312.txt) |

Source and mapping audits passed with `python -B review/m8/gen_production.py --check` and `PYTHONPATH=. python -B review/m8/parallel/codex_ledger_delta.py | cmp - review/m8/parallel/codex-ledger-delta.json`. Worktree diff is confined to the assigned runtime, item/production/ancestry tests, and Stream B evidence. Stream B has no production promotion or combined-gate result. The final integrated gate remains a separate deliverable after both streams are ready.
