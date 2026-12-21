# Corrected Phase 1 integration kit 5 (QA-P2-12 to QA-P2-14)

- File: `Caldris-M8-Integration-Phase1-Kit-Corrected-5.zip` (immutable). Earlier kits are preserved unchanged in `../integration-evidence/` to `../integration-evidence-5/`.
- SHA-256: `a7626e2e8be9d6830ea5cfdc18ca0cd59f1c8a85133ffee4e70d16256470e96b`
- Runtime commit in the kit: `28fbad3171efe642eb56e31755254820c83a9d0c` on `m8-parallel-integrated` (tree `3694ea86…`). Last engine-touching commit: `666033d`.
- The runtime tree excludes `spec/` and the earlier kit archives; their `.sha256` files remain.
- Full suites in a clean worktree at `28fbad3`: 698 tests OK on Python 3.12 and on 3.13. `gen_production.py --check` returns 0.
- Ledger regenerated: no status changes. One row gained a test reference.
- Kit verification on Python 3.12 and 3.13 is in `VERIFIED-py3.12.json` and `VERIFIED-py3.13.json`.
  - The verifier runs Codex's `independent-evidence-corrected-4/shared_timing.py` unchanged and requires each corrected outcome:
    - foreground, background and permit workshop modes each work 30 s before a closure, and resumption is refused;
    - study, research and ritual at a private or public boundary draw no dice and complete nothing;
    - the rest receipt matches the stored sheet (12 = 12).
  - All earlier probes still pass.
  - 136 scripted-face tests pass, including `test_qa_p2_beta`.
- Findings, the unified stop signal and deferred items: `../INTEGRATION-REPORT.md` section 11 and `../../BETA-BACKLOG.md`.
- No `spec/`, no private campaign material.

Stopped for independent Codex verification.
