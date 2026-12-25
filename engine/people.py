"""Ordinary people as opponents, and the starting packages (DECISIONS.md, 2026-12-25).

A person is a creature sheet with its own kind of row: attributes, skill ranks and an exact kit of catalogue gear, coin and
spells. Everything it does in a fight runs through the rules a player character uses (weapons, armor, shields, spells), so
there is no separate attack table. The rows below are the source: the staged record must match them exactly.

A starting package is a ready list of ordinary goods for a new character, paid from the creation coin.
"""
from . import kernel as k
from .resolution import fields, identifier, integer, label, require

AUTHORITY = "S10"
UNARMED = dict(name="Fists", dice_count=1, dice_sides=4, type="bludgeoning", reach_or_range_m=2, resolution="physical_attack", attribute="STR", skill="Unarmed",
               damage_attribute="STR", action_cost=1, mp_cost=0)


def _p(name, stats, ranks, arms, copper, xp, behavior, habitat, tactics, hp=None, currents=(), spells=()):
    """arms: (item, location) or (item, location, count)."""
    return dict(name=name, attributes=dict(zip(("STR", "AGI", "VIT", "INT", "SPI", "CHA"), stats)), skill_ranks=ranks,
                kit=[dict(entry={"id": x[0], "version": 1}, location=x[1], count=x[2] if len(x) > 2 else 1) for x in arms], copper=copper, reward_xp_reference=xp,
                behavior=behavior, habitat=list(habitat), special_abilities_text=tactics, resources=dict(hp_override=hp, mp_max=1 if currents else 0),
                currents=list(currents), spells=[{"id": x, "version": 1} for x in spells], attack=dict(UNARMED, skill_rank=ranks.get("Unarmed", 0)), category="person",
                living=True, magical_resistance=10 + stats[4], movement_m=9, natural_dr=0, scaling="none", size="medium", visibility="dm_only", harvest_candidates=[],
                implementation_status="authored", intelligence_label="person", revision=1)


