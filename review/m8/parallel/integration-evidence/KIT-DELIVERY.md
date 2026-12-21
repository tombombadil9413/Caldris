# Phase 1 integration kit: delivery

- File: `Caldris-M8-Integration-Phase1-Kit.zip` (immutable; never replaced)
- SHA-256: `c59018a6bba5229beff25d8dc00bac7bfd8a56d1a66b5e979cbb2f297ec4e5c4` (also in `Caldris-M8-Integration-Phase1-Kit.zip.sha256`)
- Runtime tree inside the kit: commit `6b2f56e810b3079dd68439e838c485ce6ec214d6` on `m8-parallel-integrated` (engine identical to `bba82fa`, fingerprint `0ba0a9b5…3b18`; planning directives under `spec/` are excluded)
- Contents: exact runtime, four synthetic seeds with receipts, M8.2 holds and M8.3 ward migration inputs, the exact prior readers `271e3b7` and `7e24772`, `verify_kit.py`, `START-HERE.md`. No private campaign material (searched for the campaign name and the secret pack name: no hits).
- Verified from a separately supplied digest on Python 3.12 and 3.13: `VERIFIED-py3.12.json`, `VERIFIED-py3.13.json`.
- Rebuild or re-verify: `python3 review/m8/parallel/integration-kit/build_integration_kit.py verify --archive <zip> --digest c59018a6bba5229beff25d8dc00bac7bfd8a56d1a66b5e979cbb2f297ec4e5c4 --out <new dir>`.

Phase 1 stops here. Not promoted, no alpha started.
