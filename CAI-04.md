# CAI-04 · Travel in your own words

Resume an existing CAI-03 playtest save from the repository root with Python 3.12 or newer.

```sh
python -m application serve-language hollow.sqlite
```

Open http://127.0.0.1:8765/. At either destination you can walk back to the market square. At the square, type “I’ll go inside”. The narrator asks which destination you mean. Answer “the Guild Hall” or “Oriel’s scroll shop”. Reopen the page to see your saved location. The destination buttons remain available.

The default preview uses a deterministic offline interpreter with a small English travel vocabulary. It supports a destination name or a short request such as “I’d like to walk to the market square”. The application sends only the instruction and currently offered labels to the interpreter. It validates the structured selection, constructs the engine action, and displays the recorded outcome. Clarifications, refusals and interpreter failures leave mechanical state untouched. Receipts and request IDs retain their existing retry behavior.

A local Chat Completions-compatible runtime can be selected with `--local-model MODEL_ID --model-port PORT` on the same serve command. It must already be running on loopback with the selected model loaded. The adapter contract is tested with simulated responses. With no model flag, serve-language stays offline. For the approved hosted configuration, use the OpenAI playtest instructions below.

Run `python -m unittest discover -s tests -p 'test_cai*.py'` for the application suite.

## OpenAI playtest

Use one durable ledger across this playtest's campaigns and processes. Initialize it once from the repository root, then select the hosted backend. Keep the ledger with the campaign backups. A missing ledger stops startup.

```sh
python -c "from application.luna import initialize; initialize('luna-budget.sqlite')"
python -m application serve-language hollow.sqlite --luna-ledger luna-budget.sqlite
```

The server uses the environment credential named `OPEN_AI_KEY` for `api.openai.com`. Typed travel requests use the Responses API with `gpt-6-luna`, high reasoning, standard processing and no tools. A confirmed typed arrival gets a second call to choose among engine-grounded scene lines. A narration failure falls back to the verified receipt. Destination buttons stay usable without inference.

The lifetime allowance is $20 for calls through this ledger. Each call reserves its maximum cost before sending, based on $0.10/M input tokens, $0.50/M output tokens, the full context window and a 2,048-token output limit including reasoning. Actual reported tokens settle the reservation, with cached input conservatively counted at the standard price. Lost responses retain their reservation. Confirmed pre-generation credit refusals cost zero. Each request ID can send at most one call per phase, even after restart. Inspect totals with `SELECT SUM(amount)/1e9 FROM calls` in SQLite. Provider-side project limits cover uses of the same key outside Caldris.
