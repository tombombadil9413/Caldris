# Caldris Beta 0.1: private host distribution, setup and restore

This is a private-beta host candidate for independent QA. It is not production, it does not activate the campaign,
and it contains no private world material. The checksum, the runtime pin and the QA instructions for this candidate
are in the delivery note that accompanies the archive.

## 1. What the distribution contains

`Caldris-Beta-0.1-Host-Candidate-N.zip` is built reproducibly from one commit by `beta/build_distribution.py`. It holds:

- **the native runtime:** `engine/`, `caldris.py`, `catalogues/`, `authoring/` and `dm/PROTOCOL.md`, including the AW-01
  readiness correction;
- **the beta host tools in `beta/`:**
  - the `Report Bug` inbox (`bugreport.py`);
  - `beta-host-check`;
  - the private-world staging workflow (`stage_world.py`);
  - the distribution verifier;
- **the five pinned catalogue source archives**, which the staging workflow imports;
- **the docs:** `BETA-QUICKSTART.md` (the player and host commands), this file, `BETA-WORLD-STAGING.md` and the beta backlog;
- **`tests/`**, with the historical checkpoints and evidence the regression suite reads;
- **`DISTRIBUTION.json`**: the commit, tree, build, runtime fingerprint and the SHA-256 of every member.

The bug-report tool is a host tool. It is not bundled in save archives. Run every command from the installed
distribution, never from a restored save folder.

## 2. Install and verify (any host)

```sh
sha256sum -c Caldris-Beta-0.1-Host-Candidate-N.zip.sha256      # must match the published checksum
unzip Caldris-Beta-0.1-Host-Candidate-N.zip && cd Caldris-Beta-0.1-Host-Candidate-N
python3.12 -B beta/verify_distribution.py --workspace /private/caldris-beta/workspace
```

The verifier checks every member's digest and the runtime fingerprint, then runs a host self-test with native commands
on a disposable synthetic save in the workspace, then the targeted regression modules. Add `--full` for the whole
suite. It writes `VERIFIED.json`. If any check fails, stop and report it.

## 3. Configure the persistent bug-report inbox

Set one of these, in order of preference:

```sh
export CALDRIS_BETA_WORKSPACE=/private/caldris-beta/workspace     # reports go to <workspace>/bug-reports/
export CALDRIS_BUG_INBOX=/persistent/folder/for/reports           # explicit folder mapping
```

A request can also name `inbox`. The folder must already exist, be outside the distribution and be separate from the
save's folder. Then run:

```sh
python3.12 -B caldris.py beta-host-check '{}'
```

It shows the folder that will be used and whether it is classified as temporary. It writes, reads back and removes a
probe file. A successful check proves only that the folder is writable **now**. Persistence is demonstrated only by
reading a report back in a new session after the host has restarted.

## 4. Host-specific steps

### Local or desktop host (persistent disk)

1. Install and verify as in section 2.
2. Create `<workspace>/bug-reports/` on a persistent disk and set `CALDRIS_BETA_WORKSPACE`.
3. Run `beta-host-check`.
4. Resume a save with `verify-restore <save.zip> <fresh-folder> <trusted sha256>` (see `dm/PROTOCOL.md`). Reports
   survive save restore because they live outside the save.
5. To demonstrate persistence:
   - file a report;
   - close everything and start a new session;
   - run `report-bug-index '{}'` and confirm the report is listed.

### ChatGPT host (code execution sandbox)

The engineering side has **not** demonstrated a native ChatGPT Library write. To my knowledge, code that runs in a
ChatGPT chat writes only to that chat's sandbox (`/mnt/data`), which is not kept across chats, and it cannot write
into the Library itself. I have not been able to confirm current ChatGPT behaviour from here. Until a host adapter
that writes to persistent storage exists, and a report has been read back in a new chat, treat ChatGPT as having
**no persistent inbox**. The tool enforces this: `/mnt/data` is classified as temporary, so `report-bug` refuses to
claim it saved anything there.

Each chat session:

1. Upload `Caldris-Beta-0.1-Host-Candidate-N.zip`. Compare its SHA-256 with the published checksum, stated in the chat.
2. Unzip it in `/mnt/data` and run `python3 -B beta/verify_distribution.py`. With no workspace it labels the run as
   temporary, which is correct here.
3. Upload the latest save archive and its receipt. Run
   `python3 -B caldris.py verify-restore save.zip slot @save.receipt.json`, then `--db slot/state.sqlite look '{}'`.
4. For a bug report, route `Report Bug` to `report-bug` without an inbox. The result is `saved: false` with a portable
   report. Then:
   ```sh
   python3 -B caldris.py report-bug-export '{"portable": <portable from the result>, "folder": "/mnt/data/outbox"}'
   ```
   Offer both `BR-….md` and `BR-….json` as downloads. Tell the player plainly that the report is **not** stored until
   they keep the files, for example in the ChatGPT Library or their own storage.
5. Before ending the chat, export the save as usual (`dm/PROTOCOL.md` §5) and give the player the archive, the receipt
   and the digest.

To review reports kept by the player, upload them into a folder in a later chat, for example `/mnt/data/reports/`,
and run:

```sh
python3 -B caldris.py report-bug-index '{"inbox":"/mnt/data/reports","allow_ephemeral":true}'
```

`allow_ephemeral` is the explicit acknowledgment that this folder is temporary.

### Other persistent storage (adapter)

If a host offers a writable persistent folder, map it with `CALDRIS_BUG_INBOX` or `inbox`. Examples are a mounted
drive, or a connector that synchronises a local folder. If the host's own temporary paths are not the system temporary
folder or `/mnt/data`, add them to `CALDRIS_EPHEMERAL_ROOTS`, separated by the OS path separator. Claim persistence
only after reading a report back in a new session.

## 5. Restore checklist

- [ ] Distribution checksum matches the published one; `verify_distribution.py` passes.
- [ ] Save restored with `verify-restore` and a separately trusted digest.
- [ ] Inbox configured and `beta-host-check` passes, or, on ChatGPT, the portable and export fallback is announced to
      the player.
- [ ] After a new session, `report-bug-index` lists earlier reports. Only then is persistence claimed.

## 6. Limitations

- No ChatGPT Library write, and no cross-chat persistence, has been demonstrated. Interaction latency on ChatGPT has
  not been measured.
- The actual private world has not been staged. See `BETA-WORLD-STAGING.md`.
- The known beta backlog items still apply (`review/m8/BETA-BACKLOG.md`).
