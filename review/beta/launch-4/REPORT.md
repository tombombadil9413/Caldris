# Beta 0.1 launch candidate 7: the finished M8 catalogue (redacted)

This holds counts, digests and findings only. **The campaign is not active.** Only a disposable copy was activated.

| | |
|---|---|
| Archive | `Caldris-Beta-0.1-Host-Candidate-7.zip`, 608 members |
| SHA-256 | `3d23142d6b806e9c20e9a1b983a3d91c9853bd2998f172b1ac8f00cd95f947b4` |
| Source commit | `3c677dbcd52cf9899ac4eb720a3168569c9d0ddf`; building it again on another Python version gives the same bytes |
| Build | `6.0-master-M8.5`, schema 11, runtime `a44d2ee590ff7067c6714ed0be3a5f93fc6621b77badc350a5b8bca867cb7b7e` |

## Tests, run from the extracted archive

| | Python 3.12.3 | Python 3.13 |
|---|---|---|
| Every test file, each in its own process | 937 pass | 937 pass |
| `verify_distribution.py` (integrity, host commands, 70 targeted tests) | passes | passes |

## Trial on the real world

The world was staged again on this runtime, inactive at revision 0, and packed with this archive. The trial followed the ChatGPT
instructions step by step in a separate folder.

| Step | Result |
|---|---|
| Unpack, check and start | about 2 s |
| Activation text, consent, activation | active, checkpoint made |
| Character draft, review, confirmation | one character |
| Three perks and a skill check | all committed |
| Learning a tier 1 spell by study | learned on the first check |
| A shop: sheet, stock, price, purchase | coin and goods moved correctly |
| A fight against a catalogue creature | three spells hit. Two earlier casts were refused, and the refusal listed the missing conditions |
| Save, new empty folder, resume | same save, revision 26, same character |

## Limits

- None of this ran inside ChatGPT. Whether it follows the instructions is unproven.
- The private package does not include the DM rulings for scheduled world events, or an outside critical review. I do not have those files.
- The world's origins offer no starting spells (L-01 in [RULINGS-TO-REVIEW](../../m8/RULINGS-TO-REVIEW.md)).
- Saves from earlier packages do not open in this one.
