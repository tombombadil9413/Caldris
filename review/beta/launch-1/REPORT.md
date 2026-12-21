# Beta 0.1 launch candidate 1: activation, actual-world staging and acceptance (redacted)

Directive: `chatgpt-development-handoff` at `7a11065`, plus the player's decisions of 2026-12-21:
- implement activation;
- require a verified world, a valid launch and explicit player confirmation;
- use the five supported ancestries;
- defer other mechanics;
- host on ChatGPT;
- skip the Merewick test beta;
- play *The Hollow Throne*;
- run targeted activation and actual-gameplay acceptance.

This file holds **counts, digests and findings only**. Private world content stays in a private workspace outside Git,
and the private launch package is never committed. **The campaign is not active.** The staged world inside the
package is inactive. Only a disposable acceptance copy was activated.

## Candidate

| | |
|---|---|
| Distribution | `Caldris-Beta-0.1-Host-Candidate-3.zip`, SHA-256 `fa387311380710ca0ae0963349a77cc811f7070102d58b65e59e462eaaa677f5`, 585 members |
| Source | `dc888fa03363a8eb24662f6139088b8af5ca65c4` on `beta-0.1-launch` (from candidate 2 `bc9896f`) |
| Reproducible | Two builds gave identical bytes |
| Runtime fingerprint | `ea9906d12822b394f2a9bab45b10514814792cd1a177866f52c0862cc1ed74d9`. It changed from candidate 2 because the engine gained activation. The staged world was exported by this exact runtime |
| Private launch package | `Caldris-Beta-0.1-Private-Launch.zip`, SHA-256 `64933c9f825b7aadc11cfbe8c4a8751c2589d5bb19b1922273232818d20c9306`, 11 members. **Private and not in Git**; it is handed to the ChatGPT host privately |

## 1. Activation (engine)

- **Design.** One DM-route transaction with the reserved receipt ID `campaign-activation`. No schema change and no new
  module, so save layout and migrations are untouched. Mode stays `staging` and is never relabelled synthetic. Play
  in staging is legal only while a valid receipt exists. The contract is in `BETA-LAUNCH.md` §1.
- **Code.**
  - `engine/kernel.py`: the gate, the reserved receipt, and the action routed as DM-only.
  - `engine/scope.py`: `activate`, `statement`, `activation_statement`, `audit_activation`; readiness now reports
    `campaign_active`.
  - `engine/timeline.py`: the audit checks the receipt and requires armed absolute events in a live campaign.
  - `engine/world.py`: an edition appended to a live campaign is armed, as in synthetic play.
  - `engine/characters.py`: once active, creation is limited to the launch's origins.
  - `caldris.py`: the read-only queries `campaign-status` and `activation-statement`.
- **Tests.** `tests/test_beta_activation.py` has 8 tests on a nonprivate real-mode fixture, each passing on Python 3.12
  and 3.13:
  - **refused before activation:** play, character drafts, and the player route;
  - **refused requests:** wrong save, wrong edition, tampered manifest, unpinned origin, an authorizer other than the
    player, a wrong statement, missing authorization, a missing or stale guard, a wrong receipt ID, and extra
    actions;
  - **one transition:** one transition with an exact replay, a conflicting retry refused, and the mode left unchanged;
  - **rollback:** a failure inside activation rolls everything back;
  - **create, play, save, restore:** an armed milestone fires after restore;
  - **forged receipt:** verify rejects it;
  - **CLI:** the CLI path;
  - **synthetic saves:** a synthetic save cannot be activated.

## 2. Actual world: intake, conversion, staging (private workspace)

- **Source.**
  - The attached `Caldris_6.0_DM_Creative_Baseline_v1.0.zip` is 223937 bytes with SHA-256 `a12febae…6b65`, the
    recorded values.
  - The ZIP integrity test passes; it has 18 flat members.
  - All 17 internal manifest digests verified.
  - The original is kept read-only and byte-identical.
- **Native `world-check` on the reviewed edition (unchanged).** It passes:
  - stage reviewed, revision 1;
  - 168 places, 182 routes, 170 NPCs, 31 factions, 33 quests and 12 milestones, plus the calendar and other canon;
  - the world tranche satisfies 25/6/2; the character and adaptive tranches are not authored.
- **Conversion.** Done by `beta/convert_baseline.py`, with no authored content. The derived edition differs from the
  reviewed one by exactly **30 added fields**, with nothing removed or changed:
  - **Calendar anchor and weekdays (2 fields),** from the plan's `calendar_anchor`. The authored weekday anchor
    agrees, and the native calendar reproduces the authored start date, weekday and hour exactly.
  - **12 milestone `trigger: absolute` and 12 `effect: private`,** each from an occurrence that matches by ID,
    second and scope, with a "private scoped adjudication" policy.
  - **4 fixed-deadline `trigger: absolute`,** each from an occurrence that matches by ID and second.
  - **12 origin records:** the proposal's place, the five executable ancestries, and no spells, techniques or gear.
