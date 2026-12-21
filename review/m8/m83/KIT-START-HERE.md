# M8.3 shared-primitives kit (unapproved candidate)

Synthetic evidence only. It does not start or touch any campaign. Run from a checkout of the candidate commit named in
[../M82-SHARED-PRIMITIVES.md](../M82-SHARED-PRIMITIVES.md).

## Fixture

- `tests/fixtures/m82-holds.zip`, sha256 `3663777f449b9058805b394778f91b6037e1e6a402dcaa2c82becc675efad373`, with its
  receipt `tests/fixtures/m82-holds.receipt.json`.
- Built by the exact production M8.2 reader (`90a73ec`, runtime `e7ab3f8`) with `build_m82_fixture.py`. One caster
  holds `foe` in Arcane Snare (HP 12 on the effect row). A giant spider webs `pc` (authored web HP 4).

## Reproduce

```sh
git worktree add --detach /tmp/m82 90a73ec          # the M8.2 reader, for the old-reader refusal
python -B review/m8/m83/reproduce.py /tmp/m83-out /tmp/m82
```

`reproduction.json` records each step in order:

1. The verified restore and the schema 9→10 upgrade, with the features it creates.
2. A refused out-of-bounds DC. The revision and the features are unchanged.
3. A strike on the snare (4 damage, 12→8), then the identical request replayed byte-for-byte.
4. A strike that destroys the web, which releases `pc`.
5. Validate, export and a second verified restore.
6. The M8.2 reader's refusal of the M8.3 archive (`incompatible version`, no slot created).

Dice are fixed faces supplied to the native transaction (synthetic). The requests in the file are the exact JSON a DM
console sends.

## By hand, with an explicit database path and real dice

```sh
python -B caldris.py verify-restore tests/fixtures/m82-holds.zip /tmp/slot @tests/fixtures/m82-holds.receipt.json
python -B caldris.py --db /tmp/slot/state.sqlite verify
python -B caldris.py --db /tmp/slot/state.sqlite adjudicate @request.json
```

Each `request.json` is one `strike_feature` request taken from `reproduction.json`. Update `expected_revision` to the
slot's current revision. Sending the same request again replays its stored result.
