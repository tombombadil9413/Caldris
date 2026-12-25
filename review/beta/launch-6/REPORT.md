# Beta 0.1 launch candidate 9: the six approved rulings (redacted)

This holds counts, digests and findings only. **The campaign is not active.** Only a disposable copy was activated.

| | |
|---|---|
| Archive | `Caldris-Beta-0.1-Host-Candidate-9.zip`, 617 members |
| SHA-256 | `30a68442bcb9bf13f4802717c80aeaf9d78fd206dd6196a3e0f84aef319f3628` |
| Source commit | `ac2aa864a010ec40fdebe3711d2fdb341cea4ffb`; building it again on another Python version gives the same bytes |
| Build | `6.0-master-M8.5`, schema 11, runtime `2085917a8eca29c465adbe466be82251d5ca9f68c39d87d788179f37b9744b19` |
| Changes since candidate 8 | L-01, S8-00, S8-01, S4-00, B-1 and B-4 in [DECISIONS](../../../DECISIONS.md) |

From the extracted archive, all 958 tests and `verify_distribution.py` pass on Python 3.12.3 and 3.13.

The M9 checks were repeated on this engine:

- **Sweep:** 1,720 of 1,920 spell cases, 62 of 84 creature abilities and 120 of 160 consumable cases reached, the same as before. No finding.
- **Campaigns:** 28 simulated campaigns, half on a copy of the real world. No invalid save. One item was flagged, twice in one campaign: the
  route list was asked for while the character was between places. The refusal is correct.
- **Limits:** the campaigns do not record whether they met a shade elemental, and never use Shield Wall with allies. Both rules have
  direct tests in `tests/test_rulings.py`.

The world was staged again on this runtime, inactive at revision 0, with the same counts as before. A disposable trial through the packaged
host commands went through activation, character, two starting spells (a third is refused), three perks, a skill check, learning a spell, a
shop purchase, a fight with three casts, and a save resumed in an empty folder with the same sheet and spellbook.

None of this ran inside ChatGPT. Saves from earlier packages do not open in this one, and the refusal says why.
