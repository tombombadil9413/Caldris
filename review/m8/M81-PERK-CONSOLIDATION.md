# M8.1 perk-tranche consolidation (production)

Approved by Nathaniel ([DECISIONS.md e8900c7](../../DECISIONS.md), "M8.1 — original perk tranche acceptance"). Assigned in `spec/NEXT_CLAUDE_M82_LIMITED_USE.md` phase 1 (5342925).

## Result

| Item | Value |
|---|---|
| Production head | merge `29bb50242bef1f0c5ea4e7d177169b27a347e43f` on `m8-catalogues`, plus this documentation commit |
| Parents | `5342925` (approval and assignment docs) and reviewed delivery `4ac5c94c88fdd37375585413b34cac5c9ea9336d` |
| Runtime | byte-identical to approved pin `994719b83b742da7a1abe5115149764068b21990`. Only `DECISIONS.md` and the spec differ from the delivery. |
| Identity | build `6.0-master-M8.1`, schema 8, fingerprint `8c492e2c574e6f36ff8291fde8d8f5d37a0e3799adbbb0eb93ad8b9034c47b62`, 43 members ([runtime-identity.json](m81-perks/runtime-identity.json)) |
| Merge | clean, no conflict, no force push, no deleted branch, no archived artifact changed |
| New runtime changes | none |

## Readiness (regenerated ledger)

- Perks: **66 complete** (60 purchasable, 6 prerequisite-locked), **13 partial**, **50 pending**, **21 blocked**, of the original 150 rows. Rows, pins, minima, costs, aptitude and graph unchanged.
- Enchantments: 13 prebound executable (7 tested, 6 mapped), 87 staged. Binding techniques: all 100 staged.
- `ledger.json` regenerates byte-identical at the merged head; `summary.json` differs only in `parent_commit`. `gen_production.py --check` exits 0.

## Reconciled documents

- [STATUS.md](STATUS.md) header: the new baseline and counts.
- [M8C-SHARED-CONTRACT.md](M8C-SHARED-CONTRACT.md) v2: the native effect registry, purchase/refusal/respec, journey `perk_pace`, and the accepted interpretations scoped to these perks.
- [M8D-SHARED-CONTRACT.md](M8D-SHARED-CONTRACT.md) v3 stays current: no item interface changed.

## Post-merge evidence

The unchanged full regression is reused from the reviewed delivery (455 tests per interpreter, [M81-PERK-TRANCHE.md](M81-PERK-TRANCHE.md) §7), as are ChatGPT's 94/94 independent assertions on the exact runtime.

Targeted post-merge controls at `29bb502`:
- 129 tests OK on Python 3.12.3 (0 warnings) and 3.13.18 (14 `ResourceWarning` lines, test-harness connections): perk tranche, perk purchase and respec, item consumers (Steady Heart, Deflection Band, Ward), QA-006/007, creatures and #17, production, ancestry runtime ([focused-py312.txt](m81-perks/focused-py312.txt), [focused-py313.txt](m81-perks/focused-py313.txt)).
- Prior reader: a save made on production `84e72b7` (runtime `5088dbd7`) passes verified restore, validation and one turn on the merged head.
- Travel pin: a save made at the merged head with a Long Haul journey in progress exports under `8c492e2c`, restores, validates and continues.

## Limits

Prior readers fail closed on saves holding newly executable perks; reverse compatibility is not promised. The accepted interpretations apply to these perks only. This is not formal M8 acceptance, M9/M10 or M11, and activates no campaign.
