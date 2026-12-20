# Alder Relay A0.1 candidate verification

This is Codex's playable synthetic fixture for controlled alpha review. It uses the unmodified production runtime at `0df4b501b462e4e7fbecd9f3662b72f87fdb5c15`. The subsequent `da90ce7` commit adds the shared M8D contract document only. The alpha does not require the M8 integration candidate, pending M8D hooks, or a playable private campaign. Claude owns the native runtime; ChatGPT's independent host verification and free-form gameplay trial remain the next gates.

[Candidate ZIP](Caldris-A0.1-Alder-Relay-Candidate.zip) · [SHA-256](Caldris-A0.1-Alder-Relay-Candidate.zip.sha256) · [Receipt](receipt.json) · [Player start](../../START-HERE.md) · [DM protocol](../../DM-PROTOCOL.md) · [Availability](../../AVAILABILITY.md)

- The ZIP is a locally playable native candidate with bundled reader, seed and independent outer digest. Its seed contains two confirmed starters, an open finite material offer, a portable bench and learned recipe, and the reused Alder Relay/Slate Landing test area. Verify the outer hash before opening the bundled runtime. There are no private campaign assets.
- The smoke used the copied, verified native distribution bytes on Python 3.12.14 and SQLite 3.53.1. It exercised public projections without the secret marker, ordinary conversation and negotiable social resistance, a consequential check, attack, learned Ward, timed Ward expiry and a story barrier, a completed batch with exact materials, trusted save/restore at the work barrier, exact completion retry, route arrival and refusal of ordinary Mend on the skeleton. Additional checks exercised an equipped weapon attack, safe rest, valid 2-copper purchase, the exact purchase replay, stale request refusal with no extra unit or revision, wrong digest rejection, and unauthorized offer refusal.
- Python 3.13.5 opened that same outer and native digest, matched the build and fingerprint, validated the restored state and opened both starter sheets. [Cross-reader output](cross-reader.json)
- The full unmodified runtime suite passed 380 tests each on Python 3.12.14 and 3.13.5. Python 3.13 emitted SQLite connection ResourceWarnings. [3.12 output](full-py312.txt) · [3.13 output](full-py313.txt)
- Under the same runtime on the local Cloud runner, 25 matched samples per in-process native action gave P95 of 15.84 ms trade, 10.52 ms strike, 17.20 ms cast and 13.77 ms interrupted advance. These timings include guarded engine play and SQLite, without the CLI, network or ChatGPT.
- The fresh alpha seed restores on its bundled reader. The separate historical M8.0 seed still requires a compatible migration or its original reader as documented in [issue #17](https://github.com/tombombadil9413/Caldris/issues/17).
- Available crafting uses the portable bench. Fixed workshops, unresolved opposition fixtures, catalogue bindings, and authored ancestry upgrades are outside this tested slice. No actual ChatGPT host latency or fresh-conversation gameplay result is claimed.

## Reproduce

Use clean detached runtime and QA fixture checkouts and run from this support branch. The QA fixture uses `80fdd4e395f8949eb10f8380de5ff07ccb64b172`. The builder verifies both Git identities and uses native content import/creation. New builds have their own seed IDs, so the resulting ZIP has its own receipt.

```sh
python3.12 -B qa/alpha/build.py --engine "$engine" --commit 0df4b501b462e4e7fbecd9f3662b72f87fdb5c15 --qa "$qa" --out "$fresh_output"
python3.12 -B "$qa/qa/m9/run.py" --engine "$engine" --commit 0df4b501b462e4e7fbecd9f3662b72f87fdb5c15 --scenarios actions --size 25 --out "$fresh_bench"
```
