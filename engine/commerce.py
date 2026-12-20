"""Exact M4.1 trade and M5 persistent merchant offers."""
import json
from . import accounts, characters as c, equipment as eq, encounter, kernel, quantities as qty
from . import liabilities
from .liabilities import FACTOR, SCALE
from .resolution import boolean, fields, identifier, integer, label, require

QUALITY = dict(zip(eq.QUALITIES, (40, 70, 100, 150, 250, 500)))
BANDS = {"retail": (100, 120), "merchant": (50, 75), "wholesale": (60, 85),
         "direct": (90, 110), "liquidation": (25, 50)}


def settlement(db, buyer, seller, gross, book=None, customer=None, commit=False):
    if book is None:
        low, high = sorted((buyer, seller))
        row = db.execute("SELECT microcopper,fraction FROM settlement_remainder WHERE low_id=? AND high_id=?",
                         (low, high)).fetchone()
        prior = row[0] * FACTOR + row[1] if row else 0
        sign = 1 if buyer == low else -1
    else:
        row = db.execute("SELECT residual FROM account_carry WHERE account=? AND customer=?", (book, customer)).fetchone()
        prior = row[0] if row else 0
        sign = 1 if buyer == customer else -1
    due = (gross + sign * prior + SCALE // 2) // SCALE
    remainder = prior + sign * (gross - due * SCALE)
    micro = abs(remainder) // FACTOR * (-1 if remainder < 0 else 1)
    fraction = remainder - micro * FACTOR
    if commit:
        if book is None:
            liabilities.update_pair(db, low, high, prior, remainder)
            db.execute("INSERT INTO settlement_remainder VALUES(?,?,?,?) ON CONFLICT(low_id,high_id) "
                       "DO UPDATE SET microcopper=excluded.microcopper,fraction=excluded.fraction",
                       (low, high, micro, fraction))
        else:
            liabilities.update_pair(db, customer, book, prior, remainder, True)
            db.execute("INSERT INTO account_carry VALUES(?,?,?) ON CONFLICT(account,customer) "
                       "DO UPDATE SET residual=excluded.residual", (book, customer, remainder))
    return due, micro, fraction


def validate_offer(db, row):
    require(row["quality"] in QUALITY and row["channel"] in BANDS, "invalid offer")
    require(row["side"] in ("ask", "bid"), "unknown trade direction")
    if row["channel"] in ("retail", "merchant", "liquidation"):
        require((row["side"] == "ask") == (row["channel"] == "retail"), "incorrect trade direction")
    integer(row["modifier"], *BANDS[row["channel"]])
    integer(row["availability"], 1)
    integer(row["conditions"], 1)
    label(row["reason"])
    identifier(row["id"])
    c.record(db, dict(id=row["place"], version=row["version"]), {"place"})
    record = kernel.lookup(db, row["item"], row["revision"])
    price = kernel.lookup(db, row["item"], row["price_version"])
    require("price_c" in price["data"], "missing price revision")
    require(record["kind"] in c.GEAR and "price_c" in record["data"], "unpriced item")
    if record["kind"] == "consumable":
        from .professions import consumable
        require(consumable({"id": record["id"], "version": record["version"]}, record["data"]), "staged consumable")
    remaining = accounts.stored(row["remaining"])
    if remaining:
        qty.validate(qty.put({}, remaining), record)
    if row["account"] is not None:
        book = db.execute("SELECT * FROM account WHERE id=?", (row["account"],)).fetchone()
        require(book and (not remaining or not book["closed"]), "inactive account")
        require(book["owner"] == row["merchant"] and book["kind"] in ("business", "faction"), "invalid merchant account")
    integer(row["fee"])
    require(bool(row["fee"]) == bool(row["fee_account"]), "invalid fee terms")
    if row["fee_account"] and remaining:
        accounts.account(db, row["fee_account"])
    if row["appraisal"] is not None:
        extra = json.loads(row["appraisal"])
        fields(extra, ("material", "enchantment", "history", "condition", "seller", "lot", "snapshot"))
        for key in ("material", "enchantment", "history", "condition"):
            integer(extra[key], -10**12, 10**12)
        identifier(extra["seller"])
        identifier(extra["lot"])
        require(extra["snapshot"]["entry"] == dict(id=row["item"], version=row["revision"]), "invalid appraisal")


def offer(db, a):
    if a["op"] == "close_offer":
        fields(a, ("op", "id", "reason"))
        result = db.execute("UPDATE offer SET remaining='0',reason=? WHERE id=?", (label(a["reason"]), identifier(a["id"])))
        require(result.rowcount, "unknown offer")
        return {"concealed": True}
    fields(a, ("op", "id", "merchant", "entry", "quality", "side", "channel", "availability", "conditions",
               "modifier", "limit", "reason"), ("account", "appraisal", "fee_account", "fee", "operator"))
    if "operator" in a:
        require(a.get("account"), "delegation requires a business")
        accounts.authority(db, a["account"], a["operator"])
    merchant = c.load(db, a["merchant"])
    fields(a["entry"], ("id", "version"))
    fields(a["limit"], ("count",), ("micros",))
    extra = None
    if "appraisal" in a:
        extra = dict(a["appraisal"])
        fields(extra, ("material", "enchantment", "history", "condition", "seller", "lot"))
        extra["snapshot"] = eq.lot(c.load(db, extra["seller"]), extra["lot"])
        extra = kernel.encode(extra)
    row = dict(id=identifier(a["id"]), merchant=identifier(a["merchant"]), account=a.get("account"),
               place=merchant["place"]["id"], version=merchant["place"]["version"],
               item=identifier(a["entry"]["id"]), revision=integer(a["entry"]["version"], 1),
               price_version=kernel.lookup(db, a["entry"]["id"])["version"], quality=a["quality"], side=a["side"], channel=a["channel"], availability=a["availability"],
               conditions=a["conditions"], modifier=a["modifier"], remaining=str(qty.amount(a["limit"])),
               reason=a["reason"], appraisal=extra, fee_account=a.get("fee_account"), fee=a.get("fee", 0))
    validate_offer(db, row)
    db.execute("INSERT INTO offer VALUES(:id,:merchant,:account,:place,:version,:item,:revision,"
               ":price_version,:quality,:side,:channel,:availability,:conditions,:modifier,:remaining,:reason,:appraisal,:fee_account,:fee)", row)
    return {"concealed": True}


def market_price(row, record, seller_id, line, lot):
    require(lot["entry"] == dict(id=row["item"], version=row["revision"]) and
            lot.get("quality", "standard") == row["quality"], "lot does not match offer")
    base = integer(record["data"]["price_c"]) * QUALITY[row["quality"]]
    if row["appraisal"]:
        extra = json.loads(row["appraisal"])
        require(extra["seller"] == seller_id and extra["lot"] == line["lot"] and extra["snapshot"] == lot,
                "appraisal no longer matches")
        base += 100 * sum(extra[key] for key in ("material", "enchantment", "history", "condition"))
    else:
        require(not lot.get("enchants") and "condition" not in lot, "individual appraisal required")
    require(base > 0, "positive valuation required")
    return base * row["availability"] * row["conditions"] * row["modifier"]


def calculate(db, buyer_id, seller_id, lines, customer=None, commit=False, before=None):
    require(buyer_id != seller_id, "distinct counterparties required")
    buyer, seller = c.load(db, buyer_id), c.load(db, seller_id)
    from . import atlas
    require(atlas.accessible(db,buyer["place"]["id"]),"market unavailable")
    require(buyer["place"] == seller["place"] and not db.execute(
        "SELECT 1 FROM journey WHERE actor IN (?,?)", (buyer_id,seller_id)).fetchone(), "counterparties must be present")
    require(isinstance(lines, list) and 0 < len(lines) <= 64, "invalid invoice")
    if customer is None:
        require(not db.execute("SELECT 1 FROM offer WHERE merchant IN (?,?) LIMIT 1", (buyer_id, seller_id)).fetchone(),
                "registered merchants require market terms")
    else:
        require(customer in (buyer_id, seller_id), "customer must be a party")
    merchant = seller_id if customer == buyer_id else buyer_id
    source_ids = set()
    destination_ids = {eq.identity(g) for g in buyer["gear"]}
    reserved = {}
    fees = {}
    gross = 0
    book = None
    for line in lines:
        fields(line, ("lot", "new_lot", "count") + (("offer",) if customer else ()), ("micros",))
        source = identifier(line["lot"])
        destination = identifier(line["new_lot"])
        require(source not in source_ids and destination not in destination_ids, "duplicate invoice lot")
        source_ids.add(source)
        destination_ids.add(destination)
        lot = eq.lot(seller, source)
        require(eq.where(lot) in ("carried", "pouch", "backpack"), "lot unavailable")
        require(not any(p["vessel"] == source and p["status"] in ("working", "choice")
                        for p in seller.get("projects", {}).values()), "committed vessel")
        require(not any(eq.where(g) == "inside/" + source for g in seller["gear"]), "empty container first")
        record = kernel.lookup(db, **lot["entry"])
        units = qty.validate(line, record)
        require(units <= qty.amount(lot), "insufficient stock")
        if customer:
            key = identifier(line["offer"])
            row = db.execute("SELECT * FROM offer WHERE id=?", (key,)).fetchone()
            require(row and row["merchant"] == merchant and (row["side"] == "ask") == (customer == buyer_id)
                    and buyer["place"] == dict(id=row["place"], version=row["version"]), "invalid local offer")
            require(not reserved or book == row["account"], "separate business invoices required")
            book = row["account"]
            if row["fee"] and key not in reserved:
                fees[key] = (row["fee_account"], row["fee"])
            available = reserved.get(key, accounts.stored(row["remaining"]))
            require(available >= units, "offer exhausted")
            reserved[key] = available - units
            price = kernel.lookup(db, row["item"], row["price_version"])
            gross += units * market_price(row, price, seller_id, line, lot)
        else:
            require(record["kind"] == "material" and lot.get("quality", "standard") == "standard"
                    and not lot.get("enchants") and "condition" not in lot, "standard material required")
            gross += units * integer(record["data"]["price_c"]) * FACTOR
    if before is not None:
        for party, sheet in ((buyer_id, buyer), (seller_id, seller)):
            before["actor", party] = liabilities.position(db, "actor", party, sheet["copper"])
        for key in {book, *(k for k, _ in fees.values())} - {None}:
            before["account", key] = liabilities.position(db, "account", key, int(accounts.account(db, key)["balance"]))
    due, micro, fraction = settlement(db, buyer_id, seller_id, gross, book, customer, commit)
    if customer:
        fee_total = sum(amount for _, amount in fees.values())
        customer_cost = (due if buyer_id == customer else -due) + fee_total
        quote = dict(settled_copper=due, denominations=accounts.denominations(due), fees_copper=fee_total,
                     customer_pays=max(0, customer_cost), customer_receives=max(0, -customer_cost),
                     exact_copper=liabilities.decimal_copper(gross), buyer=buyer_id, seller=seller_id,
                     stock_owner=merchant, cash_account=book, terms=[dict(db.execute("SELECT id,item,revision,price_version,quality,availability,conditions,modifier "
                                            "FROM offer WHERE id=?", (key,)).fetchone()) for key in reserved])
    else:
        quote = dict(gross_microcopper=gross // FACTOR, settled_copper=due, remainder_microcopper=micro)
        if fraction:
            quote["remainder_fraction"] = fraction
    if commit:
        for key, (collector, fee) in fees.items():
            owner = accounts.account(db, collector)["owner"]
            accounts.post(db, customer, owner, None, collector, fee, "fees", key)
        for key, remaining in reserved.items():
            db.execute("UPDATE offer SET remaining=? WHERE id=?", (str(remaining), key))
    return buyer, seller, quote, book


def invoice(db, buyer_id, seller_id, lines):
    return calculate(db, buyer_id, seller_id, lines)[:3]


def market_quote(db, q):
    fields(q, ("actor", "buyer", "seller", "lines"))
    return calculate(db, q["buyer"], q["seller"], q["lines"], identifier(q["actor"]))[2]


def purchase(db, a):
    market = a["op"] == "trade"
    fields(a, ("op", "actor", "seller", "lines", "accepted_copper", "public") + (("buyer",) if market else ()), ("accepted_fees",) if market else ())
    public = boolean(a["public"])
    buyer_id = identifier(a["buyer"] if market else a["actor"])
    seller_id = identifier(a["seller"])
    customer = identifier(a["actor"]) if market else None
    before = {}
    buyer, seller, quote, book = calculate(db, buyer_id, seller_id, a["lines"], customer, True, before)
    encounter.living(buyer, True)
    encounter.living(seller, True)
    coins = quote["settled_copper"]
    require(accounts.money(a["accepted_copper"]) == coins, "price mismatch")
    debit = book if customer == seller_id else None
    credit = book if customer == buyer_id else None
    if debit is None:
        require(coins <= buyer["copper"], "insufficient funds")
        buyer["copper"] -= coins
    if credit is None:
        seller["copper"] += coins
    if market:
        fee_total = quote["fees_copper"]
        require(accounts.money(a.get("accepted_fees", 0)) == fee_total, "unaccepted fees")
        wallet = buyer if customer == buyer_id else seller
        require(wallet["copper"] >= fee_total, "insufficient funds for fees")
        wallet["copper"] -= fee_total
    if coins:
        category = "materials" if debit and all(kernel.lookup(db, **eq.lot(seller, l["lot"])["entry"])["kind"] == "material"
                                                 for l in a["lines"]) else "sale"
        accounts.post(db, buyer_id, seller_id, debit, credit, coins, category, "market" if market else "materials")
    for line in a["lines"]:
        lot = eq.lot(seller, line["lot"])
        units = qty.amount(line)
        eq.transfer_tree(db, seller, buyer, lot, line["new_lot"], units)
    wallets = {buyer_id: buyer, seller_id: seller}
    liabilities.guard(db, before, lambda kind, key: wallets[key]["copper"] if kind == "actor"
                      else int(accounts.account(db, key)["balance"]))
    for key, actor in ((buyer_id, buyer), (seller_id, seller)):
        actor["carried_g"] = eq.mass(db, actor)
        encounter.save(db, key, actor)
    quote["balance"] = liabilities.summary(db, customer or buyer_id, (seller if customer == seller_id else buyer)["copper"])
    return quote if public else {"concealed": True}


def audit(db):
    for row in db.execute("SELECT * FROM offer"):
        validate_offer(db, row)
    for micro, fraction in db.execute("SELECT microcopper,fraction FROM settlement_remainder"):
        require(type(fraction) is int and micro * fraction >= 0 and abs(micro * FACTOR + fraction) <= SCALE // 2,
                "invalid settlement precision")
    require(not db.execute("SELECT 1 FROM account_carry WHERE abs(residual)>? LIMIT 1", (SCALE // 2,)).fetchone(),
            "invalid account settlement")
