# Caldris M8 Phase 1 integration verification kit

Developer candidate for Phase 2 QA. It is not an alpha, adds no world, and starts no campaign. Every save in it
is a disposable synthetic save. Nothing here activates production.

Check the outer ZIP against its separately published SHA-256 first, extract it into a new empty directory, then run
`python3 verify_kit.py` (Python 3.12 or 3.13). Each native command in that script names its database with `--db`.

Contents: `runtime/` is the exact tracked tree of the integration commit named in `SOURCE.json`, less `spec/` and the earlier published kit archives (each is published beside its own SHA-256); `seeds/` holds four
synthetic seeds (workshop, dose, caster, reaction) with receipts; `migration-inputs/` holds the frozen M8.2 holds and
M8.3 ward archives with receipts; `prior-reader-271e3b7/` and `prior-reader-7e24772/` are the exact prior readers
that must refuse schema 11 archives and create no destination.

`verify_kit.py` restores each seed, runs the combined scenarios as native `turn` commands (DM-only facility and
area-dose authority before replay, exact retry, native Keen Edge start at the authorized synthetic bench, a ritual
paid once across the personal and bound reservoir compartments, a Clear Thought charged reaction), exports and
verified-restores, runs the independent QA probes unchanged (`independent_probe.py`, `independent_seal_probe.py`,
`independent_phase2_completion.py`, `independent-evidence-final/recheck.py`,
`independent-evidence-corrected-4/shared_timing.py`,
`independent-evidence-personal-beta/beta_boundaries.py`; `independent-evidence-authored-world/authored_world_probe.py` as
published, which must stop only at the now-ready authored origin, then with that one expectation changed) and requires each corrected refusal or projection, and finally runs the
scripted-face scenario modules (`test_integration`, `test_m8_round2_b`, `test_stream_a_interfaces`,
`test_qa_p2_consolidated`, `test_qa_p2_final`, `test_qa_p2_beta`, `test_qa_p2_live`, `test_aw01_readiness`). It writes `VERIFIED.json`.

Dice in the `turn` scenarios are the native RNG, so they assert structure and conservation, not faces. Exact-face
assertions are in the scripted modules.
