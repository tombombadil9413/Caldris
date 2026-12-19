"""Finite account books and contracts. Every operation runs inside kernel.transact."""
import hashlib
from . import characters, encounter, kernel, liabilities
from .resolution import fields, identifier, integer, label, require

PREFIX = "obligation/"
KINDS = {"personal", "business", "deposit", "escrow", "vault", "faction"}
PROPERTY = {"residential", "commercial", "industrial", "agricultural", "undeveloped", "fortified", "estate"}
EXPENSES = {"materials", "wages", "rent", "overhead", "taxes", "fees", "dues", "tolls", "permits", "interest"}
CAPITAL = {"investment", "withdrawal", "transfer", "principal", "property", "escrow"}
CATEGORIES = EXPENSES | CAPITAL | {"sale", "service"}
DM_ACTIONS = {"authorize_credit", "close_account", "open_account", "assign_manager", "book_transfer", "contract", "resolve_default",
              "register_property", "transfer_title", "lease_property", "end_lease"}


def money(value, minimum=0):
    require(type(value) is int and value >= minimum, "integer copper required")
    return value


def stored(value, minimum=0):
    amount = money(int(value), minimum)
    require(str(amount) == value, "invalid stored amount")
    return amount


def denominations(copper):
    platinum, remainder = divmod(money(copper), 1_000_000)
    gold, remainder = divmod(remainder, 10_000)
    silver, copper = divmod(remainder, 100)
    return dict(platinum=platinum, gold=gold, silver=silver, copper=copper)


def account(db, key):
    row = db.execute("SELECT * FROM account WHERE id=?", (identifier(key),)).fetchone()
    require(row and not row["closed"], "unknown or closed account")
    return row


def authority(db, key, actor):
    row = account(db, key)
    require(actor in (row["owner"], row["manager"]), "no account authority")
    encounter.living(characters.load(db, actor), True)
    return row


def post(db, payer, payee, debit, credit, amount, category, source, periods=1):
    """Account balances change here. The caller handles physical purse and inventory mutations."""
    money(amount, 1)
    require(category in CATEGORIES and (debit != credit or debit is None and payer != payee), "invalid transfer")
    for key, owner, delta in ((debit, payer, -amount), (credit, payee, amount)):
        if key is None:
            continue
        row = account(db, key)
        require(row["owner"] == owner, "account owner mismatch")
        balance = stored(row["balance"]) + delta
        require(balance >= 0, "insufficient account balance")
        if delta < 0:
            require(liabilities.available(db, key, balance, "account") >= 0, "insufficient account reserve")
        db.execute("UPDATE account SET balance=? WHERE id=?", (str(balance), key))
    db.execute("INSERT INTO posting(at,payer,payee,debit,credit,amount,category,periods,source) VALUES(?,?,?,?,?,?,?,?,?)",
               (kernel.state(db)["seconds"], payer, payee, debit, credit, str(amount), category, periods, source))


def transfer(db, debit, credit, amount, category, source, periods=1):
    post(db, account(db, debit)["owner"], account(db, credit)["owner"],
         debit, credit, amount, category, source, periods)


def cash(db, action):
    fields(action, ("op", "actor", "account", "amount"))
    owner = identifier(action["actor"])
    key = action["account"]
    row = account(db, key)
    require(owner == row["owner"] and row["kind"] != "escrow", "restricted funds")
    actor = characters.load(db, owner)
    encounter.living(actor, True)
    amount = money(action["amount"], 1)
    if action["op"] == "deposit":
        require(liabilities.available(db, owner, actor["copper"]) >= amount, "insufficient spendable cash")
        actor["copper"] -= amount
        post(db, owner, owner, None, key, amount, "investment", "deposit")
    else:
        post(db, owner, owner, key, None, amount, "withdrawal", "withdrawal")
        actor["copper"] += amount
    encounter.save(db, owner, actor)
    return {"purse": actor["copper"], "balance": stored(account(db, key)["balance"])}


def event_id(key, due, decision):
    payload = kernel.encode([key, due, decision]).encode()
    return PREFIX + hashlib.sha256(payload).hexdigest()


