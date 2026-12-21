# Corrected Phase 1 integration kit 7 (AW-01 launch readiness)

- File: `Caldris-M8-Integration-Phase1-Kit-Corrected-7.zip` (immutable). Earlier kits are preserved unchanged in `../integration-evidence/` to `../integration-evidence-7/`.
- SHA-256: `63b48af8404b35227b05e4d5c4840445edc2b52e609225ceee8bde69ea5be950`
- Runtime commit in the kit: `c9a546da06591d09b2b168a21c7577ee045d520a` on `m8-parallel-integrated` (tree `edb054fe…`). Last engine-touching commit: `c15c95e`. Only `engine/scope.py` and `engine/ancestry.py` changed since kit 6.
- The runtime tree excludes `spec/` and the earlier kit archives; their `.sha256` files remain.
- Full suites in a clean worktree at `c9a546d`: 711 tests OK on Python 3.12 and on 3.13. `gen_production.py --check` returns 0.
- Ledger regenerated: no status changes. Ancestry rows gained AW-01 test references.
- Kit verification on Python 3.12 and 3.13 is in `VERIFIED-py3.12.json` and `VERIFIED-py3.13.json`.
  - Codex's `independent-evidence-authored-world/authored_world_probe.py` asserted the defect. Run unchanged, it must stop only at the now-ready authored Dwarf origin, before any output.
  - A temporary copy changing only that expectation (Human refused, Dwarf and the legacy control ready) must complete the whole staging and opening path, in staging and synthetic mode.
  - All earlier probes still pass, including `beta_boundaries.py` and `shared_timing.py`.
  - 149 scripted-face tests pass, including `test_aw01_readiness`.
- Cause, correction and tests: `../INTEGRATION-REPORT.md` section 13. BB-09 is unchanged in `../../BETA-BACKLOG.md`.
- No `spec/`, no private campaign material.

Stopped for independent Codex verification.
