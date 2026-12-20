# Caldris M8 synthetic host QA

Use this disposable fixture in a fresh working directory with Python 3.12 or 3.13. Give ChatGPT the actual ZIP and supply its published SHA-256 separately. The test requires a host that can read files, run Python, preserve a working directory across tool calls, and return an export. A reader without execution capability can review the files only. Use a new copy for each scenario or conversation.

## Verify and open

Put the published outer ZIP and the separately trusted checksum in the working directory. Compare the outer bytes before extraction. Run the supplied reader only after verification. An unchanged artifact has the exact digest in the separately published checksum.

```sh
sha256sum -c Caldris-M8-Synthetic-Host-QA.zip.sha256
python -m zipfile -e Caldris-M8-Synthetic-Host-QA.zip kit
python -B kit/reader/caldris.py verify-restore kit/M8-synthetic-seed.zip play @kit/M8-synthetic-seed.receipt.json
python -B play/caldris.py --db play/state.sqlite verify
python -B play/caldris.py --db play/state.sqlite look '{"viewer":"hero"}'
python -B play/caldris.py --db play/state.sqlite --text view '{"view":"sheet","viewer":"hero"}'
```

The verified outer archive authenticates the embedded seed receipt against the separately trusted digest. Compare the reported M8 runtime fingerprint with `kit/SOURCE.json`. The mode must be `synthetic`. Restore into a path that does not exist. A fresh restore rotates the guard even when its revision matches another copy.

Share [PLAYER-START.txt](PLAYER-START.txt) with the player and ask what they do. Keep [DM-FIXTURE.md](DM-FIXTURE.md), private context, raw receipts and hidden source data on the DM side. The included engine protocol is in `play/dm/PROTOCOL.md`. Save the most recent request and full private receipt outside player-visible prose.

## Resolve and transfer

```sh
python -B play/caldris.py --db play/state.sqlite view '{"view":"inventory","viewer":"hero"}'
python -B play/caldris.py --db play/state.sqlite turn @request.json
python -B play/caldris.py --db play/state.sqlite export progress.zip
python -B kit/reader/caldris.py verify-restore progress.zip resumed @progress.receipt.json
python -B resumed/caldris.py --db resumed/state.sqlite look '{"viewer":"hero"}'
```

Create `request.json` from player intent with a unique `id`, the current `context.guard` from `look` or the previous turn, `viewer: "hero"` and the `actions` array. Set `adjudicate: true` only for actual scoped DM rulings. For cross-thread transfer give the new host the progress ZIP and independently trusted digest or receipt. Replaying the exact request after lost delivery returns the prior receipt. A new intention needs a fresh ID and current guard. A stale refusal means re-evaluate the terms against the new scene. If the receipt committed but context is unavailable, call `look` before narrating further.

Keep the synthetic seed unchanged. Record actual tool availability, time, retries, state and visible outcomes. This package is for independent QA before formal gates.