def schedule(db, key, due, notice=None):
    event = event_id(key, due, bool(notice))
    db.execute("INSERT INTO scheduled(id,due,prompt,decision,visible) VALUES(?,?,?,?,?)",
               (event, due, notice or "Contract settlement", int(bool(notice)), int(bool(notice))))
    return event


def new_contract(db, a):
    fields(a, ("op", "id", "debit", "credit", "amount", "category", "due",
               "interval", "periods", "consequence"), ("notice",))
    key = identifier(a["id"])
    category = a["category"]
    require(category in CATEGORIES and a["debit"] != a["credit"], "invalid obligation")
    account(db, a["debit"])
    account(db, a["credit"])
    amount = money(a["amount"], 1)
    periods = integer(a["periods"], 1)
    interval = integer(a["interval"], int(periods > 1))
    due = integer(a["due"], kernel.state(db)["seconds"] + 1)
    integer(due + (periods - 1) * interval)
    notice = label(a["notice"]) if "notice" in a else None
    db.execute("INSERT INTO obligation VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
               (key, a["debit"], a["credit"], str(amount), category, due, interval, periods,
                "active", schedule(db, key, due), label(a["consequence"]), notice))


def settle_due(db, event, end):
    """Aggregate only within a window with no intervening scheduled action."""
    contract = db.execute("SELECT * FROM obligation WHERE event=? AND status='active'", (event,)).fetchone()
    require(contract, "orphan obligation")
    key, due = contract["id"], contract["due"]
    require(due == kernel.state(db)["seconds"], "contract clock mismatch")
    other = db.execute("SELECT due FROM scheduled WHERE resolved=0 AND id<>? AND due<=? "
                       "ORDER BY due,decision,id LIMIT 1", (event, end)).fetchone()
    horizon = max(due, other[0] - 1) if other else end
    step = contract["interval"]
    periods = min(contract["remaining"], 1 + (horizon - due) // step) if step else 1
    amount = stored(contract["amount"], 1)
    available = stored(account(db, contract["debit"])["balance"])
    available = max(0, liabilities.available(db, contract["debit"], available, "account"))
    paid = min(periods, available // amount)
    if paid == 0:
        db.execute("UPDATE obligation SET status='default',event=NULL WHERE id=?", (key,))
        if contract["notice"]:
            schedule(db, key, due, contract["notice"])
        return
    transfer(db, contract["debit"], contract["credit"], amount * paid, contract["category"], key, paid)
    remaining = contract["remaining"] - paid
    next_due = due + step * paid if remaining else due + step * (paid - 1)
    following = schedule(db, key, next_due) if remaining else None
    db.execute("UPDATE obligation SET remaining=?,due=?,status=?,event=? WHERE id=?",
               (remaining, next_due, "active" if remaining else "paid", following, key))


def property_action(db, a):
    op, key = a["op"], identifier(a["id"])
    if op == "register_property":
        fields(a, ("op", "id", "owner", "kind", "place"))
        characters.record(db, a["place"], {"place"})
        require(a["kind"] in PROPERTY, "unknown property type")
        db.execute("INSERT INTO property VALUES(?,?,?,?,?,NULL,NULL)",
                   (key, a["place"]["id"], a["place"]["version"], a["kind"], identifier(a["owner"])))
        return
    row = db.execute("SELECT * FROM property WHERE id=?", (key,)).fetchone()
    require(row and row["owner"] == a["owner"], "title mismatch")
    if op == "end_lease":
        fields(a, ("op", "id", "owner", "reason"))
        label(a["reason"])
        require(row["lease"] and db.execute("SELECT status FROM obligation WHERE id=?", (row["lease"],)).fetchone()[0]
                in ("paid", "settled"), "outstanding lease")
        db.execute("UPDATE property SET lease=NULL,tenant=NULL WHERE id=?", (key,))
        return
    require(row["lease"] is None, "existing lease needs settlement")
    if op == "lease_property":
        fields(a, ("op", "id", "owner", "tenant", "contract"))
        terms = a["contract"]
        require(terms["op"] == "contract" and terms["category"] == "rent" and
                a["tenant"] != row["owner"] and account(db, terms["debit"])["owner"] == a["tenant"]
                and account(db, terms["credit"])["owner"] == row["owner"], "invalid lease")
        new_contract(db, terms)
        db.execute("UPDATE property SET lease=?,tenant=? WHERE id=?", (terms["id"], a["tenant"], key))
    else:
        fields(a, ("op", "id", "owner", "recipient", "basis"), ("sale",))
        require(a["recipient"] != row["owner"], "same title holder")
        if a["basis"] == "sale":
            sale = a["sale"]
            fields(sale, ("debit", "credit", "amount"))
            require(account(db, sale["debit"])["owner"] == a["recipient"] and
                    account(db, sale["credit"])["owner"] == row["owner"], "sale parties mismatch")
            transfer(db, sale["debit"], sale["credit"], sale["amount"], "property", key)
        else:
            require(a["basis"] == "inheritance" and "sale" not in a, "unknown title transfer")
        db.execute("UPDATE property SET owner=? WHERE id=?", (identifier(a["recipient"]), key))


def dispatch(db, a):
    op = a["op"]
    if op in ("deposit", "withdraw"):
        return cash(db, a)
    if op == "authorize_credit":
        fields(a, ("op", "kind", "party", "limit_copper", "authority"))
        liabilities.authorize(db, a["kind"], a["party"], a["limit_copper"], a["authority"])
    elif op == "close_account":
        fields(a, ("op", "id", "owner", "reason"))
        key = identifier(a["id"])
        label(a["reason"])
        row = account(db, key)
        require(row["owner"] == a["owner"] and stored(row["balance"]) == 0, "outstanding cash or invalid owner")
        require(not any(liabilities.totals(db, "account", key)), "settle outstanding debt, credit and receivables first")
        require(not db.execute("SELECT 1 FROM obligation WHERE (debit=? OR credit=?) AND status IN ('active','default') LIMIT 1",
                               (key, key)).fetchone(), "outstanding contract")
        require(not db.execute("SELECT 1 FROM offer WHERE (account=? OR fee_account=?) AND remaining<>'0' LIMIT 1", (key,key)).fetchone(),
                "outstanding offer")
        db.execute("UPDATE account SET closed=1 WHERE id=?", (key,))
    elif op == "open_account":
        fields(a, ("op", "id", "owner", "kind", "region", "policy"))
        require(a["kind"] in KINDS, "unknown account type")
        db.execute("INSERT INTO account(id,owner,kind,region,policy) VALUES(?,?,?,?,?)",
                   (identifier(a["id"]), identifier(a["owner"]), a["kind"], identifier(a["region"]), label(a["policy"])))
    elif op == "assign_manager":
        fields(a, ("op", "id", "owner", "manager"))
        require(account(db, a["id"])["owner"] == a["owner"], "owner required")
        if a["manager"] is not None:
            identifier(a["manager"])
        db.execute("UPDATE account SET manager=? WHERE id=?", (a["manager"], a["id"]))
    elif op == "book_transfer":
        fields(a, ("op", "actor", "debit", "credit", "amount", "category", "reason"))
        authority(db, a["debit"], a["actor"])
        transfer(db, a["debit"], a["credit"], a["amount"], a["category"], label(a["reason"]))
    elif op == "contract":
        new_contract(db, a)
    elif op == "resolve_default":
        fields(a, ("op", "id", "resolution"))
        label(a["resolution"])
        changed = db.execute("UPDATE obligation SET status='settled' WHERE id=? AND status='default'", (a["id"],))
        require(changed.rowcount == 1, "no default to adjudicate")
    else:
        property_action(db, a)
    return {"concealed": True}


def finances(db, viewer, key=None):
    if key is None:
        amount = characters.load(db, viewer)["copper"]
        accounts = [dict(id=r["id"], kind=r["kind"], balance=stored(r["balance"])) for r in
                    db.execute("SELECT * FROM account WHERE owner=? AND closed=0 ORDER BY id", (viewer,))]
        titles = [dict(r) for r in db.execute("SELECT id,kind,place,owner,tenant FROM property WHERE owner=? OR tenant=? ORDER BY id",
                                             (viewer, viewer))]
        return dict(purse=amount, **liabilities.summary(db, viewer, amount), denominations=denominations(amount), accounts=accounts, property=titles)
    row = account(db, key)
    require(row["owner"] == viewer, "private books")
    income, expenses, capital = {}, {}, {}
    for side, sign in (("debit", -1), ("credit", 1)):
        for entry in db.execute(f"SELECT category,amount FROM posting WHERE {side}=?", (key,)):
            category = entry["category"]
            amount = stored(entry["amount"])
            book = capital if category in CAPITAL else income if sign == 1 else expenses
            book[category] = book.get(category, 0) + (sign * amount if book is capital else amount)
    dues = [dict(id=r["id"], due=r["due"], amount=stored(r["amount"]), status=r["status"], remaining=r["remaining"])
            for r in db.execute("SELECT * FROM obligation WHERE debit=? AND status IN ('active','default') ORDER BY due", (key,))]
    return dict(balance=stored(row["balance"]), **liabilities.summary(db, key, stored(row["balance"]), "account"), revenue=income, expenses=expenses, capital=capital,
                net=sum(income.values()) - sum(expenses.values()), obligations=dues)


def audit(db):
    balances = {}
    for row in db.execute("SELECT * FROM account"):
        require(row["kind"] in KINDS, "invalid account")
        identifier(row["id"])
        identifier(row["region"])
        label(row["policy"])
        balances[row["id"]] = stored(row["balance"])
        if row["closed"]:
            require(not balances[row["id"]] and not any(liabilities.totals(db, "account", row["id"])), "closed with obligations")
    now = kernel.state(db)["seconds"]
    running = dict.fromkeys(balances, 0)
    for entry in db.execute("SELECT * FROM posting ORDER BY seq"):
        amount = stored(entry["amount"], 1)
        integer(entry["at"], 0, now)
        integer(entry["periods"], 1)
        require(entry["category"] in CATEGORIES, "unknown posting")
        require(entry["debit"] != entry["credit"] or entry["debit"] is None and entry["payer"] != entry["payee"], "self posting")
        for side, who, sign in (("debit", "payer", 1), ("credit", "payee", -1)):
            key = entry[side]
            if key is not None:
                require(db.execute("SELECT owner FROM account WHERE id=?", (key,)).fetchone()[0] == entry[who], "unbalanced owner")
                running[key] -= sign * amount
                require(running[key] >= 0, "unfunded posting")
                balances[key] += sign * amount
    require(not any(balances.values()), "ledger imbalance")
    for row in db.execute("SELECT * FROM obligation"):
        stored(row["amount"], 1)
        label(row["consequence"])
        if row["status"] in ("active", "default"):
            account(db, row["debit"])
            account(db, row["credit"])
        require(row["category"] in CATEGORIES and row["debit"] != row["credit"], "invalid contract")
        require(row["status"] in ("paid", "settled", "default", "active"), "invalid obligation state")
        require((row["remaining"] == 0) == (row["status"] == "paid"), "invalid periods")
        integer(row["remaining"])
        integer(row["interval"], int(row["remaining"] > 1))
        integer(row["due"] + max(0, row["remaining"] - 1) * row["interval"])
        require(bool(row["event"]) == (row["status"] == "active"), "invalid contract schedule")
        if row["event"]:
            event = db.execute("SELECT * FROM scheduled WHERE id=?", (row["event"],)).fetchone()
            require(event and row["event"] == event_id(row["id"], row["due"], False)
                    and event["due"] == row["due"] >= now and not (event["decision"] or event["resolved"] or event["visible"]),
                    "invalid payment event")
    require(not db.execute("SELECT 1 FROM scheduled s LEFT JOIN obligation o ON o.event=s.id "
                           "WHERE s.id GLOB 'obligation/*' AND s.resolved=0 AND s.decision=0 AND o.id IS NULL LIMIT 1").fetchone(),
            "orphan payment")
    for row in db.execute("SELECT * FROM property"):
        characters.record(db, dict(id=row["place"], version=row["version"]), {"place"})
        require(row["kind"] in PROPERTY and (row["tenant"] is None) == (row["lease"] is None), "invalid title")
        if row["lease"]:
            lease = db.execute("SELECT * FROM obligation WHERE id=?", (row["lease"],)).fetchone()
            require(lease["category"] == "rent" and db.execute("SELECT owner FROM account WHERE id=?", (lease["debit"],)).fetchone()[0] == row["tenant"]
                    and db.execute("SELECT owner FROM account WHERE id=?", (lease["credit"],)).fetchone()[0] == row["owner"] != row["tenant"], "invalid rent")
