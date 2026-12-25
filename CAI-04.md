# CAI-04 · Travel in your own words

Resume an existing CAI-03 playtest save from the repository root with Python 3.12 or newer.

```sh
python -m application serve-language hollow.sqlite
```

Open http://127.0.0.1:8765/. At either destination you can walk back to the market square. At the square, type “I’ll go inside”. The narrator asks which destination you mean. Answer “the Guild Hall” or “Oriel’s scroll shop”. Reopen the page to see your saved location. The destination buttons remain available.

The default preview uses a deterministic offline interpreter with a small English travel vocabulary. It supports a destination name or a short request such as “I’d like to walk to the market square”. The application sends only the instruction and currently offered labels to the interpreter. It validates the structured selection, constructs the engine action, and displays the recorded outcome. Clarifications, refusals and interpreter failures leave mechanical state untouched. Receipts and request IDs retain their existing retry behavior.

A local Chat Completions-compatible runtime can be selected with `--local-model MODEL_ID --model-port PORT` on the same serve command. It must already be running on loopback with the selected model loaded. The adapter contract is tested with simulated responses. The shared preview uses no hosted provider, credentials or paid calls. Live model quality and hosted spending controls still need verification after provider selection.

Run `python -m unittest discover -s tests -p 'test_cai*.py'` for the application suite.
