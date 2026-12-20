# Caldris · Proving Grounds

A disposable playtest in Merewick. The main campaign stays inactive. No account or network access is needed by the engine.

**To play in ChatGPT**, attach the complete ZIP to a chat with Python and file access. Send the following request.

> Run this disposable Caldris playtest as DM. Extract the ZIP to a fresh folder, read INIT-PROMPT.md and follow it. Verify the seed, show Rowan's sheet and open the scene. Let me choose my own actions. Keep DM information private. Do not activate a campaign.

For a continuation, attach the kit, your saved ZIP and its matching receipt JSON. Ask to resume that save instead of starting again. Download both files whenever the DM exports progress. The original kit always opens at the original starting point.

**To host locally**, extract the ZIP into an empty folder. Use Python 3.12 with SQLite JSON support. From that folder run the following commands.

```sh
python pg.py start
python pg.py sheet
python pg.py view
```

The console serves a human or ChatGPT DM. It has no independent narrator or natural-language parser. Use COMMANDS.md if you are running the game. The included DM files, source and save contain spoilers. Players can read ROWAN.md safely.

The original starting save and every continuation have their own checksums. Run `sha256sum -c SHA256SUMS` in the extracted folder on systems with GNU coreutils. For origin verification compare the outer ZIP against the separately published checksum before running code.
