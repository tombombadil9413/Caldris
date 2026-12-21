# Corrected Phase 1 integration kit 4 (QA-P2-09 to QA-P2-11)

- File: `Caldris-M8-Integration-Phase1-Kit-Corrected-4.zip` (immutable). Earlier kits are preserved unchanged in `../integration-evidence/` to `../integration-evidence-4/`.
- SHA-256: `b4af085e3e97b0b8d98c44c97a92100c798f9091f8f5f2bd629c48e04c7c31dc`
- Runtime commit in the kit: `80fbc7c9480ffb5037ddbf58bb2d51893924f858` on `m8-parallel-integrated` (tree `d1a3c300…`). Last engine-touching commit: `3716efa`.
- The runtime tree excludes `spec/` and the earlier kit archives; their `.sha256` files remain.
- Full suites in a clean worktree at `80fbc7c`: 688 tests OK on Python 3.12 and on 3.13. `gen_production.py --check` returns 0.
- Ledger regenerated: no status changes. Two rows gained test references.
- Kit verification on Python 3.12 and 3.13 is in `VERIFIED-py3.12.json` and `VERIFIED-py3.13.json`.
  - The verifier runs Codex's `independent-evidence-final/recheck.py` unchanged and requires each corrected outcome: wax, bound charge and ordinary advance at the arrival second keep the arrival through a trusted restore; one MP moves; solo self-escape restores full pace with distance kept; the decision prompt reaches the turn and a cold look.
  - All earlier probes still pass.
  - 126 scripted-face tests pass, including `test_qa_p2_final`.
- Findings, causes, the audit of every time-advancing action, and an open rules question: `../INTEGRATION-REPORT.md` section 10.
- No `spec/`, no private campaign material.

Stopped for independent Codex retesting.
