# CAI-01 · Standalone application integration

The frozen engine can run inside a standalone Python application. This proof exposes one existing action, waiting one minute, through a local single-player browser form. The engine decides how much time actually passes. A scheduled decision can interrupt the wait. The demo uses a fresh synthetic save and the deterministic mock provider.

## Run it

Use Python 3.12 or newer from the repository root. Dependencies are all in the standard library.

```sh
python -m application init-demo demo.sqlite
python -m application serve demo.sqlite
```

Open http://127.0.0.1:8765/ on the same device. Submit **Wait one minute**. The campaign journal shows the clock, revision and verified narration. Open an entry in Turn history to inspect its engine receipt. The ten most recent application turns are available after a refresh or restart. Try another phrase to see a refusal. Stop with Ctrl-C. Run the same serve command to resume. Initialization is only for a new demo and refuses to overwrite an existing file. To inspect the engine state directly through the wrapper, run `python -m application state demo.sqlite`.

```sh
python -m unittest discover -s tests -p 'test_cai_application.py' -v
python -m unittest discover -s tests
```

The restart test needs permission to open a loopback socket. It starts two independent server processes on operating-system-assigned ports.

## Execution and trust

1. Each rendered form gets a unique request ID and the displayed campaign revision. The application reads a consistent session and guard with the engine's existing `host.look` interface.
2. A provider receives only the player instruction and a copy of session state. The application checks the proposal's exact fields, types, operation and duration. It builds the guarded engine request itself. The provider contract has two methods, `propose` and `narrate`. A developer can supply another adapter through `Game(save, provider)`.
3. A companion SQLite journal records the intent, revision and frozen request or refusal under the campaign identity and request ID. A retry with the same input reuses the stored envelope, including the original guard. Conflicting reuse is refused.
4. The engine's existing `host.turn` calls `kernel.transact`. One SQLite transaction validates the guard, applies mechanics and stores the receipt. The engine rolls back refused turns. Its transaction log also serializes concurrent retries.
5. The wrapper checks a successful turn against the receipt read from the engine log. Only then does it request narration. For this action the narrator can select a fixed phrase and echo the actual elapsed time. The application checks both fields and renders the text. An invented result or narration failure leaves the player with the real receipt and a narration error. An operational failure with no verified outcome yields an HTTP error.
6. A crash can leave an envelope in the companion journal before the engine runs, or after the engine commits but before the browser gets a reply. Replaying that envelope either executes it once or recovers the original engine receipt. A changed revision prevents an unexecuted stale intention from being applied later.

## Boundaries and risks

- Keep the campaign file and its sibling `.requests.sqlite` file together. Shut down the application before copying them. The engine file owns state and committed receipts. The companion records request identity and refusals. The frozen engine's portable export workflow has no application companion-file backup contract.
- The HTML form fits a narrow screen. The default server listens on loopback. An owner-only workspace preview can bind to its configured port using `--bind 0.0.0.0` and `CODEX_PREVIEW_HOST` set to the exact preview hostname. The preview gateway controls access. The tests cover HTTP submission and restart. Physical phone usability and a full play session still need evaluation.
- Only the wait command and its narration format are integrated. A live campaign may need a decision or settlement that the form cannot yet express. The engine retains its normal staging and activation checks. No world setup is required for the demonstration.
- A future provider adapter is trusted application code. Remote model responses should enter only as data through its structured response boundary. Free-form mechanical narration would lose the verification provided by this template.

## Proposed next milestone for approval

Run one short mobile play session using a small, agreed set of existing actions, including one interrupted action and its required response. Check that the player can identify what happened, make the next choice and resume after closing the app. Use those observations to choose the next integration work.
