# Merewick · Proving Grounds PG-0.3.1 (M7.2 interface)

**Use this release for the host trial.**

| | |
|---|---|
| Download | [`release/Caldris-Proving-Grounds-PG-0.3.1.zip`](release/Caldris-Proving-Grounds-PG-0.3.1.zip) |
| Pinned SHA-256 | `2588540320deeff47482ff582e48fe0132824925502ebc1eaf838986d6e3497b` |
| Size | 442,826 bytes, 60 entries |
| Seed | revision 7, 08:00 on day 1 (second 28800), synthetic, SHA-256 `81ea9f7a84f81502ff9f919f9d8388d66643d4b5f7a5d92c42512c2df56394d4` |
| Runtime | `6.0-master-M7.2`, fingerprint v1 `b4d110c641e60d47e6c8fb8d592d667a05ecb2b9c7b42f81e4f81ca4823d55be`, identical to the M7.2 checkpoint |
| Start here | [START-HERE.md](START-HERE.md), [Rowan's sheet](ROWAN.md), [host-trial protocol](HOST-TRIAL.md) |

This is a disposable, synthetic ChatGPT DM playtest for direct comparison with PG-0.2. The main campaign stays inactive. Everything below is for reviewers and may contain spoilers.

## Published releases (all preserved)

| Release | SHA-256 | Runtime | Status |
|---|---|---|---|
| PG-0.3.1 | `25885403…3497b` | M7.2 `b4d110c6…` | **current** |
| PG-0.3 | `b05597d6…4e68` | M7.1 `4d4e4853…` | Superseded. Its console worked around the map gap. Kept byte-identical in `release/`, with its evidence in `evidence/`. |
| PG-0.2 | `5076038b…09e2b` | M6.1 | Frozen baseline on `downloads` at `6ba45be` (source on `pg-schema8`). Re-verified unchanged. |

## What changed from PG-0.3

- **The map fix is in the engine.** M7.2 corrected `engine/views.py`: a viewer who knows names but nothing drawable gets the disclosed text and `svg: null`. Invalid requests are still refused. See `M7.2-REVIEW.md`.
- **The console workaround is gone.** `show map` calls the engine view directly. The packager checks the opening map text both through the console and through the bundled native `caldris.py view`.
- **The catalogue source** is the verified M7.2 staging checkpoint.
- **HOST-TRIAL.md** now records whole-turn tool output, extra reads, and correctness and continuity. It runs Instant first and repeats on Medium only if needed, and it warns against attributing latency differences to payload alone.

The world, the handoff, the fixture operations, Rowan's sheet, the mechanics and the verbs are unchanged from PG-0.2 and PG-0.3. Rowan's sheet is checked against `rowan.json`.

## Features carried over from PG-0.3

- **Trusted bootstrap.** The outer ZIP is checked against an independently published SHA-256 with standard-library code before any archive code runs. Extraction uses the checked bytes, and member digests are checked afterwards.
- **Verified restores.** `start` and `restore` use `verified_restore`. A continuation needs the save's SHA-256. `@receipt` is also accepted but is weaker evidence. The kit's `reader/` must match the seed's runtime fingerprint exactly.
- **One-call reads and turns.** `look` gives the session, the DM-scoped scene, the stamp and `next`. Every `turn` returns the receipt, the changed scene, `next` and a new stamp. A stale rejection returns fresh context and requires a new key.
- **Player views.** `show NAME [--text]` covers sheet, map, journal, inventory, spellbook, finances, routes, relationships, calendar and creator.

## Local verification (PG-0.3.1)

The engine is M7.2 as merged from `m7-persistence-interface` (229 tests pass on 3.13.18 and on 3.12.3; see `review/m7.2/`).

| Command | Python / SQLite | Exit | Result |
|---|---|---|---|
| `python3.12 -B playtest/pg-0.3/package.py OUT` | 3.12.3 / 3.45.1 | 0 | `evidence/0.3.1/package.json`: bootstrap, fingerprint, verified seed, sheet, console and native map text, one-call turn, stale rejection with context, refused wrong digest, verified restore and exact retry |
| `python3.12 -B playtest/pg-0.3/trial.py KIT` | 3.12.3 / 3.45.1 | 0 | `evidence/0.3.1/trial-py312.json` |
| `python3 -B playtest/pg-0.3/trial.py KIT` | 3.13.18 / 3.53.1 | 0 | `evidence/0.3.1/trial-py313.json` |
| PG-0.2's `trial.py` (worktree at `f40c40f`) on the frozen PG-0.2 kit | 3.12.3 / 3.45.1 | 0 | `evidence/pg02-baseline-trial-py312.json` (same machine) |

In every run, the archive was verified with the standard-library bootstrap before extraction.

## Controlled comparison (local, cold processes, single runs)

| Control | PG-0.2 calls | PG-0.3.1 calls | PG-0.2 s | PG-0.3.1 s | PG-0.2 output | PG-0.3.1 output |
|---|---:|---:|---:|---:|---:|---:|
| Interaction and interruption | 34 | 30 | 4.08 | 4.32 | 19 KB | 77 KB |
| Conversation (native CLI) | 18 | 11 | 2.21 | 1.50 | 23 KB | 63 KB |
| Practice | 15 | 13 | 1.90 | 1.84 | 12 KB | 38 KB |
| Consequential week | 27 | 26 | 3.19 | 3.59 | 8 KB | 156 KB |
| Quiet week, one advance | 1 | 1 | 0.114 | 0.061 | | |

These are Python 3.12 figures. On 3.13 the same controls took 3.89, 1.40, 1.63 and 3.20 s.

How to read the table:
- **Calls fall by 4–39%.** Wall time is not consistently lower.
- **Turns are larger.** The median successful console turn is about 7.6 KB, against 0.37 KB for PG-0.2.
- **The `cached` token helps a little.** It shortened 15 of 42 turns to an `unchanged` reply.
- **The two sets of controls are close but not identical.** Practice varies by one call with the initiative roll.
- **Run-to-run spread on this machine is a few hundred milliseconds.** Compare PG-0.3 and PG-0.3.1, which have the same command path, in the evidence.

These figures are not chat latency, prose quality or percentiles. Whether fewer calls with larger payloads help a chat host is what the host trial has to measure. The deferred delta-response proposal is in `M7.2-REVIEW.md` §5 and waits on that measurement.

## Known limitations

1. **Large DM payloads per turn,** as quantified above. A fix is deferred until there is host evidence.
2. **Platform observations from the earlier review, not engine results.** GitHub or Library binary retrieval failed, and a moderation warning appeared. The fallback is for the user to upload the ZIP; verification is the same either way.
3. **No ChatGPT trial has been run,** and none is claimed.

## Reproduce from the repository root

```sh
python3.12 -B playtest/pg-0.3/package.py /tmp/pg031-release
python3 -I -c "import zipfile;zipfile.ZipFile('/tmp/pg031-release/Caldris-Proving-Grounds-PG-0.3.1.zip').extractall('/tmp/pg031-kit')"
python3.12 -B playtest/pg-0.3/trial.py /tmp/pg031-kit
```

A new build gets a fresh save identity and digest. To repeat the trials on the published bytes, verify and extract `release/Caldris-Proving-Grounds-PG-0.3.1.zip`, then pass that folder to `trial.py`.
