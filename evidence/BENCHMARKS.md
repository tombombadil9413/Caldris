# Foundation benchmark evidence

Python 3.12.14, SQLite 3.53.1, Linux-6.18.64-x86_64-with-glibc2.41. All times in milliseconds. The small workload seeded 32 unrelated observations, 32 future events and 10 prior committed batches. The large workload seeded 25,000 unrelated observations, 25,000 future events and 500 prior batches. Both used one active scene observation.

| Operation | Samples per fixture | Small median / p95 | Large median / p95 |
|---|---:|---:|---:|
| skill_check_compute_only | 120 | 0.004 / 0.006 | 0.004 / 0.006 |
| context | 120 | 0.02 / 0.025 | 0.02 / 0.043 |
| cache_hit | 120 | 0.014 / 0.016 | 0.015 / 0.017 |
| check_including_sqlite_commit | 120 | 1.343 / 2.069 | 1.399 / 2.519 |
| six_days | 60 | 1.177 / 2.082 | 1.304 / 2.091 |
| json_packet_encode_decode | 120 | 0.005 / 0.006 | 0.005 / 0.005 |
| cold_cli_context | 24 | 60.659 / 70.706 | 60.369 / 68.347 |
| cold_cli_check | 24 | 62.392 / 78.946 | 62.614 / 76.456 |
| six_days_three_due_notices | 30 | 2.294 / 4.238 | 1.539 / 3.026 |
| export_including_verify | 1 | 18.5 / 18.5 | 350.206 / 350.206 |
| fresh_restore | 3 | 4.476 / 4.637 | 71.853 / 75.921 |

Cold commands include process startup, input/output and database access. In-process checks include the SQLite commit where indicated. The clock benchmark with three notices excludes fixture preparation. Export includes a verification restore; there is one export measurement per fixture. JSON records maximum times and serialized response sizes. No hosted model or client latency was measured.

Both fixture sizes used the due_queue and public_observations indexes. All unrelated future events remained pending. Scenario call counts follow the adapter protocol and are illustrative. A session can reuse unchanged context for pure dialogue, use one call for a check with known terms, or use one context read and one batched change. Actual ChatGPT turn traces and domain-specific combat, spell, market and production timings are future M9 evidence.
