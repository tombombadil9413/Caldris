# Beta 0.1 launch candidate 8: after M9 (redacted)

This holds counts, digests and findings only. **The campaign is not active.** Only a disposable copy was activated.

| | |
|---|---|
| Archive | `Caldris-Beta-0.1-Host-Candidate-8.zip`, 616 members |
| SHA-256 | `fe813c9c1af749e4d1d97d3bc017ab7568fc5e967d20792474df671cf0aa1c89` |
| Source commit | `e330d3b119e0a9d021153b1ef98d1a777182201c`; building it again on another Python version gives the same bytes |
| Build | `6.0-master-M8.5`, schema 11, runtime `712cf6a01f1d143aef780afb562b896c6365f2063b01c2b23bd6a39fa530e0b6` |
| Changes since candidate 7 | the fixes in [M9-REVIEW](../../../M9-REVIEW.md), section 3 |

From the extracted archive, all 944 tests and `verify_distribution.py` pass on Python 3.12.3 and 3.13.

The world was staged again on this runtime, inactive at revision 0, with the same counts as before. A disposable trial through the packaged
host commands went through activation, character, three perks, a skill check, learning a spell, a shop purchase, a fight with three casts,
and a save resumed in an empty folder with the same character.

None of this ran inside ChatGPT. Saves from earlier packages do not open in this one.
