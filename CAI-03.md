# CAI-03 · Enter The Hollow Throne

The phone playtest follows a Level 1 human dock porter into Varrow's market square. Choose the Guild Hall or Oriel’s Scroll Shop and reopen the journal to see your character at the destination. The playtest ends at the door.

From the repository root, using Python 3.12 or newer:

```sh
python -m application init-hollow hollow.sqlite
python -m application serve-hollow hollow.sqlite
```

Open http://127.0.0.1:8765/. Initialization verifies the handover kit against the digest in its START file, verifies the staging archive, and uses the engine's branch operation to create a distinct save identity. Each playthrough requires a fresh filename. Restart with the same serve command to resume.

The first screen displays the engine's activation statement for this save. The player's activation button is bound to that exact statement. The character is a nameable preset based on the handover's Varrow example, with Storm Spark and Umbra Veil and no starting gear. Name and confirmation are separate engine transactions. Route buttons use three authored walking routes. The application enables the engine's DM travel interface only for an exact match to a listed action at the player's current location. Receipts, player location, time and the draft come from the engine. The deterministic provider remains in use.

Run `python -m unittest discover -s tests -p 'test_cai*.py'` for the application suite. Both destinations are tested against separate copies of the real baseline, including activation, draft review, refused out-of-order choices, retry and reopen.