ROWS = {
    "townsperson": _p("Townsperson", (0, 0, 0, 0, 0, 0), {"Commerce": 1}, [("weapon.knife", "pouch"), ("armor.clothing", "torso")], 25, 15,
                      "Runs, hides or shouts for help. Fights only when cornered.", ("towns", "roads"), "Flees at the first wound."),
    "cutpurse": _p("Cutpurse", (-1, 3, -1, 1, 0, 1), {"Bladed Weapons": 1, "Stealth": 2, "Sleight of Hand": 3, "Acrobatics": 1},
                   [("weapon.dagger", "right"), ("armor.clothing", "torso"), ("item.hooded_mantle", "shoulders")], 60, 35,
                   "Steals and slips away. Trades information for freedom.", ("markets", "docks", "slums"), "Avoids a fair fight; runs when seen."),
    "thug": _p("Street thug", (2, 0, 1, -1, 0, 0), {"Blunt Weapons": 1, "Unarmed": 1, "Athletics": 1, "Intimidation": 1},
               [("weapon.cudgel", "right"), ("armor.quilted_vest", "torso")], 40, 40,
               "Threatens first. Wants money or obedience, not a corpse.", ("slums", "taverns", "docks"), "Gives up when hurt badly or outnumbered."),
    "bandit": _p("Bandit", (1, 2, 1, 0, 0, 0), {"Bladed Weapons": 2, "Stealth": 1, "Survival": 1}, [("weapon.shortsword", "right"), ("armor.leather", "torso")], 50, 50,
                 "Robs travellers. Prefers surrender to a fight.", ("roads", "forests", "ruins"), "Ambushes; breaks off when half the band is down."),
    "poacher": _p("Poacher", (0, 3, 0, 0, 1, -1), {"Archery": 2, "Stealth": 2, "Survival": 2, "Bladed Weapons": 1},
                  [("weapon.shortbow", "both"), ("weapon.knife", "pouch"), ("armor.padded_coat", "torso"), ("item.arrow", "carried", 20)], 35, 45,
                  "Keeps distance and away from the law.", ("forests", "hills"), "Shoots from cover and retreats when closed on."),
    "cult_adept": _p("Cult adept", (0, 1, 0, 1, 3, 2), {"Bladed Weapons": 1, "Umbra": 2, "Lore": 1},
                     [("weapon.sickle", "right"), ("item.formal_robe", "shoulders"), ("armor.clothing", "torso")], 45, 45,
                     "Serves a hidden cause. Lies well.", ("ruins", "cellars", "cities"), "Spreads dread, then lets others do the fighting.",
                     currents=("Umbra",), spells=("umbra.dread", "umbra.blur", "umbra.veil")),
    "town_guard": _p("Town guard", (2, 1, 2, 0, 0, 0), {"Polearms": 2, "Armor Handling": 1, "Investigation": 1, "Intimidation": 1},
                     [("weapon.spear", "right"), ("shield.round", "left"), ("armor.gambeson", "torso"), ("item.oil_lantern", "carried")], 80, 65,
                     "Calls out, calls for help, arrests. Kills only against lethal force.", ("towns", "gates"), "Fights in pairs; shield wall with a partner."),
    "smuggler": _p("Smuggler", (1, 2, 1, 1, 0, 2), {"Bladed Weapons": 2, "Deception": 2, "Stealth": 2, "Commerce": 1},
                   [("weapon.cutlass", "right"), ("armor.hide_jerkin", "torso"), ("item.hemp_rope_10_m", "carried")], 150, 55,
                   "Bargains, bribes, then fights for the cargo.", ("harbors", "borders", "caves"), "Buys time for the cargo to leave."),
    "hedge_mage": _p("Hedge mage", (-1, 1, 0, 3, 2, 0), {"Flame": 2, "Storm": 1, "Spellcraft": 2, "Bladed Weapons": 1},
                     [("weapon.dagger", "right"), ("armor.clothing", "torso"), ("item.travel_cloak", "shoulders")], 90, 90,
                     "Proud of a small talent, and careful of it.", ("villages", "ruins", "cities"), "Keeps back and casts; surrenders when out of mana.",
                     currents=("Flame", "Storm"), spells=("flame.firebolt", "storm.spark", "storm.wind_ward")),
    "enforcer": _p("Enforcer", (4, 0, 3, 0, 0, 1), {"Blunt Weapons": 2, "Unarmed": 2, "Athletics": 2, "Intimidation": 3, "Armor Handling": 1},
                   [("weapon.warhammer", "right"), ("armor.reinforced_leather", "torso")], 120, 130,
                   "Collects what is owed. Follows orders exactly.", ("cities", "estates"), "Goes for the strongest opponent; stops when told to."),
    "soldier": _p("Soldier", (3, 1, 2, 0, 0, 0), {"Bladed Weapons": 3, "Armor Handling": 2, "Athletics": 1},
                  [("weapon.longsword", "right"), ("shield.heater", "left"), ("armor.chainmail", "torso")], 90, 130,
                  "Disciplined. Holds ground under orders.", ("garrisons", "borders"), "Shield wall with others; retreats in good order."),
    "bounty_hunter": _p("Bounty hunter", (2, 3, 2, 1, 1, 0), {"Archery": 3, "Bladed Weapons": 2, "Survival": 3, "Investigation": 2, "Armor Handling": 1},
                        [("weapon.light_crossbow", "both"), ("weapon.shortsword", "carried"), ("armor.studded_leather_coat", "torso"), ("item.crossbow_bolt", "carried", 20),
                         ("item.hemp_rope_10_m", "carried")], 200, 110,
                        "Paid for a live capture, and patient.", ("roads", "cities"), "One aimed shot, then the blade; can be bought off."),
    "duelist": _p("Duelist", (1, 4, 1, 1, 0, 2), {"Bladed Weapons": 4, "Acrobatics": 3, "Armor Handling": 1},
                  [("weapon.rapier", "right"), ("weapon.parrying_dagger", "left"), ("armor.leather", "torso")], 300, 170,
                  "Fights for honor or a fee, and keeps to the terms.", ("cities", "courts"), "Offers a duel to first blood; stops at a clear result.", hp=36),
    "bandit_captain": _p("Bandit captain", (3, 2, 3, 1, 0, 3), {"Bladed Weapons": 3, "Armor Handling": 2, "Leadership": 3, "Intimidation": 2, "Stealth": 1},
                         [("weapon.falchion", "right"), ("shield.buckler", "left"), ("armor.brigandine", "torso")], 600, 220,
                         "Keeps a band together by shares and fear.", ("forests", "forts"), "Bargains when losing; the band breaks without them.", hp=48),
    "sergeant": _p("Veteran sergeant", (4, 1, 4, 0, 1, 2), {"Polearms": 4, "Armor Handling": 3, "Leadership": 3, "Athletics": 2},
                   [("weapon.halberd", "both"), ("armor.half_harness", "torso")], 300, 260,
                   "Protects the soldiers first and the mission second.", ("garrisons", "armies"), "Keeps the line and pulls the wounded out.", hp=52),
    "assassin": _p("Assassin", (1, 5, 2, 2, 1, 0), {"Bladed Weapons": 4, "Stealth": 5, "Acrobatics": 3, "Deception": 3, "Armor Handling": 2},
                   [("weapon.shortsword", "right"), ("weapon.dagger", "left"), ("armor.leather", "torso"), ("weapon.throwing_knife", "pouch")], 500, 240,
                   "One target, one chance, then gone.", ("cities", "courts"), "Strikes from hiding; leaves if the first blow fails.", hp=40),
    "battle_mage": _p("Battle mage", (0, 1, 2, 5, 4, 1), {"Flame": 4, "Frost": 3, "Spellcraft": 3, "Bladed Weapons": 1, "Armor Handling": 1},
                      [("focus.willow_precision_wand", "right"), ("armor.gambeson", "torso"), ("item.travel_cloak", "shoulders")], 800, 320,
                      "Trained for war and paid accordingly.", ("armies", "courts"), "Area spells first, then single targets.", hp=40,
                      currents=("Flame", "Frost"), spells=("flame.firebolt", "flame.fireball", "frost.ice_shard", "frost.ice_lance", "frost.glacial_spear", "frost.frost_ward")),
    "knight": _p("Knight", (5, 1, 4, 1, 2, 3), {"Bladed Weapons": 5, "Armor Handling": 4, "Leadership": 3, "Athletics": 3},
                 [("weapon.longsword", "right"), ("shield.heater", "left"), ("armor.full_plate", "torso")], 1000, 420,
                 "Bound by an oath. Accepts and grants quarter.", ("estates", "courts", "armies"), "Challenges the leader; never strikes the fallen.", hp=60),
    "archmage": _p("Archmage", (-1, 2, 2, 7, 6, 2), {"Flame": 6, "Storm": 5, "Spellcraft": 6, "Lore": 5, "Armor Handling": 1},
                   [("focus.clear_quartz_sphere", "right"), ("armor.clothing", "torso"), ("item.formal_robe", "shoulders")], 3000, 650,
                   "Rare, busy and hard to impress.", ("academies", "towers"), "Leaves rather than dies.", hp=52,
                   currents=("Flame", "Storm"), spells=("flame.firebolt", "storm.spark", "flame.fire_lash", "flame.fireball", "storm.lightning_bolt", "flame.inferno", "storm.tempest",
                                                         "storm.wind_ward")),
}

