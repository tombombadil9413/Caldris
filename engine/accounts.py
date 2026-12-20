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
DM_ACTIONS = {"final_settlement", "authorize_credit", "close_account", "open_account", "assign_manager", "book_transfer", "contract", "resolve_default",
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


def post(db, payer, payee, debit, credit, amount, category, source, periods=1, *, settlement=False):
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
        if delta < 0 and not settlement:
            require(liabilities.available(db, key, balance, "account") >= 0, "insufficient account reserve")
        db.execute("UPDATE account SET balance=? WHERE id=?", (str(balance), key))
    leg = db.execute("INSERT INTO posting(at,payer,payee,debit,credit,amount,category,periods,source) VALUES(?,?,?,?,?,?,?,?,?)",
               (kernel.state(db)["seconds"], payer, payee, debit, credit, str(amount), category, periods, source))
    for side, key in (("debit", debit), ("credit", credit)):
        if key is not None:
            accumulate(db, key, side, category, amount)
    return leg.lastrowid


def accumulate(db, key, side, category, amount):
    args = (key, side, category)
    row = db.execute("SELECT amount FROM cashflow WHERE book=? AND side=? AND category=?", args).fetchone()
    total = amount + (stored(row[0]) if row else 0)
    db.execute("INSERT INTO cashflow VALUES(?,?,?,?) ON CONFLICT(book,side,category) DO UPDATE SET amount=excluded.amount",
               (*args, str(total)))


def transfer(db, debit, credit, amount, category, source, periods=1):
    return post(db, account(db, debit)["owner"], account(db, credit)["owner"],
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
               "interval", "periods", "consequence"), ("notice","priority"))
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
    if "priority" in a:
        db.execute("INSERT INTO priority_rule VALUES(?,?)",(key,integer(a["priority"])))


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
        resolve(db, a)
    elif op == "final_settlement":
        reconcile(db, a)
    else:
        property_action(db, a)
    return {"concealed": True}


def finances(db, viewer, key=None, *, after=None, before=None, limit=20, period=None):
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
    integer(limit, 1, 100)
    if period is None:
        entries = db.execute("SELECT side,category,amount FROM cashflow WHERE book=?", (key,))
    else:
        start, end = period
        integer(end,integer(start)+1)
        entries = period_entries(db,key,start,end)
    for side, category, amount in entries:
        book = capital if category in CAPITAL else income if side == "credit" else expenses
        sign = -1 if book is capital and side == "debit" else 1
        book[category] = book.get(category, 0) + sign * stored(amount)
    due, ident = after or (0, "")
    dues = [dict(id=r["id"], due=r["due"], amount=stored(r["amount"]), status=r["status"], remaining=r["remaining"])
            for r in db.execute("SELECT * FROM obligation WHERE debit=? AND status IN ('active','default') "
                                "AND (due,id)>(?,?) ORDER BY due,id LIMIT ?", (key, integer(due), ident, limit+1))]
    history = []
    if before is not None:
        for side in ("credit", "debit"):
            history.extend(dict(r, side=side) for r in db.execute(
                f"SELECT seq,at,amount,category,periods FROM posting WHERE {side}=? AND seq<? ORDER BY seq DESC LIMIT ?",
                (key, integer(before) or 2**63-1, limit+1)))
        history.sort(key=lambda r: -r["seq"])
    return dict(balance=stored(row["balance"]), **liabilities.summary(db, key, stored(row["balance"]), "account"), revenue=income, expenses=expenses, capital=capital,
                net=sum(income.values()) - sum(expenses.values()), basis="cashflow", period=period, money_owner=row["owner"], stock_owner=row["owner"],
                obligations=dues[:limit], next_due=[dues[limit-1]["due"],dues[limit-1]["id"]] if len(dues)>limit else None,
                history=history[:limit], next_before=history[limit-1]["seq"] if len(history)>limit else None)


