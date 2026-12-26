# CAI-08 · A place you can return to

In the evening session, choose a direction and a reason for exploring. From the Guild Hall, for example, type “I head southeast looking for someone who can repair a cracked violin.” On arrival, tap the resident’s portrait to see their name, trade, current task and sheet details. “Ask [name] about current task” draws on that resident’s own account. “Tell them I will come back on market day” gives them a memory of what your character said. Return to the Guild Hall, then walk to the discovered place by name and ask the resident about your last visit. Routes also appear in Maps and Available actions.

Named destinations in Varrow use the existing street map. “I leave and walk towards Crownhill” from the Guild Hall takes two walks, first to The Square and then to Crownhill’s public approach. “Go to Crow Hill” also works. Each leg has its own receipt. Road closures and pending decisions can stop the journey, and access to private buildings requires separate permission.

## What the engine saves

The app looks for a known destination or an established local interaction before proposing an expedition. For a new outbound path, the campaign identity, starting place and normalized direction or landmark determine a stable site ID. Repeating that direction from the same starting point revisits the first site even if the player’s purpose changes. Retracing a compass or river bearing at the new site uses the same footpath.

Luna receives local geography, nearby exits, the player's purpose and a portrait description. It proposes seven short text fields describing the site and a working resident. The server validates the draft and supplies the IDs, route geometry, actor sheet, purse and portrait. The deterministic offline interpreter draws on a small set of local trades. The same engine operations handle either source.

A guarded turn appends a world edition, creates the sheet, records the discoveries and attempts the walk. The edition installer joins the engine transaction so an invalid final action rolls back the entire addition. The receipt distinguishes an arrival from an interrupted walk. Retrying the original request reads its recorded result. The campaign retains the original portrait PNG in the recorded discovery, including in a backup. Each face comes from a set of twelve original painted portraits with seeded clothing colors. Faces are selected without reuse until the set has been exhausted in that campaign.

A face-to-face exchange adds both a player journal entry and a firsthand resident memory. A claim by the player is attributed as speech. Declaring a debt, for example, records the words and leaves the purse unchanged. The resident card shows the five most recent memories. Earlier exchanges remain in the save.

## Developer setup and verification

Use Python 3.12 or newer from the repository root. A disposable offline session needs only the standard library.

```sh
python -m application init-hollow trial.sqlite
python -m application serve-language trial.sqlite --evening --port 8765
python -m unittest discover -s tests -p 'test_cai_exploration.py'
python -m unittest discover -s tests
```

Open the printed loopback address, activate the campaign, confirm a character and walk into the square. For the private preview use the existing CAI-06 launch command, shared Luna ledger and backup procedure. [Private beta setup](CAI-06.md)

The exploration tests cover durable place and person identity, portrait bytes, player speech, wallet integrity, an opposite-direction return, request replay after restore, invalid model proposals and rollback on a failed travel action. A phone-sized Chromium playtest also exercised the map and journal across a server restart. A live Luna check on a disposable campaign generated a violin workshop and a luthier in one call at an estimated $0.00040 under the configured rates.

## Limits and proposed next milestone

Sites extend the existing region with a walking route and one resident. The sheet uses the engine’s standard NPC attributes with an individual purse and generated profile. Local geography and names receive structural checks. The model can still propose details that fit the setting poorly, and landmark wording can describe the same path in more than one way. Each discovery stores a complete world edition, which increases save and backup size as the map grows.

The next proposed playtest follows a conversation into one consequential action. At the workshop, for example, the player could ask for a repair, hear the terms, accept or decline, and return to see the resulting item, payment and NPC memory. This would exercise negotiation and engine-verified consequences beyond today’s exploration and conversation.
