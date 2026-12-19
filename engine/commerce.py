"""A finite, bilateral material invoice at the pinned commercial-unit price."""
from . import characters as c, equipment as eq, kernel, quantities as qty
from .resolution import fields, identifier, integer, require


def invoice(db,buyer_id,seller_id,lines):
    require(buyer_id!=seller_id,"distinct counterparties required")
    buyer=c.load(db,buyer_id)
    seller=c.load(db,seller_id)
    require(buyer["place"]==seller["place"],"counterparties must be present")
    require(isinstance(lines,list) and 0<len(lines)<=64,"invalid invoice")
    source_ids=set()
    destination_ids={eq.identity(g) for g in buyer["gear"]}
    gross=0
    for line in lines:
        fields(line,("lot","new_lot","count"),("micros",))
        source=identifier(line["lot"])
        destination=identifier(line["new_lot"])
        require(source not in source_ids and destination not in destination_ids,"duplicate invoice lot")
        source_ids.add(source);destination_ids.add(destination)
        g=eq.lot(seller,source)
        record=kernel.lookup(db,**g["entry"])
        require(record["kind"]=="material" and eq.where(g) in ("carried","pouch","backpack"),"material unavailable for sale")
        require(g.get("quality","standard")=="standard" and not g.get("enchants") and "condition" not in g,"special lot needs separate appraisal")
        units=qty.validate(line,record)
        require(units<=qty.amount(g),"insufficient stock")
        gross+=units*integer(record["data"]["price_c"])
    low,high=sorted((buyer_id,seller_id))
    row=db.execute("select microcopper from settlement_remainder where low_id=? and high_id=?",(low,high)).fetchone()
    prior=row[0] if row else 0
    sign=1 if buyer_id==low else -1
    net=prior+sign*gross
    # Round once in the direction of this invoice, carrying the exact signed residual.
    due=(sign*net+qty.SCALE//2)//qty.SCALE
    coins=sign*due
    quote=dict(gross_microcopper=gross,settled_copper=due,remainder_microcopper=net-coins*qty.SCALE)
    return buyer,seller,quote


def purchase(db,a):
    from .encounter import living,save
    fields(a,("op","actor","seller","lines","accepted_copper","public"))
    require(type(a["public"]) is bool,"invalid projection")
    buyer_id=identifier(a["actor"]);seller_id=identifier(a["seller"])
    buyer,seller,quote=invoice(db,buyer_id,seller_id,a["lines"])
    living(buyer,True);living(seller,True)
    coins=quote["settled_copper"]
    require(integer(a["accepted_copper"])==coins and coins<=buyer["copper"],"price or funds mismatch")
    for line in a["lines"]:
        g=eq.lot(seller,line["lot"]);units=qty.amount(line)
        buyer["gear"].append(qty.put({**g,"lot":line["new_lot"],"location":"carried"},units))
        eq.take_subunits(seller,g,units)
    buyer["copper"]-=coins;seller["copper"]+=coins
    for key,actor in ((buyer_id,buyer),(seller_id,seller)):
        actor["carried_g"]=eq.mass(db,actor)
        save(db,key,actor)
    low,high=sorted((buyer_id,seller_id))
    db.execute("insert into settlement_remainder values(?,?,?) on conflict(low_id,high_id) do update set microcopper=excluded.microcopper",
               (low,high,quote["remainder_microcopper"]))
    return quote if a["public"] else {"concealed":True}