def period_entries(db, key, start, end):
    """Optional half-open window. The only earlier leg that can span start is the last
    posting on each side, since scheduled aggregation stops at intervening events."""
    for side in ("debit","credit"):
        seen = db.execute(f"SELECT * FROM posting WHERE {side}=? AND at<? ORDER BY at DESC,seq DESC LIMIT 1",
                          (key,start)).fetchone()
        rows = db.execute(f"SELECT * FROM posting WHERE {side}=? AND at>=? AND at<? ORDER BY at,seq",
                          (key,start,end))
        from itertools import chain
        for entry in chain([seen] if seen else [], rows):
            n = entry["periods"]
            amount = stored(entry["amount"])
            if n > 1 and not db.execute("SELECT 1 FROM disposition WHERE leg=?", (entry["seq"],)).fetchone():
                step = db.execute("SELECT interval FROM obligation WHERE id=?", (entry["source"],)).fetchone()[0]
                first = max(0,(start-entry["at"]+step-1)//step)
                last = min(n,(end-entry["at"]+step-1)//step)
                amount = amount//n * max(0,last-first)
            elif entry["at"] < start:
                continue
            if amount:
                yield side, entry["category"], str(amount)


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

def preview_settlement(db, customer, kind, counterparty, method="nearest"):
    """Signed from the customer's perspective. Ties go away from zero."""
    identifier(customer)
    identifier(counterparty)
    require(method in ("nearest", "forgive"), "unknown settlement method")
    if kind == "actor":
        low, high = sorted((customer, counterparty))
        row = db.execute("SELECT microcopper,fraction FROM settlement_remainder WHERE low_id=? AND high_id=?",
                         (low, high)).fetchone()
        value = (row[0]*liabilities.FACTOR + row[1]) * (1 if customer == low else -1) if row else 0
    else:
        require(kind == "account", "unknown counterparty")
        account(db, counterparty)
        row = db.execute("SELECT residual FROM account_carry WHERE account=? AND customer=?",
                         (counterparty, customer)).fetchone()
        value = row[0] if row else 0
    require(value, "no outstanding balance")
    coins = 0 if method == "forgive" else (1 if value > 0 else -1) * int(2*abs(value) >= liabilities.SCALE)
    return dict(customer=customer, kind=kind, counterparty=counterparty, method=method,
                residual=value, coins=coins, adjustment=coins*liabilities.SCALE-value,
                outstanding_copper=("-" if value < 0 else "") + liabilities.decimal_copper(abs(value)))


def reconcile(db, a):
    fields(a, ("op", "preview", "customer_consent", "counterparty_consent", "agreement"))
    require(a["customer_consent"] is True and a["counterparty_consent"] is True, "bilateral agreement required")
    q = a["preview"]
    first, kind, second = q["customer"], q["kind"], q["counterparty"]
    plan = preview_settlement(db, first, kind, second, q["method"])
    require(kernel.encode(plan) == kernel.encode(q), "stale settlement terms")
    business = kind == "account"
    other = account(db, second)["owner"] if business else second
    wallets = {key: characters.load(db, key) for key in {first, other}}
    def cash_at(k, party):
        return int(account(db, party)["balance"]) if k == "account" else wallets[party]["copper"]
    before = {(k, key): liabilities.position(db, k, key, cash_at(k, key))
              for k, key in (("actor", first), (kind, second))}
    liabilities.update_pair(db, first, second, q["residual"], 0, business)
    if business:
        db.execute("UPDATE account_carry SET residual=0 WHERE account=? AND customer=?", (second, first))
    else:
        db.execute("UPDATE settlement_remainder SET microcopper=0,fraction=0 WHERE low_id=? AND high_id=?",
                   sorted((first, second)))
    coins = q["coins"]
    leg = None
    if coins:
        wallets[first]["copper"] -= coins
        if not business:
            wallets[other]["copper"] += coins
        book = second if business else None
        args = (first, other, None, book) if coins > 0 else (other, first, book, None)
        leg = post(db, *args, abs(coins), "sale", "final settlement", settlement=True)
    liabilities.guard(db, before, cash_at, settlement=True)
    for key, sheet in wallets.items():
        encounter.save(db, key, sheet)
    db.execute("INSERT INTO reconciliation VALUES(NULL,?,?,?,?,?,?,?,?,?)",
               (kernel.state(db)["seconds"], first, kind, second, q["residual"], coins, q["adjustment"],
                label(a["agreement"]), leg))


def resolve(db, a):
    fields(a, ("op", "id", "disposition", "authority", "resolution"), ("periods", "replacement"))
    row = db.execute("SELECT * FROM obligation WHERE id=? AND status='default'", (identifier(a["id"]),)).fetchone()
    require(row, "no default to adjudicate")
    prior = left = row["remaining"]
    now = kernel.state(db)["seconds"]
    kind = a["disposition"]
    authority_id = identifier(a["authority"])
    replacement = leg = None
    due = row["due"]
    status, event = "settled", None
    require(("periods" in a) == (kind == "payment") and ("replacement" in a) == (kind == "renegotiate"),
            "incorrect disposition terms")
    if kind == "payment":
        authority(db, row["debit"], authority_id)
        step = row["interval"]
        overdue = min(left, 1 + (now - due)//step) if step else 1
        count = integer(a["periods"], 1, overdue)
        leg = transfer(db, row["debit"], row["credit"], stored(row["amount"])*count, row["category"], a["id"], count)
        left -= count
        due += (count if left else count-1)*step
        status = "paid" if not left else "default" if due <= now else "active"
        if status == "active":
            event = schedule(db, a["id"], due)
    elif kind in ("forgive", "renegotiate"):
        authority(db, row["credit"], authority_id)
        if kind == "renegotiate":
            terms = a["replacement"]
            require(terms["op"] == "contract" and all(terms[k] == row[k] for k in ("debit","credit")),
                    "replacement parties mismatch")
            new_contract(db, terms)
            replacement = terms["id"]
            if db.execute("SELECT 1 FROM property WHERE lease=?", (a["id"],)).fetchone():
                require(terms["category"] == "rent", "replacement rent required")
                db.execute("UPDATE property SET lease=? WHERE lease=?", (replacement, a["id"]))
    else:
        require(kind == "enforced_discharge", "explicit default disposition required")
    db.execute("UPDATE obligation SET remaining=?,due=?,status=?,event=? WHERE id=?", (left,due,status,event,a["id"]))
    db.execute("INSERT INTO disposition VALUES(NULL,?,?,?,?,?,?,?,?,?)",
               (a["id"], now, prior, left, kind, authority_id, label(a["resolution"]), replacement, leg))


def audit_projections(db):
    expected = {}
    for entry in db.execute("SELECT debit,credit,category,amount FROM posting"):
        for side in ("debit", "credit"):
            if entry[side] is not None:
                key = entry[side], side, entry["category"]
                expected[key] = expected.get(key, 0) + stored(entry["amount"])
    require({tuple(r[:3]): stored(r[3]) for r in db.execute("SELECT * FROM cashflow")} == expected,
            "cashflow projection mismatch")
    for row in db.execute("SELECT * FROM reconciliation"):
        value, coins = row["residual"], row["coins"]
        label(row["agreement"])
        require(0 < abs(value) <= liabilities.SCALE//2 and row["adjustment"] == coins*liabilities.SCALE-value
                and (not coins or coins*liabilities.SCALE == 2*value) and bool(coins) == bool(row["leg"]),
                "unbalanced final settlement")
        if coins:
            leg = db.execute("SELECT * FROM posting WHERE seq=?", (row["leg"],)).fetchone()
            require(leg["source"] == "final settlement" and stored(leg["amount"]) == abs(coins)
                    and leg["payer" if coins>0 else "payee"] == row["customer"], "wrong settlement posting")
    for row in db.execute("SELECT * FROM disposition"):
        label(row["reason"])
        identifier(row["authority"])
        kind = row["kind"]
        require(kind in ("payment","forgive","enforced_discharge","renegotiate")
                and (kind == "renegotiate") == bool(row["replacement"])
                and (kind == "payment") == bool(row["leg"]), "invalid default outcome")
        if row["leg"]:
            leg = db.execute("SELECT * FROM posting WHERE seq=?", (row["leg"],)).fetchone()
            require(leg["source"] == row["contract"] and leg["periods"] == row["prior"] - row["unpaid"],
                    "missing arrears payment")
        else:
            require(row["prior"] == row["unpaid"], "unpaid periods lost")
