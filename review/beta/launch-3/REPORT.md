# Beta 0.1 launch candidate 3: host session tool for a non-persistent host (redacted)

Requested by the player on 2026-12-22 after the first ChatGPT launch attempt (`review/beta/pending/HOST-REPORT-01.md`
and `-02.md`). This file holds counts, digests and findings only. **The campaign is not active.** Only disposable
copies were activated.

## 1. What failed in the first attempt

Read-only diagnostics showed no engine defect. There were three host failures:

1. **State misread.** The host read the fixed `activation.revision` (always 1) as the current revision. It queried
   `draft-view` with `{}` instead of the draft ID. It then reported a complete draft at revision 9 as missing.
2. **Save lost.** The sandbox reset, and no export had been made. Nothing in `/mnt/data` survives a reset.
3. **Partial unpacking.** The package was unpacked without `world/`, `source/`, `dm/`, `dm-rulings/` or
   `PACKAGE.json`, and nothing caught it.

## 2. Fix: `beta/host_session.py` (no engine or rule change)

A copy sits at the package root, so it runs before anything is unpacked. Each command prints JSON and refuses with a
reason.

| Command | Does | Answers failure |
|---|---|---|
| `start` | Checks the package against its trusted SHA-256 and every `PACKAGE.json` digest; a missing or unlisted member refuses. Unpacks all of it, checks distribution integrity and the runtime fingerprint, and restores the newest kept checkpoint or the staged world. The save's runtime must match, and an active save must be this package's world | 3, 2 |
| `status` | One readback: save ID, **current** revision, `activated_at_revision` labelled separately, drafts by ID with `missing` and `confirmable`, characters, clock, last checkpoint, `revisions_not_in_a_checkpoint`, and a warning when that is above 0 | 1, 2 |
| `statement` / `activate` | Activates only if the file holds exactly the current statement; builds the guarded request itself; checkpoints at once | 2 |
| `checkpoint` | Exports, proves the export restores against its own SHA-256, and names the two files to download; an unchanged save returns its existing checkpoint | 2 |
| `cli` | Any `caldris.py` command on this save, its output unchanged, then a `session` line with the current revision and the unsaved count | 1 |
| `selftest` | The distribution's targeted verification | — |

`BETA-LAUNCH.md` §3 is rewritten around these commands, with host rules: report state only from raw output in the
same turn; identify drafts by the listed ID; never declare state lost without a `status` refusal; checkpoint after
activation, after character confirmation, every few turns and before the chat ends.

**Package builder.**
- The procedures and the tool now come from inside the distribution, so they always match its runtime.
- The staged world's runtime must equal the distribution's.
- A new `from_package` mode rebuilds from an earlier verified package. It carries `world/`, `source/` and
  `dm-rulings/` over byte-identically after checking that package's own digests. So the final package with Codex's
  review and the DM rulings can be re-issued on candidate 6 without new review or re-staging.

Host reports under `review/beta/pending/` are excluded from distributions.

## 3. Candidate 6 distribution

| | |
|---|---|
| Archive | `Caldris-Beta-0.1-Host-Candidate-6.zip`, 587 members (candidate 5 plus the tool and its tests) |
| SHA-256 | `f4dc7b2f6d6bb27b53bf9c42de086b38083e44e957a1d1810f9619a329df3d1f` |
| Source commit | `e10c2705a2831c38fc2eeae623d79618f7339d20` |
| Runtime fingerprint | `12e86ddd4365c984e24300e3ede16ed45d833ac393530790a41aedcf33b033d4`, unchanged since candidate 4 |

## 4. Acceptance on the real world (disposable private copy, ChatGPT-style layout)

Package built from candidate 6 and the corrected-runtime staged world, without the DM rulings or the critical review
(not available to me), so it was **for this trial only**.

| Step | Result |
|---|---|
| Extract only `host_session.py` with the one-line command; compare with source | byte-identical |
| `start` with a wrong package SHA-256 | refused |
| `start` | about 2 s; inactive, revision 0, no unsaved work |
| `statement`, then `activate` with the exact text | activated; checkpoint `r1` made automatically; 0 unsaved |
| A draft through `cli transact @file` | `session` line shows revision 2 and 1 unsaved, with the warning |
| `checkpoint` | 0 unsaved; repeating it returns the same checkpoint |
| Simulated reset (session folder removed) | `status` refuses: "no live save … the sandbox may have been reset" |
| `start --save <kept checkpoint> --save-sha …` | same save, revision 2, active, draft `pc` intact, 0 unsaved |
| `confirm_draft` through `cli`; `status` | character `pc` listed; draft cleared |
| `selftest` | passed (69 tests), 132 s while the full regression shared the CPU |

Test refusals (synthetic): an incomplete package (missing the staged world), a wrong checkpoint SHA-256, a statement
that differs by one word, and a save from another runtime. Each refuses and leaves no live save, or leaves the save
unchanged.

## 5. Regression

| Check | Python 3.12.3 | Python 3.13.18 |
|---|---|---|
| `verify_distribution.py --full`, run from the extracted candidate 6 | passed: 757 tests OK ([log](VERIFIED-py3.12.json)) | passed: 757 tests OK ([log](VERIFIED-py3.13.json)) |

757 = launch candidate 2's 749, plus 6 host-session tests and 2 package-builder tests. Frozen kits, evidence and
fixtures are unchanged.

## 6. Launching again

1. The final package must be re-issued on candidate 6. Run `build_private_package.py` with `distribution` = candidate
   6, `from_package` = the current final package (with Codex's review and the DM rulings), and `from_package_sha256` =
   its digest. Either the player attaches that package here and I build it, or Codex builds it.
2. The new package's SHA-256 goes to the host. The host follows `BETA-LAUNCH.md` §3: extract the tool, `start`,
   `selftest`, `statement`, the player's explicit confirmation of that text, then `activate`.

**Limitations.**
- ChatGPT's per-call time limit is unknown to me. `start`, `status`, `checkpoint` and `cli` take seconds; `selftest`
  takes one to two minutes.
- No tool can stop a host from claiming it ran something it did not. The tool makes the correct path short and a
  false claim checkable: real output carries the save ID and revision, and a real checkpoint gives files with a
  matching SHA-256.
