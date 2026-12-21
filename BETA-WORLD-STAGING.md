# Caldris Beta 0.1: private-world staging workflow and checklist

This document turns the reviewed creative baseline into an inactive native staging save. It is an engineering
workflow. It does not authorize play or campaign activation, and it does not authorize putting private world data in
Git. ChatGPT owns the world's content; Codex performs the independent intake audit. Nothing here authors, edits or
replaces creative material.

**Status.** The private creative baseline has been converted with `beta/convert_baseline.py` and staged with this
workflow in a private workspace. Only redacted results are published (`review/beta/launch-1/`). The tests use
nonprivate synthetic content only (`tests/test_beta_staging.py`, `tests/test_beta_conversion.py`). Activation is a
separate, player-authorized step: see `BETA-LAUNCH.md`.

## 1. Inputs required from the creative author (source request)

Deliver these privately, by a private transfer such as a ChatGPT Library file or a direct upload into the private
workspace. Never commit them.

| # | File | Format | Contract |
|---|---|---|---|
| 1 | `envelope.json` | `{"pack": <edition>, "catalogue": [<records>]}` | `pack` is a complete reviewed `caldris.m6.1` edition with `"synthetic": false`. See [world.schema.json](authoring/m6/world.schema.json), the [dictionary](authoring/m6/DICTIONARY.md) and the [M6.1 guide](authoring/m6/M6.1.md). `catalogue` holds the origin records and any other setting records the edition introduces, each with an exact ID and version, following the shapes in [record-templates.json](authoring/m6/record-templates.json). |
| 2 | `launch.json` | [launch.schema.json](authoring/m6/launch.schema.json) | `edition`, `review` (two distinct passes), and `origins` (exact ID/version pairs of the playable origins). Leave out `manifest`: the workflow binds it from the installed baseline, and refuses any manifest you supply that differs. |
| 3 | `foundation.json` (only if needed) | JSON list of catalogue records | Records that origins or gear reference and that are in neither the envelope nor the six catalogue imports below. |
| 4 | Revision note | Text, private | Source revision, the edition number, the review records and open questions. The calendar must place the anchor in 412 AS. |

Each playable origin must name only these:

- **places:** places installed in this edition;
- **ancestries:** one of the executable reviewed ancestries;
- **spells:** spells with an executable program (see the [readiness ledger](review/m8/ledger.json); 181 spells are still staged);
- **gear:** records present in the catalogues.

At this build the executable reviewed ancestries are `ancestry.beastkin`, `ancestry.dwarf`, `ancestry.fae_blooded`,
`ancestry.mixed_heritage` and `ancestry.orc`. The other five are blocked, each by one trait with no native consumer:

| Ancestry | Blocking trait |
| --- | --- |
| `ancestry.draconic` | `scaled-extremities` |
| `ancestry.elf` | `twilight-sight` |
| `ancestry.halfling` | `small-passage` |
| `ancestry.human` | `acclimation` |
| `ancestry.riverborn` | `breath-control` |

Readiness refuses an origin offering a blocked ancestry and names the trait. Do not change the world to get around
this; report it.

## 2. Run the workflow

Put the inputs and a plan in a private folder outside the Caldris source tree, for example
`~/caldris-beta/workspace/`. The plan names the workspace and the input files:

```json
{"workspace": "/private/caldris-beta/workspace",
 "envelope": "/private/caldris-beta/inputs/envelope.json",
 "launch": "/private/caldris-beta/inputs/launch.json",
 "foundation": "/private/caldris-beta/inputs/foundation.json"}
```

```sh
python3.12 -B beta/stage_world.py /private/caldris-beta/workspace/plan.json
```

The workflow runs the native commands in this order and stops at the first failure, naming it in the receipt:

1. Refuse a workspace inside the source tree, a missing input, a synthetic pack, or an existing database.
2. `init`, a fresh staging database. Staging refuses play.
3. `import` the foundation, if supplied.
4. The six catalogue imports, each preceded by a SHA-256 check of its source archive against the pin in
   `beta/stage_world.py`:
   - `import-dm` (`dm/Caldris-v0.2.zip`);
   - `import-equipment`;
   - `import-perk-review`;
   - `import-enchantments`;
   - `import-production`;
   - `import-population` (the last two from the final catalogue additions archive).
5. `world-check` on the pack, then `world-import` of the envelope.
6. `dm-manifest` for the edition, binding that manifest into the launch request (written beside the receipt).
7. `world-ready`.
8. `verify`; a refused gameplay transaction; zero actors and zero armed timers.
9. `export` of the staging save with its trusted receipt.

The outputs, all in the private workspace:

- `staging-edition-N.sqlite` and `staging-edition-N.zip`, with the export's `.receipt.json`;
- `launch-edition-N.json`;
- `staging-receipt.json`.

The receipt contains only:

- step results and readiness errors;
- counts: canon records by kind, content revisions, actors, armed timers and mode;
- SHA-256 digests;
- the manifest and the runtime fingerprint.

It contains no creative text. Command results can still name record IDs, so treat the receipt as private until
someone has reviewed it.

## 3. Checklist

- [ ] Inputs received privately, with their source revision recorded. Nothing committed.
- [ ] Workflow run on the pinned distribution (see `BETA-HOST-SETUP.md` for its checksum and runtime pin).
- [ ] `staging-receipt.json` shows `ok: true`. Otherwise, record `stopped_at` and the error and return it to the author;
      do not patch around it.
- [ ] Readiness passes for every intended origin. A refused origin is recorded with its exact reason.
- [ ] Mode `staging`, zero actors, zero armed timers, gameplay refused.
- [ ] Staging archive SHA-256 recorded with its receipt and kept privately.
- [ ] Codex intake audit, against the readiness ledger, of the whole world's progression-critical references.
- [ ] Opening-path verification on an authorized playtest fixture
      ([AUTHORED-WORLD-BETA-INTAKE.md](review/m8/AUTHORED-WORLD-BETA-INTAKE.md)), only after readiness and access are approved.
- [ ] Activation remains Nathaniel's decision. No command here activates a campaign.

## 4. Limitations

- Only synthetic content has been run through this workflow. The actual world may expose missing executable
  dependencies, such as staged spells, blocked ancestries or unmapped gear. Those are findings for the audit, not
  something the workflow fixes.
- A world too large for one install can be appended in editions, using `dm-guard` and `expected` as in the M6.1
  guide. The workflow stages a first install; appends are run by hand with the same commands.
- The workflow uses the catalogue archives bundled with the distribution. A different catalogue revision needs a new
  pin and a separate review.
