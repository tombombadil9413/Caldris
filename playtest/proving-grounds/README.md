# Merewick · Proving Grounds PG-0.2

[Download the playable ZIP](https://raw.githubusercontent.com/tombombadil9413/Caldris/6ba45be89cfe4372aa1f78103174da93fca8b156/Caldris-Proving-Grounds-PG-0.2.zip) · [SHA-256](https://raw.githubusercontent.com/tombombadil9413/Caldris/6ba45be89cfe4372aa1f78103174da93fca8b156/Caldris-Proving-Grounds-PG-0.2.sha256.txt) · [Start here](START-HERE.md) · [Rowan's opening sheet](ROWAN.md)

This is a disposable ChatGPT DM playtest on M6.1, schema 8. Start with a clean copy. The campaign is inactive. No M7 work or production merge is included. Everything below is for reviewers and may contain spoilers.

## What to try

Play freely for ten meaningful turns. Give Rowan a reason to leave the inn or stay, try a request that can be declined, and change a plan midway through the session. Export and resume in a different chat. Check whether people remember what they witnessed, whether a turn can be continued without repeating it, and whether the prose gives you enough information to make your own choices. Keep the controlled trials separate. Record observed time to first substantive narration, full response time, calls, missing context, unsolicited actions and any unexplained facts. A test run can end without a battle or a quest.

## Provenance and implementation decisions

* [Review](../../review/m61/CHATGPT-INITIAL-REVIEW.md) at 586357f. [World draft](world.draft.json) and [DM handoff](DM-HANDOFF.md) are byte-identical to ChatGPT's bb08bb5. The current [prompt](INIT-PROMPT.md) and [commands and event mapping](COMMANDS.md) supersede the handoff's older integration notes. Claude's PG-0.1 at 7116ad0 informed the compact console and transfer checks. The implementation uses native schema 8 identity, travel and scheduling throughout.
* The builder checks the draft and imports a derived synthetic edition with a midnight anchor, seven trial weekday labels and explicit commitments. It verifies readiness and uses creation, introduction, commerce and advance operations. Six actual places, six routes, eight NPCs, three factions and three optional quests share canonical IDs. No legacy duplicate places. The clock advances 28,800 seconds to the opening. No deadline is assigned to the quests.
* The builder verifies the M6.1 staging receipt and copies the ten referenced catalogue records with dependencies. Human ancestry remains staged. The explicit pg.human test profile has no traits, and the test origin grants no automatic perks. NPCs have conservative level 1 Unkindled test sheets and normal starting budgets. Their authored occupations imply no special mechanical powers. Trial finances and placeholder sheets are unsuitable as campaign world data.
* One eight-loaf retail offer at 3 copper each and a 50 copper till deposit support real commerce and the single funded wage. A private settlement changes one local feature. Separate operations are required for travel, social transmission and economic effects. The DM decides availability and consent. Documents and disputed objects are narrative evidence. Property, lease, station and tool transactions for those objects remain unsupported.
* The DM console checks the edition and mode, uses the native guard, recovers the original guard on exact retries and validates the save receipt on transfer. It requires a trusted DM. Files and private command output contain secrets. The packaged engine does not provide its own narrator.

## Review checks

[Both failures reproduced](evidence/reproduction.txt) on 586357f. Commit 643a632 isolates the corrections and [two new tests](../../tests/test_pg_review.py). A migrated schema 7 delivery now retains its due time, original receipts and log with a null settlement time. A delivery alone establishes no applied consequence. Unauthored road shapes remain absent even on survey and restore. Explicit unsupported path evidence is rejected, while topology and measured distance remain usable. [All 204 tests passed](evidence/regression.txt) in 96.859 seconds.

## Measured host trial

[Package verification](evidence/package.json) · [Raw trials and individual commands](evidence/trial.json) · [Earlier practice control](evidence/practice-before-packaging.json)

The released ZIP was unpacked outside the repository. All 56 entries passed ZIP and member checks. A fresh start reproduced the sheet. A purchase, export, restore in another slot and retry preserved one purchase. The published download also matched the local ZIP byte for byte.

| Disposable control | Fresh CLI calls | Sum of command times | Observed outcome |
|---|---:|---:|---|
| Interaction and interruption | 34 | 5.450 s | 4,758 → 4,755 copper. A 110 m walk took 317 s. On a later walk a private barrier stopped travel after 10 s. Transfer, settlement and 307 s remaining led to arrival at 10:05:07. |
| Conversation | 18 | 3.139 s | Native adjudication recorded a witnessed request and separate voluntary acceptance. The NPC memory and active quest survived transfer. |
| Practice | 15 | 2.478 s | Mend restored 4 HP. Sun Dart missed on a natural 1. Both cost 1 MP. An earlier independent run hit for 6. |
| Consequential week | 27 | 4.484 s | Eight private decisions, a conditional trigger after actual arrival at 67,380 s, one wage at 115,200 s and zero accepted quests. |
| Quiet week | 1 | 0.052 s | A single advance of 604,800 s on a matched fixture without the timers or wage contract. |

Single Linux runs with Python 3.12.14 and SQLite 3.53.1. The first four rows include reads, process startup, validation and nine deliberately rejected requests across the controls. Timing excludes fixture preparation, external assertions, DM thinking, narration and network latency. The quiet control times only the native advance. These measurements cannot establish chat latency, prose quality, percentiles or release acceptance.

## Reproduce from the repository root

Use a fresh output directory and normal Python assertions. New builds receive fresh save identities and checksums. Dice results and initiative order vary. To repeat the trials on the exact published save, use the downloaded and extracted kit as the argument to trial.py.

```sh
python -B -m unittest discover -s tests -v
python -B playtest/proving-grounds/package.py /tmp/pg-release
python -m zipfile -e /tmp/pg-release/Caldris-Proving-Grounds-PG-0.2.zip /tmp/pg-extracted
python -B playtest/proving-grounds/trial.py /tmp/pg-extracted
```

The trial driver runs every control in disposable slots and queries their database read-only for independent assertions. The distributed kit contains no trial slots.
