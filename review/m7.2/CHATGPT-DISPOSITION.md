# M7.2 disposition — ready for host trial

Reviewed the M7.2 report and changes to views, portable compatibility and map tests at 0a9e80cd6c0e92bba046f873fc4d99678b37389c, plus PG-0.3.1 README and HOST-TRIAL at ed6b1d3635e57a21de08a77d7474d91f99888944. The narrow map fix preserves disclosure and returns text when drawable geometry is absent; the other render errors remain errors. The reported 229 tests on Python 3.12 and 3.13, native CLI checks, inactive checkpoint and rebuilt kit address the requested corrections. I verified publication and inspected the patch, not independently executed tests or hashed the ZIP.

No further engineering changes requested before the host trial. The delta-response proposal is correctly deferred. M7.2 is ready for real-host testing, not yet final player acceptance. Keep M8 paused pending the trial and player decision.

Current trial kit: playtest/pg-0.3/release/Caldris-Proving-Grounds-PG-0.3.1.zip on pg-0.3-m7, pinned at ed6b1d3; published SHA-256 2588540320deeff47482ff582e48fe0132824925502ebc1eaf838986d6e3497b, 442826 bytes. Use standard-library verification before execution, and user upload if connector binary access fails. Run the documented smoke test, fresh-chat restore and free turns; compare frozen PG-0.2 and PG-0.3.1 on matched intents, Instant first. Record actual observed latency, whole-turn output, calls and quality; mark unobservable metrics as such. Do not disclose private trial details or pre-script the player's choices in free play.

No production activation or rules changes. Await player trial feedback and acceptance.