# Starting packages: (item, count). Prices are the catalogue's; the review shows the coin left.
PACKAGES = {
    "burglar": (("weapon.dagger", 1), ("armor.leather", 1), ("item.hooded_mantle", 1), ("item.belt_pouch", 1), ("item.file_set", 1), ("item.crowbar", 1), ("item.grappling_hook", 1),
                ("item.hemp_rope_10_m", 1), ("item.candle", 3)),
    "fighter": (("weapon.shortsword", 1), ("shield.round", 1), ("armor.gambeson", 1), ("item.leather_boots", 1), ("item.backpack", 1), ("item.blanket", 1), ("item.whetstone", 1),
                ("item.waterskin_full", 1), ("item.dried_meat_ration", 3)),
    "hunter": (("weapon.shortbow", 1), ("item.arrow", 20), ("item.quiver", 1), ("weapon.knife", 1), ("armor.quilted_vest", 1), ("item.field_snare_cord", 2), ("item.bedroll", 1),
               ("item.tinderbox", 1), ("item.waterskin_full", 1)),
    "mage": (("focus.willow_precision_wand", 1), ("weapon.quarterstaff", 1), ("armor.clothing", 1), ("item.travel_cloak", 1), ("item.blank_notebook", 1), ("item.quill", 1), ("item.ink_vial", 1),
             ("item.belt_pouch", 1)),
    "scholar": (("weapon.knife", 1), ("armor.clothing", 1), ("item.formal_robe", 1), ("item.blank_notebook", 2), ("item.quill", 2), ("item.ink_vial", 2), ("item.map_tube", 1), ("item.oil_lantern", 1),
                ("item.backpack", 1)),
    "healer": (("weapon.quarterstaff", 1), ("armor.clothing", 1), ("item.physician_bag", 1), ("item.medical_knife", 1), ("item.medical_forceps", 1), ("item.suture_kit", 1),
               ("item.splint_set", 1), ("item.linen_bandage_roll", 4), ("item.clean_dressing_bundle", 2)),
    "artisan": (("item.smith_hammer", 1), ("item.tongs", 1), ("item.file_set", 1), ("item.chisel_set", 1), ("item.work_gloves", 1), ("item.work_tunic", 1), ("item.backpack", 1), ("weapon.club", 1)),
    "trader": (("weapon.club", 1), ("armor.clothing", 1), ("item.blank_ledger", 1), ("item.balance_scale", 1), ("item.pocket_abacus", 1), ("item.saddlebags", 1), ("item.coin_purse", 1),
               ("item.travel_cloak", 1)),
    "wanderer": (("weapon.quarterstaff", 1), ("armor.clothing", 1), ("item.travel_cloak", 1), ("item.leather_boots", 1), ("item.backpack", 1), ("item.bedroll", 1), ("item.tinderbox", 1),
                 ("item.waterskin_full", 1), ("item.hardtack_ration", 3)),
}
ORDINARY = ("weapon", "armor", "shield", "focus", "equipment")   # what a new character may buy; never materials or consumables


