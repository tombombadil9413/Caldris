# Corrected Phase 1 integration kit 3 (QA-P2-03 to QA-P2-08, consolidated pass)

- File: `Caldris-M8-Integration-Phase1-Kit-Corrected-3.zip` (immutable). Earlier kits are preserved unchanged in `../integration-evidence/` (`c59018a6…`), `../integration-evidence-2/` (`1af01c76…`) and `../integration-evidence-3/` (`3ac7c08d…`).
- SHA-256: `a98d9e5356fdeb44da39e651ed9ac22b37fdaa447d5707ca7ae09d4ebf4779d5`
- Runtime commit in the kit: `305ce9eeb0d427387022377172af75719e43faaa` on `m8-parallel-integrated` (tree `adeae946…`). Last engine-touching commit: `5dc212a`.
- The runtime tree excludes `spec/` and, new in this kit, the earlier kit archives, whose `.sha256` files remain. Each kit had nested every earlier one, and this kit would have been 130 MB. This is a builder fix only, and an identity check against the Git tree will show those archives absent.
- Full suites in a clean worktree at `8ed8ac1`: 679 tests OK on Python 3.12 and on 3.13. `8ed8ac1` has the same engine and tests as `305ce9e`, which changes only the kit builder and its start-here note. `gen_production.py --check` returns 0.
- Ledger regenerated: the nine QA-P2-08 rows changed status (six `tested`, three `mapped`), and no other row changed status.
- Kit verification on Python 3.12 and 3.13 is in `VERIFIED-py3.12.json` and `VERIFIED-py3.13.json`.
  - The verifier runs Codex's `independent_phase2_completion.py` unchanged and requires each corrected outcome: no batch commits across the decision at 599, 600 or 601 s; a traveler takes no zone exposure (0 draws, 0 HP); a voluntary spend leaves the reservation intact; Keeper charges 1 MP in 40 s; the dose projection is `{"mp": 12}`; no installed path is staged.
  - The earlier QA-P2-01/02 and seal probes still pass.
  - 117 scripted-face tests pass, including `test_qa_p2_consolidated`.
- Findings, causes, consumer audit and limits: `../INTEGRATION-REPORT.md` section 9.
- No `spec/`, no private campaign material.

Stopped for independent Codex retesting.
