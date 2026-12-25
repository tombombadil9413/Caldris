# Caldris Beta 0.1: launch and activation

This document describes how a staged reviewed world becomes a live campaign. Activation is one transaction, authorized
by the player, that cannot be undone in that save. This document contains no world content. The private launch
package that it describes never goes into Git.

## 1. What activation is

A reviewed real world (`"synthetic": false`) is installed in **staging** mode, where play is refused (see
`BETA-WORLD-STAGING.md`). Activation is the single transition that makes it live:

- **One transaction.** Activation is a single DM-route transaction with the reserved receipt ID `campaign-activation`,
  containing exactly one `activate_campaign` action. The save keeps mode `staging` and is never relabelled synthetic.
  Play in a staging save is legal only while that receipt exists.
- **Preconditions, all checked inside the transaction:**
  - The save is fresh: revision 0, clock at second 0, with no actors, timers, pending work or waiting decision.
  - The request carries a current `guard` and names this save's `save_uid`.
  - It names the latest installed edition.
  - The full native readiness check passes again for the launch request. That check covers:
    - the exact launch manifest, equal to the baseline digest;
    - the pinned origins, places and ancestries;
    - two distinct review passes;
    - the calendar anchor in 412 AS;
    - a trigger on every milestone and deadline.
  - `authorization` is `{"by": "player", "statement": <exact text>}`. The text comes from
    `activation-statement` and binds the world, edition, save, baseline manifest, the SHA-256 of the exact
    canonical launch request (`launch_sha256`, which covers its origins and review passes) and the offered origins
    by name. Any change to the launch request, such as an origin subset or a different review, changes the
    statement, so an earlier confirmation no longer authorizes it. The receipt records the same `launch_sha256`.

  The engine checks that binding. It cannot check who typed it, so the host must relay only the player's own,
  explicit consent.
- **Effect.**
  - The installed editions' absolute milestones and deadlines are armed, exactly as a synthetic installation arms
    them.
  - The clock stays at the reviewed anchor.
  - No character, relationship or event is created.
  - Character creation then offers only the launch's origins.
- **Retry and failure.**
  - An exact retry returns the same receipt.
  - Any changed retry is refused as conflicting.
  - Any failure rolls the whole transaction back.
  - `verify` and every trusted restore check the receipt against the edition's baseline.

```sh
python3 -B caldris.py --db S campaign-status '{}'
python3 -B caldris.py --db S activation-statement @launch-edition-1.json      # read-only; refuses an active save
python3 -B caldris.py --db S adjudicate @activate.json                         # the one activation request
```

`activate.json`:

```json
{"id": "campaign-activation", "expected_revision": 0, "guard": <dm-guard result>,
 "actions": [{"op": "activate_campaign", "edition": 1, "launch": <launch-edition-1.json>,
              "save_uid": <save>, "authorization": {"by": "player", "statement": <statement>}}]}
```

## 2. The private launch package

`beta/build_private_package.py` assembles it in a private folder outside the source tree. It refuses to write
anywhere else. It contains:

| Member | Purpose |
|---|---|
| `Caldris-Beta-0.1-Host-Candidate-N.zip` | The native runtime and tools (the public distribution) |
| `world/staging-edition-1.zip` and `.receipt.json` | The inactive staged world, as a trusted save export |
| `world/launch-edition-1.json` | The bound launch request (manifest from the staged baseline). With the plan's `launch` input, the reviewed request, which must equal the staged one except for its two distinct review passes |
| `dm-rulings/<rulings>.json` | Optional, from the plan's `rulings` input: the private DM rulings, byte-identical, checked against `rulings_sha256`. A DM reference only, not an edition amendment or native import |
| `world/conversion-report.json` | What the conversion supplied from the launch plan, and what it left unmapped |
| `source/<creative baseline>.zip` | The original private creative baseline, byte-identical, as DM reference |
| `host_session.py` | The host session tool (§3), a byte-identical copy of the distribution's `beta/host_session.py`, so it runs before anything is unpacked |
| `PACKAGE.json` | SHA-256 of every member |
| `BETA-LAUNCH.md`, `BETA-HOST-SETUP.md`, `BETA-QUICKSTART.md`, `dm/PROTOCOL.md` | Procedures |

## 3. Launch and play on ChatGPT

ChatGPT runs code in a per-chat sandbox (`/mnt/data`) that **can reset at any time, also mid-chat**, and nothing in it
persists. Persistence exists only in the files the player downloads and keeps. The host runs the package's
`host_session.py` for every step below. It checks its own results, so the procedure is short, and each command
prints raw JSON that the host shows the player unedited.

