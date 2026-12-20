# Caldris A0.1 candidate · Alder Relay

Alder Relay is a synthetic settlement for the controlled alpha. Ari Flint starts with a dagger, three learned fixture spells and a portable bench. Mara Flint is the Unkindled option with no personal mana or spells. Use one starting viewpoint per playtest. Both use the legacy synthetic character origin and ancestry.

Iona Reed keeps the relay and has a small stock of materials for sale. Dane Pike is waiting by the worktable. The track leads to Slate Landing. Ask either person about the relay, arrange a purchase, work at the bench, practice, rest, or explore the track. State your intent in your own words. The DM resolves consequential actions using the engine. Open the sheet, inventory, spellbook, journal or map on request.

## Open a fresh local slot

Check the downloaded outer ZIP against the separately supplied SHA-256 before extracting or running its bundled Python code. From the extracted directory, use Python 3.12 or 3.13.

```sh
python3.12 -B reader/caldris.py verify-restore Alder-Relay-seed.zip play-slot @Alder-Relay-seed.receipt.json
python3.12 -B play-slot/caldris.py verify
python3.12 -B play-slot/caldris.py look '{"viewer":"hero"}'
```

Use `trailhand` for Mara. To start over, restore the original seed into a new directory. To continue in a different host session, export the live slot and carry its receipt separately. The integrated ChatGPT trial requires a host that can execute the bundled native CLI.