def key_of(ref):
    key = ref["id"].removeprefix("creature.")
    return key if ref["id"].startswith("creature.") and key in ROWS else None


def raw(key):
    from .catalogue_integration import source_text
    return source_text(dict(ROWS[key], id="creature." + key))


def record(key):
    from .catalogue_integration import staged
    src = ROWS[key]
    row = staged("creature", "creature." + key, src["name"], dict(attributes=src["attributes"], attacks=[src["attack"]["name"]], resistances=[], habitat=", ".join(src["habitat"]),
                 conduct=src["behavior"]), [])
    row["data"]["m6_source"] = raw(key)
    return row


def import_people(db):
    """The people archetypes, after the equipment and spell catalogues their kits use."""
    from . import author
    from .characters import record as entry
    for src in ROWS.values():
        for line in src["kit"]: entry(db, line["entry"], set(ORDINARY))
        for spell in src["spells"]: entry(db, spell, {"spell"})
    return author.author_import(db, [record(key) for key in ROWS])


def program(src):
    """The same terms a creature program gives, with nothing beyond what a person is."""
    fields(src["attack"], tuple(UNARMED) + ("skill_rank",))
    return dict(facts=[src["special_abilities_text"]], charge=None, pack=0, sense=None, passage=None, exposed_dr=None, scopes={}, builtin_shield=0, regen=0, volley=None, grapple=None,
                rider=None, modes={"ground": dict(speed=src["movement_m"], media=None)}, ranks={s: integer(r, 0, 6) for s, r in src["skill_ranks"].items()}, blocked={}, attack=src["attack"],
                abilities={}, living=True, remains=None, affinities=list(src["currents"]), traits={}, type_dr={}, mundane=(), incorporeal=False, immune_conditions=(), no_bleeding=False,
                no_breathing=False, hp_max=src["resources"]["hp_override"], movement_m=src["movement_m"], natural_dr=0, reward_xp=src["reward_xp_reference"])


def dress(src):
    """The authored kit as inventory lots."""
    return [dict(entry=dict(line["entry"]), count=line["count"], lot=line["entry"]["id"].split(".", 1)[1], location=line["location"]) for line in src["kit"]]


def beastly(actor):
    """A creature that is not a person: it has no use for a shield's techniques."""
    return "creature" in actor and not key_of(actor["creature"]["entry"])


def strikes(db, actor):
    """What each carried weapon needs in an `attack`: its reference, skill, attribute, and range for a shot."""
    from .characters import record as entry
    from .encounter import WEAPON_SKILLS
    out = []
    for g in actor["gear"]:
        if k.lookup(db, g["entry"]["id"], g["entry"]["version"])["kind"] != "weapon": continue
        data = entry(db, g["entry"], {"weapon"})
        skill = WEAPON_SKILLS[data["profile"]["skill"]]
        quick = skill == "Archery" or "finesse" in data["properties"] and actor["stats"]["AGI"] > actor["stats"]["STR"]
        out.append(dict(weapon=g["entry"], location=g.get("location", "carried"), skill=skill, attribute="AGI" if quick else "STR"))
    return out


# --- taking what a beaten or yielding opponent carries --------------------------------------------------------------------

