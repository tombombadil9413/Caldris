# Private synthetic example

From the development kit root, on a new database:

```sh
python3 caldris.py --db demo.sqlite init-fixture
python3 caldris.py --db demo.sqlite import-dm dm/Caldris-v0.2.zip
python3 caldris.py --db demo.sqlite import @dm/synthetic-origin.json
python3 caldris.py --db demo.sqlite transact @dm/fixture.pc.draft.json
python3 caldris.py --db demo.sqlite transact @dm/fixture.pc.confirm.json
python3 caldris.py --db demo.sqlite transact @dm/fixture.npc.draft.json
python3 caldris.py --db demo.sqlite transact @dm/fixture.npc.confirm.json
python3 caldris.py --db demo.sqlite cast-quote @dm/quote.json
python3 caldris.py --db demo.sqlite transact @dm/cast.json
python3 caldris.py --db demo.sqlite audit example-cast
```

The fixture cast has one magnitude roll. The public transaction result contains a concealed marker. The audit shows the terms and faces to the DM. Retrying the exact transaction returns the stored result and spends no additional mana. This protocol creates no campaign.
