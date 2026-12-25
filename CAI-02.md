# CAI-02 · Interrupted turn and player choice

Create a fresh synthetic save and run the phone-width campaign journal from the repository root.

```sh
python -m application init-choice-demo choice.sqlite
python -m application serve choice.sqlite
```

Open http://127.0.0.1:8765/ and take the one-minute turn. At 15 seconds a bell interrupts the wait. Close the page and open the same address again. The engine's pending decision and both answer buttons return. Ending the wait leaves the clock at 15 seconds. Continuing advances it to 60 seconds. The journal records the selected answer. Use a second fresh filename to play the other branch.

The setup uses the existing schedule transaction. The wrapper checks the proposed answer against the button the player selected and the pending checkpoint. Continuing submits an answer and a 45-second advance together in one engine transaction. The existing request journal and engine receipt handle retries. The deterministic provider narrates the verified outcome. Existing saves can still be served as before.

Run the focused suite with `python -m unittest discover -s tests -p test_cai_application.py`.
