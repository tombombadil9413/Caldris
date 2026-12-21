# Corrected Phase 1 integration kit 2 (residual QA-P2-01: anchors of every dispellable effect)

- File: `Caldris-M8-Integration-Phase1-Kit-Corrected-2.zip` (immutable). Earlier kits are preserved unchanged: `../integration-evidence/` (`c59018a6…`) and `../integration-evidence-2/` (`1af01c76…`).
- SHA-256: `3ac7c08dc73c876e9b6b7b41fa1947d5c7b65d8e153e49032f013aecb259ad7d`
- Runtime commit in the kit: `b2cf0e04c0090a74faf380666b54a84581d49801` on `m8-parallel-integrated` (tree `49d1ac8a…`); last engine-touching commit `24fca2ac7d395f87d46bbabc5b1686a1ccfdbda0`.
- Full suites in a clean worktree at `fd0fb42` (same engine and tests; `b2cf0e0` changes only the report): 665 tests OK on Python 3.12 and 3.13; `gen_production.py --check` 0; ledger rows unchanged.
- Kit verification on Python 3.12 and 3.13: `VERIFIED-py3.12.json`, `VERIFIED-py3.13.json`. It also runs the retest seal probe unchanged: the same-place control succeeds and the remote container case is refused (`the effect is not where the dispeller is`) with zero draws, zero MP, no revision change and the seal bonus intact.
- Audit and correction: `../INTEGRATION-REPORT.md` section 8.
- No `spec/`, no private campaign material.

Stopped for independent Codex retesting.
