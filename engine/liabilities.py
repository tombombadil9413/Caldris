"""Indexed exact commercial balances. Receivables never offset other creditors."""
from . import kernel, quantities
from .resolution import identifier, label, require

FACTOR = 100**4
SCALE = quantities.SCALE * FACTOR


def totals(db, kind, party):
    row = db.execute("SELECT payable,receivable,credit FROM exposure WHERE kind=? AND party=?", (kind, party)).fetchone()
    return tuple(map(int, row)) if row else (0, 0, 0)


def change(db, kind, party, old, new):
    payable, receivable, _ = totals(db, kind, party)
    payable += max(new, 0) - max(old, 0)
    receivable += max(-new, 0) - max(-old, 0)
    require(min(payable, receivable) >= 0, "commercial balance inconsistent")
    db.execute("INSERT INTO exposure(kind,party,payable,receivable) VALUES(?,?,?,?) "
               "ON CONFLICT(kind,party) DO UPDATE SET payable=excluded.payable,receivable=excluded.receivable",
               (kind, party, str(payable), str(receivable)))


def update_pair(db, first, second, old, new, business=False):
    if old != new:
        change(db, "actor", first, old, new)
        change(db, "account" if business else "actor", second, -old, -new)


def reserve(payable, credit):
    return max(0, (payable + SCALE - 1) // SCALE - credit)


def available(db, party, balance, kind="actor"):
    payable, _, credit = totals(db, kind, party)
    return balance - reserve(payable, credit)


def decimal_copper(value):
    whole, fraction = divmod(value, SCALE)
    return f"{whole}.{fraction:014d}".rstrip("0").rstrip(".")


def summary(db, party, balance, kind="actor"):
    payable, receivable, credit = totals(db, kind, party)
    locked = reserve(payable, credit)
    return dict(payable_copper=decimal_copper(payable), receivable_copper=decimal_copper(receivable),
                credit_limit_copper=credit, reserved_copper=locked, spendable_copper=max(0, balance - locked))


def authorize(db, kind, party, credit, authority):
    require(kind in ("actor", "account"), "invalid credit subject")
    identifier(party)
    label(authority)
    require(type(credit) is int and credit >= 0, "invalid credit limit")
    if kind == "actor":
        from .characters import load
        cash = load(db, party)["copper"]
    else:
        from .accounts import account
        cash = int(account(db, party)["balance"])
    require(cash >= reserve(totals(db, kind, party)[0], credit), "outstanding liabilities")
    db.execute("INSERT INTO exposure VALUES(?,?,'0','0',?,?) ON CONFLICT(kind,party) DO UPDATE SET "
               "credit=excluded.credit,authority=excluded.authority", (kind, party, str(credit), authority))


def migrate(db):
    for low, high, value in db.execute("SELECT low_id,high_id,microcopper FROM settlement_remainder"):
        update_pair(db, low, high, 0, value * FACTOR)


def audit(db):
    expected = {}
    def add(kind, party, amount):
        pair = expected.setdefault((kind, party), [0, 0])
        pair[int(amount < 0)] += abs(amount)
    for low, high, micro, fraction in db.execute("SELECT * FROM settlement_remainder"):
        residual = micro * FACTOR + fraction
        add("actor", low, residual)
        add("actor", high, -residual)
    for account, customer, residual in db.execute("SELECT * FROM account_carry"):
        add("actor", customer, residual)
        add("account", account, -residual)
    for row in db.execute("SELECT * FROM exposure"):
        kind, party = row["kind"], row["party"]
        require(kind in ("actor", "account"), "unknown debtor kind")
        if kind == "actor":
            require(db.execute("SELECT 1 FROM actor WHERE id=?", (party,)).fetchone(), "missing debtor")
        else:
            require(db.execute("SELECT 1 FROM account WHERE id=?", (party,)).fetchone(), "missing business")
        amounts = expected.pop((kind, party), [0, 0])
        require([row["payable"], row["receivable"]] == list(map(str, amounts)), "incorrect exposure")
        limit = int(row["credit"])
        require(limit >= 0 and str(limit) == row["credit"], "invalid credit")
        if limit:
            label(row["authority"])
    require(not any(any(pair) for pair in expected.values()), "unreserved exposure")


def position(db, kind, party, cash):
    debt, _, limit = totals(db, kind, party)
    return cash, debt, max(0, debt - (cash + limit) * SCALE)


def guard(db, before, cash, *, settlement=False):
    """Compare exact shortfalls, including changes too small to change rounded reserves."""
    for (kind, key), (start, payable, deficit) in before.items():
        end, debt, gap = position(db, kind, key, cash(kind, key))
        require(end >= 0, "negative cash")
        if not deficit:
            require(not gap, "insufficient cash after reserving liabilities")
        elif (end, debt) != (start, payable):
            # A bilateral settlement may use reserved coins to discharge the same debt.
            require(debt <= payable and (end >= start or settlement and debt < payable)
                    and (gap < deficit or settlement and gap == deficit and debt < payable),
                    "legacy shortfall must improve without new borrowing")
