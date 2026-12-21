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

Status: open. Root cause unconfirmed. No engine defect confirmed.
