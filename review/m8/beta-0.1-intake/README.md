# Beta 0.1 private world intake

## Source request

Provide **`Caldris_6.0_DM_Creative_Baseline_v1.0.zip` (Hollow Throne)** from ChatGPT Library as an attachment in the authorized private chat or an access-controlled private download. Supply the source version and its trusted receipt or checksum if available. The repository is the location for redacted engineering reports.

The complete package should cover geography and travel links, calendars and timed events, characters and factions, quests and their outcomes, and all externally authored components these refer to. Include the reviewed native `caldris.m6.1` edition JSON or import envelope `{"pack": …, "catalogue": […], "expected": …}` if it already exists. If the ZIP contains creative sources only, supply the reviewed canon-to-native mapping and outstanding editorial decisions so the whole source can be carried forward without inventing records.

Also provide the intended origin IDs and versions, a starting character draft, and the authored opening path. Include relevant quest prerequisite outcomes, initial travel and schedule, and required item, spell, perk, recipe, or binding references with their exact versions, required facets, and acquisition paths.

## Run native preflight

Use the approved complete-catalogue database in inactive staging mode. The assistant records its verified edition and manifest when the source is available. Preflight copies the SQLite database into a temporary directory and runs the native world validator, importer, launch-readiness check, and save audit. The input database stays untouched. It reports counts by default and offers private dependency details when explicitly requested.

```sh
PYTHONPATH=. python3.12 -B review/m8/beta-0.1-intake/preflight.py \
  --base /private/path/catalogue-staging.sqlite \
  --edition /private/path/reviewed-edition-or-envelope.json \
  --origins /private/path/origins.json \
  --opening /private/path/opening.json \
  --ledger review/m8/ledger.json
```

An `origins.json` list contains references like `[{"id":"example.origin","version":1}]`. The opening checklist has the following shape. Its identifiers below are placeholders.

```json
{
  "origin": {"id":"example.origin","version":1},
  "start": {"id":"example.start","version":1},
  "opening_quest": "example.quest",
  "opening_ending": "example.ending",
  "legs": [
    {"route":{"id":"example.route","version":1},"to":{"id":"example.site","version":1},"mode":"walk"}
  ],
  "requirements": [
    {"entry":{"id":"example.item","version":1},"quest":"example.quest","facet":"required use","acquisition":"identified in-world source"}
  ]
}
```

List progression-critical dependencies across the complete world under `requirements`; the inventory checks the supplied list. Native validation covers all authored references and cycles in the edition. The tool checks opening route direction, continuity, revision and travel mode, records the opening quest's transitive prerequisites, and checks catalogue pins and ledger status. `listed_usable` means the ledger supports reviewing the stated acquisition and facet. Verify both in the authored opening path. Confirm the exact selected lineages in the edition manifest if using mixed heritage.

Exit 0 means native checks completed and declared requirements had no ledger flags. Exit 1 means staging-copy validation passed and at least one dependency needs resolution or review. Exit 2 means native checks did not complete. Save output from `--private-details` only inside the private workspace.

The synthetic control is reproducible with `PYTHONPATH=.:tests python3.12 -B review/m8/beta-0.1-intake/synthetic_controls.py /private/path/catalogue-staging.sqlite review/m8/ledger.json`. It exercises an inactive reviewed example, positive and negative dependencies, and a broken route while verifying the base guard and absence of an imported edition in the source.

[Prior authored-world intake checklist](../AUTHORED-WORLD-BETA-INTAKE.md)
