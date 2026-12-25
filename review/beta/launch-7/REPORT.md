# Beta 0.1 launch candidate 10: people, rewards and starting gear (redacted)

This holds counts, digests and findings only. **The campaign is not active.** Only a disposable copy was activated.

| | |
|---|---|
| Archive | `Caldris-Beta-0.1-Host-Candidate-10.zip`, 622 members |
| SHA-256 | `80733032e5c5754320fb1bbb41289248f1006f516091f43a2de50d943a1b875c` |
| Source commit | `4735bef0d08e43d9e736ce4675f661212bfff83e`; building it again on another Python version gives the same bytes |
| Build | `6.0-master-M8.6`, schema 11, runtime `d845fed8438f19f9d8f48b8705bb151a32028f3060b936708691499addc8d946` |
| Changes since candidate 9 | S10-A to S10-D in [DECISIONS](../../../DECISIONS.md) |

From the extracted archive, all 969 tests and `verify_distribution.py` pass on Python 3.12 and 3.13.

- **Campaigns:** 16 simulated campaigns, half on a copy of the real world and half on Python 3.13. 60,479 requests, 718 fights, 287 of them
  beside an ally, 119 bodies looted, 15 characters started with a package. No finding.
- **Sweep:** 1,720 of 1,920 spell cases, 62 of 84 creature abilities and 120 of 160 consumable cases reached. No finding.
- **World:** staged again on this runtime, inactive at revision 0. The counts match candidate 9, plus the nineteen people.
- **Trial:** a disposable copy went through the packaged host commands: activation, character, two spells, the burglar package, three
  perks, a check, study, a purchase, a street fight beside a named guard, loot, XP, one coin reward (a second claim is refused), and a
  save resumed in an empty folder with the same sheet and inventory.

None of this ran inside ChatGPT. Saves from earlier packages do not open in this one.
