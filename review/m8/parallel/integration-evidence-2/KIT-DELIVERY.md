# Corrected Phase 1 integration kit (QA-P2-01 and QA-P2-02)

- File: `Caldris-M8-Integration-Phase1-Kit-Corrected.zip` (immutable). The earlier kit in `../integration-evidence/` (`c59018a6…`) is preserved unchanged.
- SHA-256: `1af01c76bfee59b3c3a548509e3fae42062b0335275ac38dde8bc2c641c3d8f8`
- Runtime tree in the kit: `26bafbde04ad33f21a93dc667b5045f68b24525e` on `m8-parallel-integrated`; last engine-touching commit `7c31d0d61e7b1fa8d652844d0cec43585bb0ef03`.
- Full suites in a clean worktree at `6bd3bdb` (identical engine and tests): 658 tests OK on Python 3.12 and 3.13; `gen_production.py --check` 0.
- Kit verification on Python 3.12 and 3.13: `VERIFIED-py3.12.json`, `VERIFIED-py3.13.json`. It now also runs the independent Phase 2 probe and requires refusals with zero draws and a rejected checkpoint.
- No private campaign material.

Stopped for independent Codex retesting.
