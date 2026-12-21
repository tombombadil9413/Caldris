# M8.2 limited-use consolidation (production)

Approved by Nathaniel ([DECISIONS.md e41bc8b](../../DECISIONS.md), "M8.2 — corrected limited-use lifecycle acceptance"). Assigned in `spec/NEXT_CLAUDE_M82_SHARED_PRIMITIVES.md` phase 1 (929ef84).

## Result

| Item | Value |
|---|---|
| Production head | merge `35fa83ce1d2ce0d4bc3f7546c7183337c81490ae` on `m8-catalogues`, plus this documentation commit |
| Parents | `929ef84` (approval and assignment docs, on production `786b15d`) and reviewed delivery `b3978874b8839d14a2631ce963de782badec6600` |
| Runtime | byte-identical to approved pin `e7ab3f82e5d49104328da0649364ab31d29b3328`. Only `DECISIONS.md` and the new spec differ from the delivery. |
| Identity | build `6.0-master-M8.2`, schema 9, fingerprint `304b1fb658d9ec2f419bba9d4e623d6830fcb2bf8a8ae5deef8d6f3db6d681b8`, 45 members ([runtime-identity.json](m82/runtime-identity.json)) |
| Merge | clean, no conflict, no force push, no deleted branch, no archived artifact changed |
| New runtime changes | none |

## Readiness (regenerated ledger)

- **Perks:** 76 complete (72 purchasable, 4 prerequisite-locked), 11 partial, 38 pending, 25 blocked.
- **Enchantments:** 13 prebound executable, 87 staged. All 100 binding techniques staged.
- **Spells and ancestry:** unchanged.
- **Ledger:** `ledger.json` regenerates byte-identical at the merged head. `summary.json` differs only in `parent_commit`. `gen_production.py --check` exits 0.

## Reconciled documents

- [STATUS.md](STATUS.md) header: the new baseline. The M8.1 baseline moves to "earlier".
- [M8C-SHARED-CONTRACT.md](M8C-SHARED-CONTRACT.md) v3 records the limited-use lifecycle: scope identities and boundaries, defeat history, audit, the cohort-scoped interpretations, the schema 8→9 migration with the #17 and #18 behaviour, and the still-blocked C-codes.
- [M8D-SHARED-CONTRACT.md](M8D-SHARED-CONTRACT.md) v4: no item interface changed. Item charges stay on lot records, and item saves upgrade through the same verified restore.

## Post-merge evidence

**Reused from the reviewed delivery:**
- 480 full-suite tests per interpreter ([M82-MIGRATION-FIX.md](M82-MIGRATION-FIX.md));
- ChatGPT's 88/88 ordinary-lifecycle assertions and 110/110 focused correction assertions.

**Targeted controls at `35fa83c`:**
- **#18 native migration.** `reproduce.py` passes at production ([reproduction-production.json](m82/reproduction-production.json)). On each path (active guard, managed battle, and continue/restart/close), the inherited M8.1 save is built by the original reader. After the genuine close, validate, export, verified re-restore and exact retry pass, and the next encounter starts at `[2,…,1]`.
- **Focused suites.** 156 tests OK on Python 3.12.3 (0 warnings) and 3.13.18 (18 `ResourceWarning` lines from test-harness connections) ([focused-py312.txt](m82/focused-py312.txt), [focused-py313.txt](m82/focused-py313.txt)). They cover:
  - limited use, including the inherited paths;
  - use identity;
  - the frozen M8.1 seed upgrade and the prior-reader refusal;
  - perk tranche, perks, item consumers, QA-006/007, creatures, production, portable, and ancestry runtime #17.
- **Fingerprint.** A restored inherited save re-exports at the merged head under `304b1fb6…`, 45 members.

## Limits

The limited-use lifecycle and its interpretations are accepted for this cohort only, not as blanket rules. Prior readers refuse schema 9. This is not formal M8 acceptance, M9/M10 or M11, and activates no campaign.
