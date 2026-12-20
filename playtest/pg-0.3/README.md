# Merewick · Proving Grounds PG-0.3 (M7.1 interface)

| | |
|---|---|
| Download | [`release/Caldris-Proving-Grounds-PG-0.3.zip`](release/Caldris-Proving-Grounds-PG-0.3.zip) |
| Pinned SHA-256 | `b05597d60102d6e1dec5c6ee87581f7e9ea60820e4515abf7b419c80384c4e68` |
| Size | 442,226 bytes, 60 entries |
| Seed | revision 7, 08:00 on day 1 (second 28800), synthetic, SHA-256 `97dd9c62…` (full value in `seed.receipt.json` and `evidence/package.json`) |
| Runtime | `6.0-master-M7.1`, fingerprint v1 `4d4e4853a52bb1035760fd5e2612652542b06c217e27845704c4061179f71877`, which is identical to the M7.1 checkpoint |
| Start here | [START-HERE.md](START-HERE.md), [Rowan's sheet](ROWAN.md), [host-trial protocol](HOST-TRIAL.md) |

This is a disposable, synthetic ChatGPT DM playtest that lets you compare directly against PG-0.2. The main campaign stays inactive. Everything below is for reviewers and may contain spoilers.

PG-0.2 is untouched. Its bundle (`5076038b…09e2b`, 419,841 bytes) was re-verified during this work, and its source remains on `pg-schema8`.

## What is the same as PG-0.2

- **World and handoff.** `world.draft.json` and `DM-HANDOFF.md` are byte-identical to PG-0.2.
- **Fixture build.** It goes through the same native authoring and action operations (`build.py`). The one change is that its catalogue source is the verified M7.1 staging checkpoint, restored against its published receipt.
- **Rowan's opening sheet.** It is identical to PG-0.2's, checked by comparing `rowan.json`, so `ROWAN.md` is unchanged.
- **Mechanics.** The rules, the eight private intentions, the wage contract and the verbs (`walk`, `wait`, `buy`, `mend`, `check`, `ask`, `settle`, `resume`, `batch`) are all unchanged.

## What is new

- **Trusted bootstrap.** The outer ZIP is verified against an independently published SHA-256 using a standard-library snippet before any archive code runs. Extraction uses the checked bytes, and member digests are checked afterwards.
- **Verified restores.** `start` and `restore` use `verified_restore`. A continuation needs the save's SHA-256 (or `@receipt`, which is weaker). The kit's `reader/` is checked to match the seed's runtime fingerprint exactly.
- **One-call reads and turns.** `look` replaces `view` plus `dm`. Every `turn` goes through `host.turn` and returns the receipt, the DM-scoped scene, `next` and a new stamp. Stale and invalid rejections follow M7.1 correction A: a stale rejection returns fresh context and requires a new key.
- **Player views.** `show NAME [--text]` gives sheet, map, journal, inventory, spellbook, finances, routes, relationships, calendar and creator.

## Local verification

All runs below happened on this Linux container. The engine is unchanged from M7.1 at `3d747d8`: this branch adds only `playtest/pg-0.3/`.

| Command | Python / SQLite | Exit | Result |
|---|---|---|---|
| `python3.12 -B playtest/pg-0.3/package.py OUT` | 3.12.3 / 3.45.1 | 0 | `evidence/package.json`. The packager builds the seed, checks the reader fingerprint, bootstraps the archive into a fresh folder, and runs `start`, sheet equality, map text, a one-call turn, a stale rejection with context, a refused wrong digest, a verified restore into a new slot, and an exact retry that returns the original receipt. |
| `python3.12 -B playtest/pg-0.3/trial.py KIT` | 3.12.3 / 3.45.1 | 0 | `evidence/trial-py312.json` |
| `python3 -B playtest/pg-0.3/trial.py KIT` | 3.13.18 / 3.53.1 | 0 | `evidence/trial-py313.json` |
| PG-0.2's own `trial.py` (worktree at `f40c40f`) on the frozen PG-0.2 kit | 3.12.3 / 3.45.1 | 0 | `evidence/pg02-baseline-trial-py312.json`, a same-machine baseline |

## Controlled comparison (local, cold processes, single runs)

| Control | PG-0.2 calls | PG-0.3 calls | PG-0.2 s | PG-0.3 s | PG-0.2 output | PG-0.3 output |
|---|---:|---:|---:|---:|---:|---:|
| Interaction and interruption | 34 | 30 | 4.08 | 3.94 | 19 KB | 77 KB |
| Conversation (native CLI) | 18 | 11 | 2.21 | 1.52 | 23 KB | 63 KB |
| Practice | 15 | 12 | 1.90 | 1.66 | 12 KB | 37 KB |
| Consequential week | 27 | 26 | 3.19 | 3.50 | 8 KB | 156 KB |
| Quiet week, one advance | 1 | 1 | 0.114 | 0.060 | | |

The PG-0.3 figures are from Python 3.12. The 3.13 run is in the evidence.

How to read these results:
- **The step lists are close but not identical.** The PG-0.3 controls add assertions (for example the stale rejection with fresh context) and drop reads that a turn now makes unnecessary. Practice takes 12 or 13 calls depending on the initiative roll.
- **Calls fall by 4 to 39%. Wall time is not consistently lower.** A turn now builds the full DM scene. The median successful console turn is about 7.6 KB, against 0.37 KB in PG-0.2, and about 132 ms, against 117 ms.
- **Where the gain comes from.** The saving is the reads that no longer happen: PG-0.2 needed `dm` or `view` calls at scene changes. In the consequential week, where PG-0.2 made almost no reads, PG-0.3 is slower and produces 19 times as much output.
- **Effect of the `cached` token.** The console passes it, so an unchanged scene comes back as `unchanged: true`. That applied to 14 of 41 turns and cut total output by about 17% in a paired run.
- **What matters for a chat host** is how much of that output the model reads per turn. Only a real host trial can tell whether fewer calls with larger payloads is the better trade. This needs measuring (HOST-TRIAL.md), not assuming.

None of these figures is a chat latency, a prose-quality result or a percentile.

## Known limitations found in building PG-0.3

1. **M7.1 map-view gap.** `engine/views.py` refuses the map view with "no visible geometry" when the viewer knows names but no drawable geometry. That is the state at the opening, and the refusal comes before the text fallback, so a native `caldris.py view` map call fails there. The PG-0.3 console catches only this case and returns the same disclosure-gated facts with `svg: null` and `svg_unavailable`. The engine is not patched here, because that would change the reviewed runtime fingerprint. The proposed fix is to return `svg: null` plus `known` from `_map` instead of refusing. It needs ChatGPT's assessment.
2. **Larger DM payloads per turn**, as quantified above.
3. **Platform observations from the review, not engine results.** The GitHub or Library binary retrieval failed, and a moderation warning appeared. The fallback is for the user to upload the ZIP; verification is identical either way.
4. **No ChatGPT trial has been run.** None is claimed. HOST-TRIAL.md defines the smoke test (Part A), ten free turns (Part B) and the PG-0.2 and Instant-versus-Medium comparison (Part C).

## Reproduce from the repository root

```sh
python3.12 -B playtest/pg-0.3/package.py /tmp/pg03-release
python3 -I -c "import zipfile;zipfile.ZipFile('/tmp/pg03-release/Caldris-Proving-Grounds-PG-0.3.zip').extractall('/tmp/pg03-kit')"
python3.12 -B playtest/pg-0.3/trial.py /tmp/pg03-kit
```

A new build gets a fresh save identity and digest. To repeat the trials on the published bytes, verify and extract `release/Caldris-Proving-Grounds-PG-0.3.zip` and pass that folder to `trial.py`.
