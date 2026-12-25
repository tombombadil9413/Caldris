# CAI-06 · Private beta

The environment owner's authenticated phone preview uses the same URL and save as CAI-05. **Download campaign backup** keeps a copy outside the workspace. The server also writes a private, atomically replaced sibling file ending in `.latest.zip` on startup and after each committed submission. A failed backup displays a warning on the confirmed turn. Keep periodic downloads in a private location; they include the campaign's unrevealed content.

## Running and updating

Use Python 3.12 or newer from the repository root. Supply the existing campaign and the single current playtest ledger:

```sh
python -m application serve-language hollow.sqlite --evening --private-beta --luna-ledger luna-budget.sqlite
```

The standard invocation listens on loopback. The owner-only Cloud preview uses its assigned port, the exact matching `CODEX_PREVIEW_HOST` and `--bind 0.0.0.0`. Register that command with the Cloud preview launcher for restart on wake. The launcher has a limited environment. The beta starts in offline mode if the managed OpenAI binding is absent, indicates that in the journal and still supports listed actions. Live Luna requires a process with the managed HTTP credential. Keep its value out of launcher arguments, files and backups.

Before updating, download a backup or run the snapshot command below. Stop the serving process, update the code and start the new version against the same files. The private beta preserves the CAI-05 campaign, request and accounting schemas. A restarted process can replay the original request and recover its receipt.

## When a response is lost

The browser records the request ID, revision and submitted action on this device before submitting. An acknowledged result clears that record. After an interruption, reopen the same preview and choose **Recover last turn**. The app resends the original envelope. A committed turn returns its receipt; an unsent turn can execute if its original revision still matches. A stale request is declined. Clearing browser storage removes the prompt. Canonical campaign progress remains in the server save.

## Backups and restore

```sh
python -m application.recovery snapshot hollow.sqlite luna-budget.sqlite before-update.zip
python -m application.recovery restore before-update.zip restored --sha256 SAVED_DIGEST
python -m application serve-language restored/campaign.sqlite --evening
```

The snapshot command prints the archive's SHA-256. A browser download includes the digest in its filename. Use an archive obtained from your own authenticated preview; a digest supplied by an unrelated sender cannot establish trust. Restore verifies the digest, inventory, format, engine build, database checksums, engine invariants, save identity and revision. It writes only to a new directory. The app can keep serving while a backup is created; writes are briefly locked across all three databases.

A restored directory contains the campaign, request journal and an audit copy of the spending ledger with its calls and outstanding reservations. To resume paid play, point the restored campaign at the **current live ledger**. Archived accounting copies are refused as live ledgers. If the live ledger is lost, continue offline until its spending and pending calls have been reconciled with provider records.

The link and automatic local archive depend on the Cloud workspace continuing to exist. A personal download survives workspace loss. Phone usability after a real environment sleep remains an owner acceptance check.