- **Staging.** `beta/stage_world.py` completes every step:
  - Readiness passes for all 12 origins: `ready: true`, `campaign_active: false`.
  - The save holds 1,442 content revisions (1,430 catalogue records plus 12 origins). It is in staging mode, with 0
    actors and 0 armed timers. The export is trusted.
  - The launch manifest is `0fbc20f27a28a81c1f5886bebcbfd417843d29cc1c29b81b8546257e86056bb4`.

## 3. Acceptance (disposable copy, restored from the staged export)

Every step ran through the native CLI and `turn`, as the ChatGPT host would. The authorization statement for this copy
was supplied under the player's instruction to run targeted activation acceptance. It is not consent to the campaign.

| Step | Result |
|---|---|
| Status before activation | inactive; play refused |
| `activation-statement` | binds world, edition, manifest and save |
| Activation | one receipt; 16 authored events armed (12 milestones, 4 deadlines); clock at the authored start |
| Exact retry | byte-identical receipt; nothing duplicated |
| Character creation | all 5 ancestries selectable (mixed heritage offers the 4 single packages); origin grants one start place and no kit; draft confirmed; sheet view rendered |
| Route discovery and travel | DM discovered a 46 km road; a walking journey of 132,480 s arrived; the route became player-visible once both ends were known |
| Skill check | native RNG roll recorded with its receipt |
| Authored event | the earliest milestone fired at exactly its authored second and stopped play for private settlement; further moves were refused until it was settled |
| Settlement | settled with the milestone's own authored development as a record; play resumed |
| Bug report | saved with `shown` text; no world prose in the report |
| Save and restore | export, then `verify-restore`, then `verify`; still active, with the same revision, clock and identity |

**Private package dry run.** In a temporary, sandbox-like folder I ran `BETA-LAUNCH.md` §3 steps 1–4 from the
package alone:
- all 10 member digests match;
- `verify_distribution` passes (58 targeted tests);
- the staged world restores;
- the status reads inactive;
- the activation statement is produced.

I stopped there on purpose.

## 4. Regression

| Check | Python 3.12.3 | Python 3.13.18 |
|---|---|---|
| `verify_distribution.py --full`, run from the extracted candidate 3, workspace on a persistent disk | passed: 746 tests OK ([log](VERIFIED-py3.12.json)) | passed: 746 tests OK ([log](VERIFIED-py3.13.json)) |

The 746 tests are candidate 2's 735, plus 8 activation tests and 3 conversion tests. `gen_production.py --check`
passes. Frozen kits, evidence and fixtures are unchanged.

## 5. Findings that need a creative or player decision (not invented)

1. **Private milestone effects (consequential for play).** All 12 milestones are private adjudications, and the first
   falls due on day 3 of play. The native settlement needs a concrete `feature` and `value` for the milestone's place.
   The world supplies prose only. The DM can choose these at the table, but I recommend that ChatGPT author all 12
   effects in advance, so that rulings stay consistent across chats. Supplying them later needs no re-staging: they
   are settlement inputs, not edition fields.
2. **Deadline verification step.** Native absolute deadlines resolve automatically at the authored second, and the
   plan's "DM verify prerequisites" has no native step. ChatGPT should confirm this is acceptable.
3. **Starting kit.** Characters begin with the creation rules' coin and no gear, because the plan authorizes no
   inferred possessions. If origins should grant starting gear, ChatGPT must author the gear lists.
4. **Calendar details.** Weekdays run continuously through the extra month, which matches the authored "continue week"
   flag. Lunar observances have no native field. Both should be confirmed by ChatGPT.
5. **Unmapped proposals.** `place_extensions` (40 places) and `workplace_hints` (26 NPCs) were not applied. They are
   unconfirmed proposals, readiness does not need them, and applying them would amend canon.
6. **Launch critical review.** The candidate's launch review carries my conversion self-check as its second pass,
   labelled as not independent. Codex's critical review should replace it before the real activation. The launch file
   is input-only, so no re-staging is needed.

## 6. What remains before live play

1. Codex verifies candidate 3, the activation, and the private conversion and staging.
2. ChatGPT decides finding 1, which is strongly recommended, and confirms findings 2–4.
3. The player receives the private launch package privately and uploads it to ChatGPT.
4. The player explicitly confirms the activation statement. ChatGPT then runs `BETA-LAUNCH.md` §3.

**Limitations.**
- ChatGPT Library persistence is not demonstrated. Saves and bug reports persist only as files the player downloads
  and keeps.
- Interaction latency on ChatGPT has not been measured.
