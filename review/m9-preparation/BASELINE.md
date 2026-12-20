# QA1 · Independent baseline

Assignment f0ecfa11c7651166422deb2c051577756fb8f599. No release or campaign authority. All measurements use fresh directories and detached engines on Linux x86-64. The two suites ran concurrently, so these durations describe test runs under load.

| Engine | Python / SQLite | Command from pinned root | Result |
|---|---|---|---|
| ee255f4 | 3.12.14 / 3.53.1 | python -B -m unittest discover -s tests -v | [229 passed in 188.691 s](baseline-312.log) |
| ee255f4 | 3.13.5 / 3.46.1 | python3.13 -B -m unittest discover -s tests -v | [229 passed in 179.255 s](baseline-313.log) |
| c2a0e14 | 3.12.14 / 3.53.1 | python -B -m unittest discover -s tests -p 'test_m8*.py' -v | [37 passed in 43.759 s](m8-tests.log) |

[Verified checkpoint](pin72/baseline-0/events.jsonl) and [environment, pins and evidence digests](pin72/summary.json). The separately pinned SHA-256 was checked before verified extraction. The M7.2 bundled reader and clean source re-export agree on schema 8, fingerprint v1 b4d110c641e60d47e6c8fb8d592d667a05ecb2b9c7b42f81e4f81ca4823d55be, revision/time zero, staging, 1,420 identities and 1,426 revisions. All tested live-state tables are empty. No player state involved.

## Evidence scope

The 14 baseline test modules cover foundation, characters, directives, combat, items, catalogue ingestion, economics, social, spatial, transfer and host cases. Reproducing them establishes compatibility only. New independent checks will combine the M3/M4 data factories and M6 synthetic edition via native import, then run guarded state transitions with seeded test dice, mixed rollback, private barriers, long jumps, matched replay, portfolio and handler checks, density and cold-process controls. Full-table comparisons belong to the QA harness outside measured calls.

Binding checks follow master XVIII–XX and DECISIONS.md including amended D08 and D12. M8 handoff 6b7f97d and status c2a0e14 are separate from approvals. R-M8-01 through 05 remain proposals at this snapshot. Effect coverage, genuine host latency, narrative quality, real-chat transfer and M7/M8 acceptance remain open. No trial bundle changes.
