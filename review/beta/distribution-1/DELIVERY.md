# Beta 0.1 private host distribution, candidate 1

Directive: `chatgpt-development-handoff` at `dd02f62`, Claude tasks 1–3. This is a preparation candidate for
independent QA. It is not production, it does not activate a campaign, and it contains no private world material.

## Candidate

| | |
|---|---|
| Archive | `Caldris-Beta-0.1-Host-Candidate-1.zip` (13.3 MB, 580 members) |
| SHA-256 | `8c40caaf75901472ff08e79c98c76f7832facf818d185fead47007259a5bdc3d` |
| Source commit | `f2938f7e81d284ebadcc6b9b04ec25b37e1c4590` on `beta-0.1-distribution` (tree `4098694f…`) |
| Lineage | `d0d6acb` (AW-01 integrated candidate) → `4ac6d8d` (issue #19 feature) → this branch |
| Build | `6.0-master-M8.4`, schema 11 |
| Runtime fingerprint | `20311f187be77bd82c7f8b28eafb138d9b165f8bddd9b94a8da4a7766a585585` |
| Reproducible | Two builds of the same commit give identical bytes (fixed timestamps, sorted members) |

Mechanical runtime: no `engine/` file changed since `d0d6acb`. The runtime fingerprint covers `engine/` and
`caldris.py`. `caldris.py` gains command routing only. Save layout and rules are unchanged.

## What is new since `4ac6d8d`

- **`beta/build_distribution.py` and `beta/verify_distribution.py`.** These build a reproducible installed host and
  verify it. Verification checks every member's SHA-256 and the runtime fingerprint. It then runs a host self-test
  with native commands on a synthetic save:
  - host check;
  - Report Bug save, then exact replay;
  - the save unchanged byte for byte;
  - index;
  - export and `verify-restore`, then a replay against the restored save;
  - the no-folder fallback and the download export.

  Finally it runs the targeted regression modules, or the whole suite with `--full`.
- **`beta/stage_world.py`, `BETA-WORLD-STAGING.md` and `tests/test_beta_staging.py`.** A native private-world staging
  workflow and checklist, with the exact input request for the creative baseline (§1 of that document):
  - the six catalogue imports are SHA-pinned;
  - every step is a native command;
  - the run stops at the first failure;
  - the save is inactive (staging mode, zero actors and armed timers, play refused);
  - the export is trusted;
  - the receipt holds counts and digests only.

  Synthetic content only.
- **Bug-report host support.**
  - `beta-host-check` shows the inbox and demonstrates one write and read-back, without claiming persistence.
  - `report-bug-export` writes the files for download and labels them as not persisted.
  - `/mnt/data`, the ChatGPT per-chat sandbox, is classified as temporary.
  - `CALDRIS_EPHEMERAL_ROOTS` declares more temporary folders.
- **`BETA-HOST-SETUP.md`.** Install, inbox configuration, and per-host setup and restore steps for local, ChatGPT and
  adapter hosts, with an honest ChatGPT fallback.

## Verification on this machine

| Check | Python 3.12.3 | Python 3.13.18 |
|---|---|---|
| `verify_distribution.py --full`, run from the extracted archive, workspace on a persistent disk | passed: 731 tests OK, host self-test OK ([log](VERIFIED-py3.12.json)) | passed: 731 tests OK, host self-test OK ([log](VERIFIED-py3.13.json)) |

The 731 tests are the 711 of `d0d6acb`, the 16 bug-report tests and the 4 staging-workflow tests. They run inside the
packaged distribution, not the repository. The Python 3.13 run still emits the known SQLite connection warnings
(BB-07).

## QA instructions (Codex)

```sh
sha256sum -c Caldris-Beta-0.1-Host-Candidate-1.zip.sha256
unzip Caldris-Beta-0.1-Host-Candidate-1.zip && cd Caldris-Beta-0.1-Host-Candidate-1
python3.12 -B beta/verify_distribution.py --workspace <fresh persistent folder> --full
python3.12 -B beta/build_distribution.py f2938f7 <fresh dir>      # from a repo checkout: must reproduce the SHA-256
```

Then, independently:

1. Exercise `Report Bug` through `caldris.py` as `BETA-QUICKSTART.md` describes:
   - bare, with a description, and with mixed capitals;
   - while a decision or a settlement is pending;
   - exact replay, then a conflicting retry;
   - with no folder, a missing folder, a source-tree folder, the save's folder, a temporary folder, and `/mnt/data`;
   - export and restore, then a new process.
2. Run `beta/stage_world.py` with synthetic plans: one ready origin, a blocked ancestry, a tampered archive, and a
   mismatched launch manifest.
3. Check that no report or receipt carries private state: quest truths, pending IDs, or DM or non-public actions.
4. When the private baseline is available, stage it with `BETA-WORLD-STAGING.md` in a private workspace and publish
   only redacted results.

Keep local-folder evidence separate from host persistence. A local run demonstrates the commands, not ChatGPT
persistence.

## Blockers and limitations

- **Private world source not available (blocks actual-world staging).** `Caldris_6.0_DM_Creative_Baseline_v1.0.zip` is
  not in this environment. I searched the filesystem and the upload folders and found nothing. The exact input request
  is `BETA-WORLD-STAGING.md` §1:
  - a reviewed `caldris.m6.1` edition with `synthetic: false`, inside an envelope with its origin records;
  - a launch request with the playable origins and two review passes;
  - an optional foundation file;
  - a private revision note.

  It must be delivered privately, never through Git. No actual-world compatibility is claimed.
- **No ChatGPT Library write demonstrated.** There is no host adapter. On ChatGPT, reports come back as portable
  reports and are exported for the player to download and keep. Cross-chat persistence and interaction latency need
  evidence from the real host.
- **Ancestries.** Five authored ancestries are still blocked as starting choices, each by one trait with no native
  consumer: Draconic, Elf, Halfling, Human and Riverborn. If the world's opening origins need them, that is a finding
  for the audit, not something to work around.
- **Not yet independently reviewed:** issue #19 (`4ac6d8d`) and AW-01 (`d0d6acb`) await Codex. Not merged into
  production. Earlier kits and evidence are unchanged.