def loot(db, a):
    from . import atlas, characters as c, equipment as eq, quantities as q
    from .encounter import save
    from .enchanting import released
    fields(a, ("op", "actor", "target", "basis"), ("lots", "copper", "yielded", "public"))
    label(a["basis"])
    require(not db.execute("select active from encounter_guard").fetchone()[0], "search after the encounter ends")
    require(a["actor"] != a["target"], "name another person")
    hero, other = c.load(db, a["actor"]), c.load(db, a["target"])
    require("creature" in other or "npc" in other, "a player character's goods are never looted")
    require(hero["resources"]["hp"] > 0, "searcher unable")
    down = other["resources"]["hp"] == 0 or other.get("life", "alive") != "alive"
    require(down or a.get("yielded") is True, "only from someone beaten, or who yields")
    require(atlas.colocated(db, [a["actor"], a["target"]]), "not at the same place")
    coin = integer(a.get("copper", 0))
    require(coin <= other["copper"], "they do not have that much coin")
    lots = a.get("lots", [])
    require(isinstance(lots, list) and len(lots) <= 32 and (lots or coin), "name what is taken")
    for t in lots:
        fields(t, ("lot", "new_lot"), ("count", "micros"))
        line = eq.lot(other, t["lot"])
        units = q.validate(t, k.lookup(db, line["entry"]["id"], line["entry"]["version"]))
        released(db, a["target"], line)
        eq.transfer_tree(db, other, hero, line, identifier(t["new_lot"]), units)
    other["copper"] -= coin
    hero["copper"] += coin
    for who, actor in ((a["target"], other), (a["actor"], hero)):
        actor["carried_g"] = eq.mass(db, actor)
        c.clamp(db, actor, who)
        save(db, who, actor)
    return {"taken": [t["new_lot"] for t in lots], "copper": coin, "left_copper": other["copper"], "left": [eq.identity(g) for g in other["gear"]]}


def award_coin(db, a):
    """A reward or a find: coin to one character, once per source. A payer with a sheet pays from their own purse."""
    from . import characters as c
    from .encounter import save
    fields(a, ("op", "actor", "copper", "source", "basis"), ("payer", "public"))
    label(a["basis"])
    amount = integer(a["copper"], 1)
    hero = c.load(db, a["actor"])
    require("creature" not in hero and "npc" not in hero, "a character earns the reward")
    c.unique_award(db, a["actor"], a["source"], "coin")
    if "payer" in a:
        from . import atlas
        payer = c.load(db, a["payer"])
        require("creature" in payer or "npc" in payer, "the payer is not a player character")
        require(atlas.colocated(db, [a["actor"], a["payer"]]), "not at the same place")
        require(payer["copper"] >= amount, "the payer does not have that much coin")
        payer["copper"] -= amount
        save(db, a["payer"], payer)
    hero["copper"] += amount
    save(db, a["actor"], hero)
    return {"copper": amount, "purse": hero["copper"]}


# --- starting gear --------------------------------------------------------------------------------------------------------

def offered(db, ref):
    """S10: beside an origin's own list, a new character may buy ordinary catalogue goods from the creation coin."""
    row = k.lookup(db, ref["id"], ref["version"])
    return row["kind"] in ORDINARY and "price_c" in row["data"] and "profile" in row["data"]


def packages(db):
    """Only the packages this world's catalogue can supply in full."""
    out = {}
    for name, lines in PACKAGES.items():
        rows = [db.execute("select version from head where id=?", (key,)).fetchone() for key, _ in lines]
        if None in rows: continue
        gear = [dict(entry=dict(id=key, version=row[0]), count=n) for (key, n), row in zip(lines, rows)]
        out[name] = dict(gear=gear, copper=sum(k.lookup(db, g["entry"]["id"])["data"]["price_c"] * g["count"] for g in gear))
    return out


def ready(db, gear):
    """Starting goods as worn and held: the first armor on, the first weapon in hand (with the first shield), the rest carried."""
    out, taken = [], set()
    kinds = [k.lookup(db, g["entry"]["id"], g["entry"]["version"]) for g in gear]
    held = next((x for x in kinds if x["kind"] == "weapon"), next((x for x in kinds if x["kind"] == "focus"), None))
    for line, row in zip(gear, kinds):
        line = dict(line)
        spot = None
        if row["kind"] == "armor": spot = "torso"
        elif row is held: spot = "both" if row["data"]["profile"].get("hands") == 2 else "right"
        elif row["kind"] == "shield" and "both" not in taken: spot = "left"
        if spot and spot not in taken and not (spot == "both" and "left" in taken) and line.get("count") == 1:
            taken.add(spot)
            line["location"] = spot
        out.append(line)
    return out
