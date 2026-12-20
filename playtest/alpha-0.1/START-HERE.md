# Caldris · Controlled alpha A0.1

This is a disposable, synthetic alpha playtest in Merewick. It uses the Proving Grounds world and opening, Rowan Vale or a character you create natively, and it runs on the M8 production runtime (build 6.0-master-M8.0). It is not M8 acceptance and not a campaign. The DM reads the scene with one call and commits each turn with one call. The main campaign stays inactive, and the engine needs no network access or account.

## 1 · Verify before running anything

Get the outer ZIP's SHA-256 from a source other than the ZIP itself: the published `.sha256.txt`, the README on GitHub, or the person who gave you the kit. Then run the following with Python's standard library only. Nothing from the archive is executed in this step.

```python
import hashlib, io, zipfile, pathlib
EXPECTED = "PASTE-THE-64-HEX-SHA-256"
data = pathlib.Path("Caldris-Controlled-Alpha-A0.1.zip").read_bytes()
assert hashlib.sha256(data).hexdigest() == EXPECTED, "wrong or altered archive: stop"
z = zipfile.ZipFile(io.BytesIO(data))           # extract the bytes that were checked
assert all(not n.startswith(("/", "\\")) and ".." not in n.split("/") for n in z.namelist())
z.extractall("a01")
for line in pathlib.Path("a01/SHA256SUMS").read_text().splitlines():
    digest, name = line.split("  ", 1)
    assert hashlib.sha256(pathlib.Path("a01", name).read_bytes()).hexdigest() == digest, name
print("verified", EXPECTED)
```

If any assertion fails, stop. Do not run code from that archive.

## 2 · Play in ChatGPT

Attach the ZIP to a chat that has Python and file access, then send this message with the pinned digest filled in:

> Run this disposable Caldris playtest as DM. The SHA-256 of Caldris-Controlled-Alpha-A0.1.zip is ⟨digest⟩. Verify it with the standard-library bootstrap in START-HERE.md before running anything, extract it to a fresh folder, then read INIT-PROMPT.md and follow it. Show my character's sheet and open the scene. Let me choose my own actions. Keep DM information private. Do not activate a campaign.

If the chat cannot fetch the ZIP from GitHub, download it yourself and upload it. Verification is the same either way.

**To continue in a new chat:** attach the kit and your saved `progress-N.zip`, give the save's SHA-256 (the DM shows it after every save), and ask to resume that save. A receipt file alone is weaker evidence, because it travels with the archive. The original kit always opens at the original starting point.

## 3 · Host locally

Use Python 3.12 or later with SQLite JSON support. Run these from the extracted folder:

```sh
python pg.py start
python pg.py --text show sheet
python pg.py look
```

The console serves a human or ChatGPT DM. It has no narrator and no natural-language parser. `COMMANDS.md` is for whoever runs the game. The DM files, the source and the save all contain spoilers. `QUICKSTART.md`, `ROWAN.md`, `AVAILABILITY.md` and the output of `show … --text` are safe for players. The DM's rules of operation are in `DM-PROTOCOL.md`.