**Host rules (no exceptions):**
- Report state only from a `status` or `cli` output in the same turn, quoted raw. Never report a revision, a draft
  or a result from memory.
- `revision` in `status` is the save's current revision. `activated_at_revision` is fixed at 1 and says nothing
  about progress.
- A draft is identified by the `id` that `status` lists, not by `{}` and not by the character's name.
- Never tell the player that state is lost without a `status` refusal or output that shows it. If `status` refuses
  with "no live save", the sandbox was reset: start again from the newest checkpoint the player kept.
- Run `checkpoint` after activation (automatic), after a character is confirmed, after any important event, every
  few turns, and before the chat ends. Each time, the player downloads **both** files and keeps the SHA-256.
  `status` reports `revisions_not_in_a_checkpoint`; above 0, that work is lost on a reset.

**Commands.** `PKG` is the package zip, and `SHA` its SHA-256 from the build report.

1. Extract only the tool, without unpacking the package:
   `python3 -c "import zipfile; z=zipfile.ZipFile('PKG'); open('/mnt/data/host_session.py','wb').write(z.read('Caldris-Beta-0.1-Private-Launch/host_session.py'))"`
2. Start:
   - first launch: `python3 -I -B /mnt/data/host_session.py start PKG --package-sha SHA`;
   - every later chat: add `--save <archive> --save-sha <its SHA-256>` with the newest checkpoint the player kept.

   `start` checks the whole package and every member, unpacks it, checks the distribution, restores the save and
   prints `status`. On any refusal, stop and show it.
3. First launch only. Run `selftest` once (one to two minutes) and show its result. If the host's call times out,
   say so plainly. `start` has already checked every byte of the runtime, and `selftest` adds only the regression
   tests on this host's Python. Then run `statement`, and show the
   player the `statement` text **verbatim**. Ask for explicit confirmation of that text; without it, stop. With it,
   write the exact text to a file and run `activate --statement-file <file>`. Activation checkpoints at once: give the
   player both files and the SHA-256.
4. Play through `python3 -I -B /mnt/data/host_session.py cli <command> <args>`, for example `cli creator-choices pc`,
   `cli transact @request.json`, `cli draft-view pc`, `cli look ...`, `cli turn ...`, following `dm/PROTOCOL.md`.
   Each `cli` call prints the engine's output unchanged, then a `session` line with the current revision. When a
   private settlement is due (`next.required = settle_pending`), settle it before any further play.
5. Run `checkpoint` as the host rules say. An unchanged save returns its existing checkpoint.
6. For bug reports, use `Report Bug` with the portable fallback and `report-bug-export` (`BETA-QUICKSTART.md`). Say
   plainly that a report is not stored until the player keeps the files.

## 4. Resolved rulings and known gameplay dependencies (from the actual-world conversion)

Player rulings recorded for Beta 0.1: scheduled milestones are settled by the creative author's private DM rulings;
fixed deadlines expire automatically, subject to the established narrative outcomes; characters start with the
creation coin, from which they may buy starting gear (changed on 2026-12-25); the calendar is the existing continuous six-day week, and lunar
observances stay narrative. Place extensions, workplace hints and the character and adaptive tranches are deferred.


- **Private milestones.** Every authored milestone is a private, scoped adjudication. When one is due, play stops
  until the DM settles it with a concrete local effect, a `feature` and `value` for its scope, following the private
  DM rulings for that milestone.
- **Deadlines.** Absolute fixed deadlines resolve automatically at the authored second. The launch plan's "DM verify
  prerequisites" step has no native counterpart.
- **Starting kit.** Origins grant a place and the executable ancestries only. Gear is the engine's own rule (S10): a new character
  may buy ordinary weapons, armor and equipment from the creation coin, and `creator-choices` offers nine ready
  packages under `gear_packages`. Spells are the engine's own rule (L-01): a new
  Kindled character may choose tier 1 spells of their own affinities. Coin not spent is kept.
- **Unmapped prose.** Origin context and limitations, workplace hints and place extensions have no native fields, or
  are unconfirmed proposals. They stay with the DM in the private source.
- **Launch review.** The staged launch carries a conversion self-check as its critical pass. The final package
  replaces it with Codex's independent critical review (plan input `launch`). The launch file is input-only, so no
  re-staging is needed, but the activation statement changes with it: present the statement produced from the final
  package's launch file, never an earlier one.
