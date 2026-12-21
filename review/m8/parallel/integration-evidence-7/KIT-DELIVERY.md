# Corrected Phase 1 integration kit 6 (personal-beta live-play blockers)

- File: `Caldris-M8-Integration-Phase1-Kit-Corrected-6.zip` (immutable). Earlier kits are preserved unchanged in `../integration-evidence/` to `../integration-evidence-6/`.
- SHA-256: `21f0d10b8b96541bc283c6bdced7881e008b711afee1704e641c57eaabe2fb16`
- Runtime commit in the kit: `f22a3108da51b8476a0f539740aea043a0e41532` on `m8-parallel-integrated` (tree `37060090…`). Last engine-touching commit: `b9167ee`.
- The runtime tree excludes `spec/` and the earlier kit archives; their `.sha256` files remain.
- Full suites in a clean worktree at `f22a310`: 704 tests OK on Python 3.12 and on 3.13. `gen_production.py --check` returns 0.
- Ledger regenerated: no row changes.
- Kit verification on Python 3.12 and 3.13 is in `VERIFIED-py3.12.json` and `VERIFIED-py3.13.json`.
  - The verifier runs Codex's `independent-evidence-personal-beta/beta_boundaries.py` unchanged and requires each corrected outcome:
    - portable foreground and queued work each credit 30 s before a closure; foreground reports `stop: condition` and resumption is refused;
    - a harvest stopped at second 1,799 or exactly 1,800 (private or public) commits with zero draws, survives restore and exact retry, then rolls once after settlement with the clock at 1,800;
    - a private or public stop at second 2 of a battle round holds round 1 with 4 s remaining, requires `finish_round`, and refuses the next actor's movement.
  - All earlier probes still pass, including `shared_timing.py`.
  - 142 scripted-face tests pass, including `test_qa_p2_live`.
- Findings, causes and corrections: `../INTEGRATION-REPORT.md` section 12. Backlog: `../../BETA-BACKLOG.md`.
- No `spec/`, no private campaign material.

Stopped for independent Codex verification.
