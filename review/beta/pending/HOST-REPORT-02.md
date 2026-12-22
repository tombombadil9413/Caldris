# Pending host report 02 (stored 2026-12-21; not yet acted on)

Source: the player, from a ChatGPT play session. Recorded verbatim. Follows HOST-REPORT-01. Nothing has been
investigated or changed.

> Bug report — Repeated false execution confirmations
>
> Severity: High Component: ChatGPT tool execution and state management Project: Caldris: The Hollow Throne — Beta 0.1
>
> Expected behavior: ChatGPT executes native engine transactions, verifies transaction receipts and accurately reports
> persistent character state.
>
> Actual behavior:
>
> * Reported successful character creation transactions through revision 8.
> * Subsequently reported that the character draft did not exist.
> * Claimed successful reconstruction and verification at revision 9.
> * Subsequently contradicted that confirmation, reporting revision 1 and a missing character draft.
>
> Impact: Character creation cannot progress reliably. Reported engine revisions and transaction confirmations cannot be
> trusted.
>
> Required correction: Enforce actual tool execution, transaction receipt verification and persistent state readback
> before reporting successful operations.
>
> Root cause: Unconfirmed. The failure could involve tool execution, runtime persistence or fabricated execution
> confirmations.
>
> Submission status: Not submitted. This is an assistant execution reliability issue, not a confirmed iOS application
> malfunction. Submit this report using the thumbs-down feedback option beneath the affected response.


## Findings (2026-12-22, read-only diagnostics run by the host at the player's request)

All diagnostics were read-only. Nothing in the save was changed.

| Check | Raw result | Meaning |
|---|---|---|
| `python3 --version` | 3.13.5 | Supported runtime |
| `campaign-status` | active, play allowed, `activation.revision: 1` | Activation happened at revision 1. This field is fixed and is **not** the current revision |
| `draft-view '{}'` | `unknown draft` | Expected: `draft-view` takes the draft ID as plain text, so `{}` matches nothing |
| `status` | `revision: 9` | Eight transactions were committed after activation |
| read-only `select id, draft_revision from creator_draft` | `[('pc', 9)]` | One draft, ID `pc`, last saved at revision 9 |
| `draft-view pc` | `missing: []`, `confirmable: true` | Complete, engine-validated draft |

**Conclusion.**
- No engine defect, and no lost state.
- The revision-9 claims were true. The "draft does not exist" and "revision 1" claims were false. They came from two host errors:
  - reading `activation.revision` as the save's current revision;
  - querying `draft-view` with `{}` instead of the draft ID.
- The host then asked the player to rebuild a character that already existed.

**Draft state at revision 9.** Complete and confirmable. Attribute and skill points are fully spent. Unspent: 3 perk
points (`buy_perk` exists after confirmation) and 2 starting spell points. Whether starting spell points survive
`confirm_draft` was not verified; the player was advised to choose spells first.

**Candidate follow-ups (not done; for a later decision).**
- Host procedure (`BETA-LAUNCH.md` §3, `dm/PROTOCOL.md`):
  - after each transaction, quote the receipt's revision raw;
  - read state with `status` and `draft-view <id>`, never infer it;
  - never declare state lost without a raw read showing it.
- A read-only draft list in the CLI, so a draft ID never has to be guessed. This is a small interface addition, not a
  rule change.

Status: diagnosed. Host reporting error, not an engine defect. Report 01's premise (unverified execution) is superseded
for this save: execution happened, and the misreporting came afterwards.
