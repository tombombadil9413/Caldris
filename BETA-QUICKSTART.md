# Caldris Beta 0.1 quickstart: reporting a bug

This covers the in-game bug report command (issue #19). It is a host-level support tool. It is not a game rule and does
not change play.

## For the player

Type either of these as a message of its own, outside the story. Capitalisation does not matter.

- `Report Bug` records what just happened; nothing more is asked.
- `Report Bug: <what went wrong>` records your words exactly as written.

Reporting does not pass story time, roll dice, change your character or the world, use your turn, or answer a waiting
decision. You get the report's ID (for example `BR-1a2b3c4d5e6f7a8b`) and where it was saved. To add detail later,
quote the report ID.

If the host cannot save the report, it tells you plainly that it was **not** saved and gives you the report to keep. It
is never claimed as saved when it was not.

## For the host (DM)

Route a standalone `Report Bug` message to the reporting command instead of a turn. Use a fresh request ID, as for
turns. Pass the player's message unchanged.

```sh
python caldris.py --db state.sqlite report-bug '{"id":"bug-0007","message":"Report Bug: the gate opened twice","viewer":"pc"}'
```

Optional fields, all recorded as host-supplied:

- `expected` and `observed`, when they are known;
- `last_error`, the error text of the last rejected request, since rejected requests are not stored in the save;
- `host`, the host name.

Never pass hidden reasoning, private plot notes or unrelated chat.

### Persistent inbox

Reports go to one folder, chosen in this order:

1. the request's `inbox`, a folder mapping for the host, such as a persistent ChatGPT Library folder or another
   persistent drive;
2. the `CALDRIS_BUG_INBOX` environment variable;
3. `CALDRIS_BETA_WORKSPACE/bug-reports/`, the canonical location inside the private Beta 0.1 campaign workspace.

The folder must already exist. It must be outside the Caldris source tree and separate from the save's own folder.
Temporary storage is refused, because it does not persist. Nothing is published to GitHub. Each report is a
`BR-….md` file with a `BR-….json` sidecar.

The report captures only what the save already shows the player, read without any write:

- the time, report ID and build;
- the runtime fingerprint, which matches a save export's;
- the save ID and revision, and the in-world second;
- the viewer's place, by ID only;
- the last transaction's identifiers (revision, receipt digest, dice slots), never its content;
- whether a decision or a private settlement is waiting, with the decision's visible prompt only.

The save does not record what the player was shown for a transaction, so the report never copies transaction content
or results: they could hold DM adjudication. The host passes what it actually showed the player as `shown`, which the
report labels as host-supplied, like `expected`, `observed` and `last_error`. The player's words are kept verbatim
(`description_verbatim`, trailing spaces included); `description` is a trimmed copy for indexing. A missing
description is marked as inferred and unconfirmed. The status is `unreviewed`.

The Markdown file is written first and the JSON sidecar last. A retry checks both files and rebuilds a missing or
altered Markdown from the sidecar. A report that cannot be read back is never acknowledged. A portable report is
validated before filing: its schema, its canonical ID (derived from the save ID and request ID), and that it stays
inside the inbox. The index lists invalid files separately instead of trusting them.

Reports live outside the save, so they survive export, restore and a new chat, provided the host keeps the same
persistent folder. An exact retry of the same request returns the same report and never creates a second one.

When a report could not be saved, the response holds a `portable` report. Keep it and persist it later:

```sh
python caldris.py report-bug-file '{"portable":{...},"inbox":"/persistent/bug-reports"}'
```

### Review (separate from reporting)

```sh
python caldris.py report-bug-index '{}'                                     # unreviewed reports, oldest first
python caldris.py report-bug-index '{"status":"all"}'
python caldris.py report-bug-clarify '{"report":"BR-…","id":"c1","text":"It happened on the second roll"}'
python caldris.py report-bug-mark '{"report":"BR-…","status":"triaged","note":"Reproduced on a synthetic save"}'
```

Statuses are `unreviewed`, `triaged`, `duplicate`, `resolved` and `wontfix`. Reporting never triages or fixes anything.

### Host check and download fallback

```sh
python caldris.py beta-host-check '{}'                                       # which folder, temporary or not, one write verified
python caldris.py report-bug-export '{"portable":{...},"folder":"/mnt/data/outbox"}'   # files for download, NOT persisted
```

On a ChatGPT host, `/mnt/data` is treated as temporary, so reports there come back as portable reports to export
and download. Installation, setup and restore for each host are in [BETA-HOST-SETUP.md](BETA-HOST-SETUP.md).

### Limitations

- The tool lives in `beta/` and is not bundled in save archives. Run it from the installed Caldris host, not from a
  restored save folder.
- Persistence is only as durable as the folder the host maps. A host without writable persistent storage gets the
  portable report instead.
- Two bare reports with the same request ID on the same save are the same report. Use a new request ID for each
  incident.
