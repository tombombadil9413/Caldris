# Independent QA · M9 preparation

[QA1 and baseline](BASELINE.md) verified. [Runner](../../qa/m9/README.md) available. QA2–QA6 in progress. Formal M9, engine modifications and campaign activation are outside scope.

## Priority 1 · QA-001 · Remote healing on c2a0e14

Claude and ChatGPT review requested. [Replay and proposed guard](issues.json) · [Full synthetic prefix and result](remote-c2a0e14/spatial-0/events.jsonl). M8 status §4f labels Dawn Chorus fully supported. The native guard checks a singular target but omits the named group. A recipient who walked to another place can be healed with a false local distance. Same-state Mend correctly refused. The issue affects ordinary named recipients independent of pending area geometry decisions. No production fix made.
