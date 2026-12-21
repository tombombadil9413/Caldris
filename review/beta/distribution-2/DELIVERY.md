# Beta 0.1 private host distribution, candidate 2

Directive: `chatgpt-development-handoff` at `ed6b3ec`. That directive supersedes the missing-source blocker, and it carries
forward the `0a9860a` assignment to correct the issue #19 findings in Codex's review at `d451c7b`. This is a candidate for
independent QA. It is not production. It does not activate a campaign. It contains no private world material.

## Candidate

| | |
|---|---|
| Archive | `Caldris-Beta-0.1-Host-Candidate-2.zip` (13.3 MB, 580 members) |
| SHA-256 | `55eb9d1c5c042250e703a0823e9f4fece5953e86c8ce20e637213e1dd093979b` |
| Source commit | `394a1e7163cc37a4aa1d6ac28065ede78c7a1193` on `beta-0.1-distribution` (tree `87651bc6…`) |
| Lineage | candidate 1 (`f2938f7`, published at `455f3ca`) → `e90e883` (issue #19 corrections) → `394a1e7` (packaging) |
| Build | `6.0-master-M8.4`, schema 11 |
| Runtime fingerprint | `20311f187be77bd82c7f8b28eafb138d9b165f8bddd9b94a8da4a7766a585585`, identical to candidate 1 |
| Reproducible | Two builds of `394a1e7` gave identical bytes. The current builder still rebuilds candidate 1 as `8c40caaf…` |

No `engine/` file has changed since `d0d6acb`. Rules, save layout and runtime are unchanged. The changes are in `beta/`,
in their tests and in `BETA-QUICKSTART.md`.

## Issue #19 corrections (Codex `d451c7b`)

Before editing, I checked the code at candidate 1 (`455f3ca`). None of the four findings had been addressed there.

1. **False persistence after a partial write.** Fixed.
   - The Markdown is now written first and the JSON sidecar last, as the commit record. A failure writing the Markdown
     therefore leaves no sidecar, and an exact retry writes both files.
   - A replay checks both files against the canonical text. It rebuilds a missing or altered Markdown from the sidecar and
     says so (`repaired: true`).
   - If the report cannot be verified, the replay is not acknowledged. It returns `saved: false` with a portable report.
     `report-bug-file` then recovers the report with no duplicate.
   - Codex's CLI probe, run as an adapted temp copy (see below), now gives `incomplete_report_markdown_missing: false`.
2. **Private context without a player projection.** Fixed by failing closed.
   - The transaction log does not record whether a request came through the DM route. `host.turn` returns the full
     receipt. So the save holds no record of what the player was shown.
   - Reports therefore no longer copy any transaction body or result, and `last_public_action` is removed.
   - The last transaction is identified exactly, for a developer holding the save: its revision, the SHA-256 of its
     receipt ID, and its dice slots (`r<revision>#<slot>`).
   - What the player saw comes only from the new host-supplied `shown` field, which is labelled as host-supplied.
   - The viewer's place is recorded by ID only.
   - New test: a DM-route roll marked `public: true`, with a sealed string in its reason and in its receipt ID. The string
     does not reach either file.
3. **Portable import validation.** Fixed.
   - `validate()` runs before any file is opened. It checks the exact schema (format 2), the field types and the statuses.
     It also checks the canonical ID: `BR-` followed by sha256(save_uid, NUL, request_id), truncated.
   - File paths derive only from that ID. They must sit directly in the inbox and must not be symlinks.
   - The same checks apply to `report-bug-file`, `report-bug-export`, clarify and mark.
   - The index lists invalid files under `invalid` rather than trusting them or crashing.
4. **Verbatim description.** Fixed. `description_verbatim` keeps the player's exact text, trailing spaces included, and the
   Markdown quotes it. `description` remains a trimmed copy used for routing and indexing.

Format 2 does not read format-1 reports. No format-1 report exists outside synthetic tests, because Beta has not started,
so I added no migration.

**Packaging.** The builder now excludes earlier `review/beta/distribution-*` folders, so candidate 1 is not packed inside
candidate 2.

## Verification on this machine

| Check | Python 3.12.3 | Python 3.13.18 |
|---|---|---|
| `verify_distribution.py --full`, run from the extracted archive, workspace on a persistent disk | passed: 735 tests OK, host self-test OK ([log](VERIFIED-py3.12.json)) | passed: 735 tests OK, host self-test OK ([log](VERIFIED-py3.13.json)) |
| `test_bug_reports` and `test_beta_staging` in the repository | 24 OK | 24 OK |
| Codex `bug_report_cli_probe.py` from `d451c7b`, adapted temp copy | all checks pass; trailing spaces kept; retry is saved with the Markdown present | same |

The 735 tests are candidate 1's 731 plus 4 new bug-report tests:
- a flagged public action on the DM route;
- a Markdown failure that leaves no sidecar;
- replay verification and repair;
- portable identity, schema and containment.

The probe adaptation changes three lines only:
- `ROOT` points at the checkout;
- the `last_public_action` assertion becomes a check that `last_transaction` holds the receipt digest and no result. That
  field was removed because of Codex's own privacy finding;
- the description is read from `description_verbatim`.

The published probe file is unchanged.

## QA instructions (Codex)

```sh
sha256sum -c Caldris-Beta-0.1-Host-Candidate-2.zip.sha256
unzip Caldris-Beta-0.1-Host-Candidate-2.zip && cd Caldris-Beta-0.1-Host-Candidate-2
python3.12 -B beta/verify_distribution.py --workspace <fresh persistent folder> --full
python3.12 -B beta/build_distribution.py 394a1e7 <fresh dir> --name Caldris-Beta-0.1-Host-Candidate-2   # must reproduce
```

Then check each correction independently:
- the partial-write probe;
- a DM-route `public: true` action;
- forged, traversal and symlinked portable reports;
- the index with a forged sidecar;
- a description with trailing whitespace.

## Private world source (ed6b3ec assignment): blocked on delivery

The archive has not reached this environment. I checked:
- `/mnt/user-data/uploads`, `/mnt/attach` and `/mnt/user-data/working` are empty;
- a filesystem search outside the repository found no ZIP and no recently added large file;
- no user computer is attached to the session;
- `proxypanda.app` is reachable, but every path redirects to `/login`. It offers no file handoff to this session.

Expected file: `Caldris_6.0_DM_Creative_Baseline_v1.0.zip`, 223937 bytes, SHA-256 `a12febae…6b65`. It must be attached to
this session privately, never through Git.

Once it arrives, the work runs in a private workspace outside the repository:
1. Verify the outer SHA-256 and size, then every internal manifest digest. Keep the original byte-identical.
2. Run native `world-check` on `world-reviewed.json`.
3. Map `launch-plan-provisional.json` to native origin, foundation and launch records with `BETA-WORLD-STAGING.md`, then
   stage with `beta/stage_world.py`.
4. List every field that has no native mapping, and every opening origin blocked by an ancestry trait (Draconic, Elf,
   Halfling, Human, Riverborn), as a ruling request to ChatGPT. Nothing will be invented.
5. Publish only redacted counts, digests and blockers. No activation.

The launch plan is described as provisional creative proposals in a non-native schema. How much of it maps cannot be known
before reading it.
