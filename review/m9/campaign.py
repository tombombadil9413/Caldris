"""M9 simulated campaign: one character lives in an activated world for many turns, through the guarded turn a host uses.

    python3.12 -B review/m9/campaign.py OUT.json --seed 1 --seconds 60 [--world STAGED.sqlite --launch LAUNCH.json --origin ID]

Without --world it stages and activates the small synthetic world of the beta tests. A private world is copied to a
temporary folder and never written back; the output holds counts, operation names and engine messages only, no authored text or names.

Each step picks an activity (checks, travel, study, rest, fights, shops, crafting, social scenes, quests, spells, perks) and sends
real requests, some of them deliberately wrong. After every request:
  * an exception other than a plain refusal is a finding, and so is a refusal that names nothing (a bare key or empty text);
  * a refusal must leave the whole database unchanged, a commit must add exactly one revision;
  * a repeated request must return the same receipt without rolling again;
  * the player's views must open; money may move only through actions that move money.
Regularly the whole save is validated, exported, restored and compared, and play goes on from the restored copy."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import shutil
import sqlite3
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from engine import catalogue_map as cm, characters as c, commerce, creatures as cr, enchanting as en, encounter as e, equipment as eq, host, kernel as k  # noqa: E402
from engine import people, portable, professions, scope, views, workings as w  # noqa: E402

HARM = dict(dr=0, penetration=0, susceptibility="ordinary", wound="acute", lethal=True, injury_dc=15, binary="threshold")
MONEY = {"spawn_creature", "award_coin", "trade", "respec", "npc_sheet", "npc_stock", "purchase_materials", "deposit", "withdraw", "settle_pending", "confirm_draft"}
VIEWS = ("sheet", "inventory", "journal", "market", "spellbook", "relationships", "finances", "routes")
VESSELS = {"clothing": "item.travel_cloak", "footwear": "item.leather_boots", "armor": "armor.leather", "shield": "shield.round", "focus": "focus.arcane_lens_sphere", "melee": "weapon.longsword",
           "tool": "item.tongs", "reins": "item.halter", "container": "item.belt_pouch", "object": "item.compass", "fixture": "item.wash_basin"}
SKILL = {"bladed": "Bladed Weapons", "blunt": "Blunt Weapons", "polearms": "Polearms", "archery": "Archery"}


def digest(db):
    """Everything in the save except the guard's own random tokens."""
    out = hashlib.sha256()
    for (name,) in db.execute("select name from sqlite_master where type='table' order by 1").fetchall():
        if name in ("content", "head", "canon", "session_info", "exit_version"): continue
        for row in sorted(map(repr, map(tuple, db.execute(f"select * from {name}")))): out.update((name + row).encode())
    return out.hexdigest()


class Campaign:
    def __init__(self, path, launch, origin, seed, each=0):
        self.wild, self.fuzzing = 0.0, False   # share of requests preceded by a spoiled copy; off while the character is made
        self.each = each   # validate the whole save after every turn from this one on
        self.r, self.dice = random.Random(seed), random.Random(seed + 10 ** 6)
        self.dir = Path(tempfile.mkdtemp(prefix="caldris-m9-"))
        source, copy = sqlite3.connect(f"file:{path}?mode=ro", uri=True), sqlite3.connect(self.dir / "play.sqlite")
        source.backup(copy)
        source.close(); copy.close()
        self.db = k.connect(self.dir / "play.sqlite")
        self.n = 0
        self.ops, self.refusals, self.findings, self.ms, self.stats = Counter(), Counter(), {}, [], Counter()
        self.where, self.last = "setup", None
        self.activate(launch)
        self.create(origin)
        veteran = self.r.random() < .6
        if veteran: self.send(dict(op="award_xp", actor="pc", amount=self.r.choice((60000, 200000)), source="deeds", reason="Simulated past"))
        if veteran: self.veteran()
        if veteran or self.r.random() < .7:   # most campaigns do not start from nothing: a seasoned adventurer has seen more of the rules
            self.send(dict(op="award_xp", actor="pc", amount=self.r.choice((1000, 6000, 20000, 60000, 200000)), source="past", reason="Simulated past"))
            for _ in range(30): self.grow()
            for _ in range(3): self.rest()
        self.arm()
        if self.r.random() < .5: self.send(dict(op="persona", id="hero", sheet="pc", profile=dict(name="Simulated", occupation="wanderer")), dm=True)

    # -- plumbing ------------------------------------------------------------------------------------------------------
    def find(self, kind, op, detail):
        key = f"{kind}: {op}: {detail}"[:400]
        item = self.findings.setdefault(key, dict(count=0, turn=self.n, scene=self.where))
        item["count"] += 1

    def send(self, *actions, dm=False, probe=False):
        """One guarded turn. Returns the first outcome, or None when refused."""
        if self.wild and not self.fuzzing and self.r.random() < self.wild and len(actions) == 1 and actions[0]["op"] not in ("settle_pending", "answer"): self.fuzz(actions[0], dm)
        self.n += 1
        op = actions[0]["op"]
        q = dict(id=f"m9-{self.n}", guard=scope.guard(self.db), viewer="pc", actions=list(actions), **({"adjudicate": True} if dm else {}))
        rev, coin = k.state(self.db)["revision"], self.coin()
        check = self.r.random() < .15
        before = digest(self.db) if check else None
        raised = []
        real = k.transact

        def watched(*a, **kw):
            try: return real(*a, **kw)
            except BaseException as exc:
                raised.append((exc, traceback.extract_tb(exc.__traceback__)))
                raise
        k.transact = watched
        start = time.perf_counter()
        try: out = host.turn(self.db, q, self.dice)
        except Exception as exc:
            k.transact = real
            self.find("CRASH", op, f"{type(exc).__name__} {exc} @ {spot(traceback.extract_tb(exc.__traceback__))}")
            if self.db.in_transaction: self.db.rollback()
            return None
        finally: k.transact = real
        self.ms.append((time.perf_counter() - start) * 1000)
        if not out["committed"]:
            exc, tb = raised[0]
            text = str(exc)
            if type(exc) not in (ValueError, KeyError) and not self.fuzzing: self.find("RAW ERROR", op, f"{type(exc).__name__} {text} @ {spot(tb)}")
            elif not text or not out["error"]: self.find("EMPTY REFUSAL", op, spot(tb))
            self.refusals[f"{op}: {scrub(text)}"] += 1
            if k.state(self.db)["revision"] != rev or (check and digest(self.db) != before): self.find("REFUSAL CHANGED STATE", op, scrub(text))
            self.error = text
            return None
        self.ops[op] += 1
        self.last = q
        if out.get("context") is None: self.find("NO CONTEXT", op, out.get("context_error"))
        if k.state(self.db)["revision"] != rev + 1: self.find("REVISION", op, "a commit must add one revision")
        if op not in MONEY and self.coin() != coin: self.find("MONEY", op, "coin changed without a money action")
        if check:
            again = host.turn(self.db, q, self.dice)
            if not again.get("retry") or again["receipt"]["outcomes"] != out["receipt"]["outcomes"] or k.state(self.db)["revision"] != rev + 1:
                self.find("RETRY", op, "a repeated request must return its receipt")
        self.error = None
        if self.each and self.n >= self.each: self.audit()
        return out["receipt"]["outcomes"][0]

    def spoil(self, a):
        """The same action with one thing wrong somewhere in it."""
        a = json.loads(json.dumps(a))
        spots = []

        def walk(x):
            for key in (list(x) if isinstance(x, dict) else range(len(x))):
                if (x, key) != (a, "op") and key != "op": spots.append((x, key))
                if isinstance(x[key], (dict, list)): walk(x[key])
        walk(a)
        if not spots: return a
        x, key = self.r.choice(spots)
        old = x[key]
        wild = [None, "", " ", "pc", "nobody", 0, -1, 1, 2 ** 53, 2 ** 70, 1.5, True, False, [], {}, [None], {"id": "weapon.dagger", "version": 1}, {"id": "x", "version": 9}, "a" * 5000, "\ud800", [old, old], {"x": old}]
        if type(old) is int: wild += [old + 1, old - 1, -old, old * 1000] * 3
        if self.r.random() < .15: x.pop(key)
        elif isinstance(x, dict) and self.r.random() < .1: x["surprise"] = old
        else: x[key] = self.r.choice(wild)
        return a

    def fuzz(self, a, dm):
        """A spoiled request must be refused cleanly or be a lawful action; the save stays valid either way."""
        bad = self.spoil(a)
        self.fuzzing = True
        try:
            if self.send(bad, dm=dm and self.r.random() < .9) is not None:
                self.stats["spoiled requests accepted"] += 1
                self.audit()
            else: self.stats["spoiled requests refused"] += 1
        finally: self.fuzzing = False
        self.moment()

    def fit(self, a, target, dm=True, tries=8):
        """Send, and correct the request from what each refusal says, as a host would."""
        a, table = dict(a), dict(harm=self.harm(target), rider_harm=self.harm(target), target=target, distance_m=1, at="here", basis="Simulated", reason="Simulated", confirmed=[], exposed=[dict(target=target, basis="Simulated")],
                                 toxin="ordinary", targets=[dict(target=target, distance_m=1)], lit=False, willing=True, binary="threshold", displacement_feasible=False, scene={}, length_m=1, skill="Athletics", injury_id="none",
                                 lots=[eq.identity(g) for g in self.me()["gear"][:1]], also=[], material="stone", conditions=[], concealed=False, metres=5, to="there", distance_km=1,
                                 patient=target, form="wolf", spared=[], point="here", project="none", container="none", injuries=[], adaptations=[], destination=self.me()["place"]["id"], verified=True)
        core = a["cast"] = dict(a["cast"]) if "cast" in a else a   # a ritual holds its cast; everything else is the request itself
        if core is a: a.pop("cast")
        for _ in range(tries):
            got = self.send(a, dm=dm)
            if got is not None: return got
            text, before = self.error or "", json.dumps(a, sort_keys=True)
            scene = core.get("scene") if isinstance(core.get("scene"), dict) else None
            if "unexpected fields: " in text:
                said, _, held = text.split("fields: ", 1)[1].partition(" (inside the object holding ")
                held = held.rstrip(")")
                inner = next((x for x in inside(a) if x is not a and held == (", ".join(sorted(x))[:200] or "nothing")), None) if held else None
                for part in said.split("; "):
                    word, _, names = part.partition(" ")
                    for name in names.split(", "):
                        x = core if inner is None else inner
                        if word == "unexpected" and name in x: x.pop(name)
                        elif word == "missing" and name in table: x[name] = table[name]
                        else: return None
            elif "declare harm terms exactly for a venom rider" in text and "rider_harm" not in core: core["rider_harm"] = table["rider_harm"]
            elif "declare harm terms exactly" in text: core.pop("harm") if "harm" in core else core.update(harm=table["harm"])
            elif "confirms exactly: " in text: (core if scene is None else scene)["confirmed"] = [] if text.endswith("exactly: nothing") else text.split("confirms exactly: ", 1)[1].split("; ")
            elif ("vitality payment requires consent" in text or "insufficient authorized payment" in text) and core.get("vitality") is False: core["vitality"] = True   # too little mana: pay the rest in blood
            elif "displacement feasibility" in text: core["displacement_feasible"] = False
            elif "authored weapon range" in text: core["distance_m"] = self.r.randint(2, 30)
            elif "target must be visible" in text: core["visible"] = True
            elif "concentration to dismiss" in text:
                row = self.db.execute("select id from effect where caster=? and concentration=1 limit 1", (a["actor"],)).fetchone()
                if not row or self.send(dict(op="dismiss", actor=a["actor"], effect=row[0], public=True), dm=dm) is None: return None
                continue
            elif "declare the animal's willingness" in text: core["willing"] = True
            elif "targets only its caster" in text: core["target"] = a["actor"]
            elif "'harm'" in text: core["harm"] = table["harm"]
            else: return None
            if json.dumps(a, sort_keys=True) == before: return None

    def coin(self):
        return self.db.execute("select coalesce(sum(json_extract(document,'$.copper')),0) from actor").fetchone()[0]

    def me(self, who="pc"): return c.load(self.db, who)

    def ref(self, key): return dict(id=key, version=self.db.execute("select version from head where id=?", (key,)).fetchone()[0])

    def ids(self, kind, like="%"):
        return [r[0] for r in self.db.execute("select id from head join content using(id,version) where kind=? and id like ? and id not like 'fixture%' order by id", (kind, like))]

    def canon(self, kind): return [json.loads(r[0]) for r in self.db.execute("select body from canon where kind=? order by id", (kind,))]

    def moment(self):
        """Settle whatever the engine says must come first."""
        for _ in range(20):
            row = self.db.execute("select id,kind,body from pending limit 1").fetchone()
            waiting = k.state(self.db)["waiting"]
            if row:
                body, extra = json.loads(row["body"]), {}
                if row["kind"] == "milestone":
                    x = next(m for m in self.canon("milestone") if m["id"] == body["id"])
                    fixed = x.get("effect", {})
                    extra["effect"] = dict(feature=fixed["feature"], value=fixed["value"]) if fixed.get("kind") == "feature" else dict(feature="simulated change", value="settled")
                elif row["kind"] == "deadline":
                    x = next(q for q in self.canon("quest") if q["id"] == body["id"])
                    extra["ending"] = x["deadline"]["ending"]
                elif row["kind"] == "priority": extra["order"] = sorted(body["contracts"])
                if self.send(dict(op="settle_pending", id=row["id"], guard=scope.guard(self.db), basis="Simulated ruling", **extra), dm=True) is None:
                    return self.find("STUCK", "settle_pending", f"{row['kind']}: {scrub(self.error or '')}")
                self.stats["settled " + row["kind"]] += 1
            elif waiting:
                venom = waiting.startswith(cr.VENOM_PREFIX)
                if self.send(dict(op="answer", id=waiting, choice="settle" if venom else "continue")) is None:
                    return self.find("STUCK", "answer", scrub(self.error or ""))
            else: return

    # -- setup ---------------------------------------------------------------------------------------------------------
    def activate(self, launch):
        s = scope.activation_statement(self.db, launch)["statement"]
        k.transact(self.db, dict(id=k.ACTIVATION, expected_revision=0, guard=scope.guard(self.db), actions=[dict(op="activate_campaign", edition=launch["edition"], launch=launch,
                   save_uid=k.state(self.db)["save_uid"], authorization=dict(by="player", statement=s))]), dm=True)

    def create(self, origin):
        o = c.record(self.db, dict(id=origin, version=1), {"origin"})
        kindled = self.r.random() < .75
        currents = self.r.sample(("Arcane", "Flame", "Frost", "Storm", "Stone", "Radiance", "Umbra", "Verdance"), self.r.choice((1, 2))) if kindled else []
        order = self.r.sample(("STR", "AGI", "VIT", "INT", "SPI"), 5)
        stats = dict(zip(order, (3, 2, 1, 0, -2)), CHA=-2)
        name = {f: "Simulated" for f in c.PROFILE}
        name["age"] = 30
        doc = dict(profile=name, aptitude="Kindled" if kindled else "Unkindled", affinities=currents, stats=stats, level=1, perks=[], spells=[], gear=[], relationships=[],
                   skill_ranks=dict.fromkeys([*currents, "Bladed Weapons", "Survival"], 1), origin=dict(id=origin, version=1), place=o["places"][0],
                   ancestry=dict(id="ancestry.dwarf", version=1), ancestry_choices={})
        for i, kin in enumerate(self.r.sample(o["ancestries"], len(o["ancestries"]))):   # one that needs no further choices
            doc["ancestry"] = kin
            rev = k.transact(self.db, dict(id=f"draft-{i}", expected_revision=1 + i, actions=[dict(op="edit_draft", actor="pc", changes=doc)]))["revision"]
            draft = c.draft_view(self.db, "pc")
            if draft["confirmable"]:
                pool = c.creator_choices(self.db, "pc")["background_spell_pool"]   # L-01
                if pool:
                    doc["spells"] = self.r.sample(pool, min(len(pool), draft["review"]["spell_points_available"]))
                    rev = k.transact(self.db, dict(id="draft-spells", expected_revision=rev, actions=[dict(op="edit_draft", actor="pc", changes=dict(spells=doc["spells"]))]))["revision"]
                    if not c.draft_view(self.db, "pc")["confirmable"]: raise SystemExit("starting spells refused")
                packs = people.packages(self.db)   # S10
                if packs and self.r.random() < .8:
                    rev = k.transact(self.db, dict(id="draft-gear", expected_revision=rev, actions=[dict(op="edit_draft", actor="pc", changes=dict(gear=packs[self.r.choice(sorted(packs))]["gear"]))]))["revision"]
                    if not c.draft_view(self.db, "pc")["confirmable"]: raise SystemExit("starting package refused")
                    self.stats["starting package"] = 1
                break
        else: raise SystemExit("no confirmable draft: " + draft.get("invalid", ""))
        k.transact(self.db, dict(id="confirm", expected_revision=rev, actions=[dict(op="confirm_draft", actor="pc", draft_revision=rev, confirm=True)]))

    def veteran(self):
        """A fixture edit on this disposable copy, not play: money, trained skills, many spells and a few recipes, so that one run meets much of the catalogue."""
        for name in ("INT", "SPI"):   # points that experience has earned
            while c.derived(self.db, self.me())["attribute_points"] > 0 and self.me()["stats"][name] < 7: self.send(dict(op="raise_attribute", actor="pc", attribute=name, points=1))
        me = self.me()
        me["copper"] += 500000
        if me["aptitude"] == "Kindled":
            able = [x for x in self.spellbook() if c.record(self.db, self.ref(x), {"spell"})["int_gate"] <= me["stats"]["INT"]]
            me["spells"] = [self.ref(x) for x in sorted(self.r.sample(able, 30))]
            me["mastery"] = {x["id"]: self.r.choice((0, 72000, 216000)) for x in me["spells"]}
        for name in self.r.sample(sorted(c.SKILLS), 12) + ["Enchanting"]: me["skills"].setdefault(name, {"allocated": 0, "earned_units": 0})["earned_units"] = self.r.choice((0, 100, 400)) * 3600
        if not me["spells"]: me.pop("mastery", None)
        e.save(self.db, "pc", me)
        self.db.commit() if self.db.in_transaction else None
        self.audit()
        self.stats["veteran"] = 1

    def other_material(self, key):
        """S8-01: now and then an item of another lawful material."""
        if self.r.random() > .3: return {}
        usual = k.lookup(self.db, key)["data"].get("profile", {}).get("default_material_id")
        family = lambda m: eq.family(k.lookup(self.db, m)["data"]["profile"])
        if not usual or not family(usual): return {}
        ref = self.ref(self.r.choice([m for m in self.ids("material", "material.%") if m != usual and family(m) == family(usual)]))
        try: eq.substitution(self.db, self.ref(key), ref)
        except ValueError: return {}
        self.stats["other materials"] += 1
        return dict(material=ref)

    def arm(self):
        who = self.trader()
        if not who: return
        for key, spot in ((self.r.choice(("weapon.longsword", "weapon.dagger", "weapon.mace", "weapon.battleaxe")), "right"), (self.r.choice(("armor.leather", "armor.chainmail", "armor.brigandine", "armor.gambeson")), "torso"), (self.r.choice(("shield.round", "shield.buckler")), "left")):
            if not self.known(key): continue
            lot = key.replace(".", "-")
            if not self.send(dict(op="npc_stock", actor=who, lines=[dict(entry=self.ref(key), lot=lot, count=1, **self.other_material(key))], retail=100, basis="Simulated"), dm=True): continue
            offer = next((o for o in views.view(self.db, dict(view="market", viewer="pc"))["data"]["offers"] if o["lot"] == lot), None)
            if offer: self.deal(dict(buyer="pc", seller=who, lines=[dict(lot=lot, new_lot="my-" + lot, count=1, offer=offer["offer"])]))
            self.send(dict(op="move_item", actor="pc", lot="my-" + lot, count=1, location="both" if "bow" in key else spot, public=True))

    # -- activities ----------------------------------------------------------------------------------------------------
    def check(self):
        me = self.me()
        skill = self.r.choice(sorted(c.SKILLS))
        self.send(dict(op="character_check", actor="pc", attribute=self.r.choice(c.ATTRIBUTES), skill=skill, modifier=self.r.randint(-2, 2), dc=self.r.randint(5, 25),
                       stakes="Simulated stakes", public=self.r.random() < .8))
        if self.r.random() < .5:
            self.send(dict(op="award_skill", actor="pc", skill=skill, difficulty=self.r.choice(("routine", "challenging", "difficult", "exceptional")), source=f"s{self.n}", reason="Simulated"))
        if self.r.random() < .3: self.send(dict(op="award_xp", actor="pc", amount=self.r.choice((25, 100, 400, 1500)), source=f"x{self.n}", reason="Simulated"))
        self.grow()

    def grow(self):
        d = c.derived(self.db, self.me())
        if self.me()["resources"]["hp"] <= 0: return
        if d["attribute_points"] > 0:
            room = [n for n, v in self.me()["stats"].items() if v < 7]
            if room: self.send(dict(op="raise_attribute", actor="pc", attribute=self.r.choice(room), points=1))
        if d["perk_points"] > 0 and self.me()["resources"]["hp"] > 0:
            for key in self.r.sample(self.ids("perk", "perk.%"), 6):
                if self.send(dict(op="buy_perk", actor="pc", entry=self.ref(key))): break
        elif self.r.random() < .05:
            q = dict(mode="perks")
            plan = c.respec_plan(self.db, self.me(), q, "pc")
            self.send(dict(op="respec", actor="pc", plan=q, accept_price_c=plan["price_c"]))

    def travel(self):
        place = self.me()["place"]["id"]
        ways = [x for x in self.canon("route") if x["origin"] == place or (x["destination"] == place and x.get("direction") == "both")]
        if not ways: return
        x = self.r.choice(ways)
        self.send(dict(op="discover", viewer="pc", id=x["id"], degree="surveyed", basis="Simulated map"), dm=True)
        self.send(dict(op="travel", actor="pc", route=x["id"], mode=self.r.choice(x["modes"]), pace=self.r.choice(("standard", "standard", "forced", "cautious")) if self.r.random() < .3 else "standard",
                       **({"vessel_km_day": 100} if self.r.random() < .3 else {})), dm=True)
        for _ in range(60):
            self.moment()
            j = self.db.execute("select s.generation,s.status from journey join journey_state s using(actor) where actor='pc'").fetchone()
            if not j: break
            if j["status"] == "moving":
                if self.send(dict(op="advance", seconds=86400)) is None and self.r.random() < .5: break
            elif self.send(dict(op="resume_travel", actor="pc", generation=j["generation"], basis="Simulated"), dm=True) is None: break
        else: self.find("STUCK", "travel", "a journey did not end in 60 steps")
        self.stats["journeys"] += 1

    def downtime(self):
        me, kind = self.me(), self.r.choice(("rest", "rest", "activity", "train", "study", "practice", "advance", "meditate"))
        if kind == "rest": self.rest()
        elif kind == "activity": self.send(dict(op="activity", actor="pc", seconds=self.r.choice((1, 600, 7200)), safe=True, public=True))
        elif kind == "advance": self.send(dict(op="advance", seconds=self.r.choice((0, 1, 3600, 86400, 6 * 86400))))
        elif kind == "meditate": self.send(dict(op="meditate", actor="pc", public=True))
        elif kind == "train": self.send(dict(op="train", actor="pc", skill=self.r.choice(sorted(c.SKILLS)), source=f"t{self.n}", reason="Simulated", method=self.r.choice(sorted(c.TRAINING)), seconds=28800))
        elif kind == "practice" and me["spells"]: self.send(dict(op="practice_spell", actor="pc", spell=self.r.choice(me["spells"]), source=f"p{self.n}", reason="Simulated", seconds=28800, public=True))
        elif kind == "study" and me["aptitude"] == "Kindled": self.learn()

    def learn(self):
        me = self.me()
        known = {x["id"] for x in me["spells"]}
        options = [x for x in self.spellbook() if x not in known]
        for key in self.r.sample(options, min(6, len(options))):
            for _ in range(4):
                if self.send(dict(op="study_spell", actor="pc", spell=self.ref(key), method=self.r.choice(("independent", "qualified", "master")), seconds=400000, source="Simulated teacher", public=True)) is None: break
                self.moment()
                if any(x["id"] == key for x in self.me()["spells"]):
                    self.stats["spells learned"] += 1
                    return

    def spellbook(self):
        if not hasattr(self, "all_spells"): self.all_spells = self.ids("spell")
        return self.all_spells

    def rest(self):
        a = dict(op="rest", actor="pc", seconds=28800, safe=True, release_concentration=True)
        if self.send(a) is None and "injury-limited" in (self.error or ""): self.send(dict(a, injury_recovery_limit=self.r.choice((2, 5, 20))), dm=True)
        self.moment()

    def spec(self, ref, **kw):
        prog = cm.spell_program(ref, c.record(self.db, ref, {"spell"}))
        if not prog: return None, None
        return prog, dict(spell=ref, distance_m=0, requirements=prog["requirements"], vitality=self.r.random() < .1, **kw)

    def cast(self, target="pc", hostile=None):
        me = self.me()
        if not me["spells"]: return
        ref = self.r.choice(me["spells"])
        prog, spec = self.spec(ref)
        if not prog: return self.find("NO PROGRAM", "cast", ref["id"])
        op = prog["effect"].get("op")
        other = hostile or target
        key = ref["id"]
        tries = []
        if key in w.WORKS:
            place = dict(at="the simulated spot")
            tries = [dict(scene=x) for x in ({}, place, dict(targets=[dict(target="pc", willing=True)]), dict(place, targets=[dict(target="pc", willing=True)]),
                     dict(place, exposed=[dict(target=other, basis="Simulated")]), dict(targets=[dict(target=other, willing=False)]))]
        elif "area" in prog: tries = [dict(shape=prog["area"]["shapes"][0], exposed=[dict(target=other, basis="Simulated", harm=HARM)])]
        elif "group" in prog: tries = [dict(targets=[dict(target=target)]), dict(targets=[dict(target=target, distance_m=0)])]
        else:
            push = {"displacement_feasible": False} if (prog.get("rider") or {}).get("kind") in ("push", "pull") else {}
            tries = [dict(target=other, harm=HARM, **push), dict(target=other, **push), dict(target=target), dict(target=target, willing=True), dict(target=other, binary="threshold")]
        said = []
        for extra in tries:
            body = {**spec, **extra}
            if "ritual" in prog and self.db.execute("select active from encounter_guard").fetchone()[0]: return
            if "ritual" in prog:
                got = self.fit(dict(op="ritual", actor="pc", step="begin", cast=body, attested=prog["ritual"].get("attested"), seconds=prog["ritual"]["seconds"], public=True), other)
                self.moment()
                if got and self.me().get("ritual"):
                    self.send(dict(op="ritual", actor="pc", step="continue", public=True, seconds=prog["ritual"]["seconds"]), dm=True)
                    self.moment()
                    if self.me().get("ritual"): self.send(dict(op="ritual", actor="pc", step="cancel", reason="Simulated", public=True), dm=True)
            else: got = self.fit(dict(op="cast", actor="pc", public=True, **body), other)
            if got:
                self.stats["casts"] += 1
                self.used = getattr(self, "used", set()) | {key}
                return got
            said.append(self.error or "")
            if any(x in (self.error or "") for x in ("mana", "resources", "authorized payment", "action", "turn")): return
        self.unreached = getattr(self, "unreached", Counter())
        said = [x for x in said if "unexpected fields" not in x] or said   # what the engine asked for, not our wrong guesses
        self.unreached[f"{key}: {scrub(said[0])}"] += 1

    def magic(self):
        self.cast()
        if self.r.random() < .3:
            rows = self.db.execute("select id from effect where instr(id,':')=0").fetchall()
            if rows: self.send(dict(op="dismiss", actor="pc", effect=self.r.choice(rows)[0], public=True))

    def shop(self):
        who = self.trader()
        if not who: return
        if self.db.execute("select count(*) from offer where merchant=? and side='ask'", (who,)).fetchone()[0] < 6:
            kind = self.r.choice(("weapon", "armor", "equipment", "consumable", "material", "shield", "focus"))
            key = self.r.choice(self.ids(kind))
            rec = k.lookup(self.db, key)
            unit = dict(count=self.r.randint(1, 5))
            self.send(dict(op="npc_stock", actor=who, lines=[dict(entry=self.ref(key), lot=f"l{self.n}", **unit)], retail=self.r.randint(100, 120), basis="Simulated"), dm=True)
        try: offers = views.view(self.db, dict(view="market", viewer="pc"))["data"]["offers"]
        except Exception as exc: return self.find("VIEW", "market", f"{type(exc).__name__} {exc}")
        if not offers: return
        o = self.r.choice(offers)
        terms = dict(buyer="pc", seller=o["seller"], lines=[dict(lot=o["lot"], new_lot=f"b{self.n}", count=1, offer=o["offer"])])
        self.deal(terms)
        mine = [g for g in self.me()["gear"] if eq.where(g) == "carried" and k.lookup(self.db, **g["entry"])["data"].get("price_c")]
        if mine and self.r.random() < .5:
            g = self.r.choice(mine)
            key = f"bid{self.n}"
            if self.send(dict(op="open_offer", id=key, merchant=who, entry=g["entry"], quality=g.get("quality", "standard"), side="bid", channel="merchant", availability=100, conditions=100,
                              modifier=self.r.randint(50, 75), limit=dict(count=1), reason="Simulated"), dm=True):
                self.deal(dict(buyer=who, seller="pc", lines=[dict(lot=eq.identity(g), new_lot=f"n{self.n}", count=1, offer=key)]))

    def deal(self, terms):
        try: quote = commerce.market_quote(self.db, dict(actor="pc", **terms))
        except ValueError as exc: self.refusals["quote: " + scrub(str(exc))] += 1; return
        except Exception as exc: return self.find("RAW ERROR", "market-quote", f"{type(exc).__name__} {exc} @ {spot(traceback.extract_tb(exc.__traceback__))}")
        worth = self.coin()
        if self.send(dict(op="trade", actor="pc", accepted_copper=quote["settled_copper"], public=True, **terms)):
            self.stats["trades"] += 1
            if self.coin() != worth: self.find("MONEY", "trade", "a trade between two purses must conserve coin")

    def trader(self):
        place = self.me()["place"]
        for (i, d) in self.db.execute("select id,document from actor where json_type(document,'$.npc') is not null").fetchall():
            if json.loads(d)["place"] == place: return i
        people = [x for x in self.canon("npc") if not self.db.execute("select 1 from persona where id=? and sheet is not null", (x["id"],)).fetchone()]
        if not people: return None
        x = self.r.choice(people)
        return x["id"] if self.send(dict(op="npc_sheet", npc=dict(id=x["id"], version=x["version"]), place=place, copper=self.r.choice((0, 500, 50000)), basis="Simulated"), dm=True) else None

    def craft(self):
        who = self.trader()
        if not who: return
        if len(self.me()["gear"]) > 60: return self.tidy()
        key = self.r.choice(self.ids("recipe", self.r.choice(("recipe.%", "alchemy.%", "binding.%", "binding.%"))) or self.ids("recipe"))
        recipe = professions.recipe(self.db, self.ref(key))
        kind = recipe["facility"]
        other = self.other_material(recipe["outputs"][0]["entry"]["id"]) if key.startswith("recipe.") else {}
        if other: recipe = professions.remade(self.db, recipe, other["material"])
        lines = [dict(line, lot=f"i{self.n}-{i}") for i, line in enumerate(recipe["inputs"])]
        if not self.send(dict(op="npc_stock", actor=who, lines=lines, retail=100, basis="Simulated"), dm=True): return
        offers = {o["lot"]: o for o in views.view(self.db, dict(view="market", viewer="pc"))["data"]["offers"] if o["seller"] == who}
        for i, line in enumerate(lines):
            if line["lot"] in offers:
                part = {x: line[x] for x in ("count", "micros") if x in line}
                self.deal(dict(buyer="pc", seller=who, lines=[dict(lot=line["lot"], new_lot=f"in{self.n}", offer=offers[line["lot"]]["offer"], **part)]))
        site, permit, project = f"w{self.n}", f"g{self.n}", f"j{self.n}"
        self.send(dict(op="introduce_facility", id=site, type=self.ref(kind) if self.known(kind) else dict(id=kind, version=1), place=self.me()["place"], operator=who, grade="basic", batch_limit=2, slots=1, operational=True), dm=True)
        self.send(dict(op="grant_facility", id=permit, facility=site, principal="pc", grantor=who, begins=k.state(self.db)["seconds"]), dm=True)
        self.send(dict(op="learn_recipe", actor="pc", recipe=self.ref(key), source="Simulated", public=True))
        vessel = {}
        if key.startswith("binding."):
            form = getattr(en.WORKS.get(key[8:]), "get", lambda *_: None)("form")
            item = VESSELS.get(form) or self.r.choice(("weapon.longsword", "armor.leather", "shield.round", "focus.arcane_lens_sphere", "item.travel_cloak"))
            lot = f"v{self.n}"
            if self.known(item) and self.send(dict(op="npc_stock", actor=who, lines=[dict(entry=self.ref(item), lot=lot, count=1, quality="masterwork")], retail=100, basis="Simulated"), dm=True):
                offer = next((o for o in views.view(self.db, dict(view="market", viewer="pc"))["data"]["offers"] if o["lot"] == lot), None)
                if offer: self.deal(dict(buyer="pc", seller=who, lines=[dict(lot=lot, new_lot=lot + "-mine", count=1, offer=offer["offer"])]))
            vessel = dict(vessel=lot + "-mine")
        begun = self.fit(dict(op="start_project", actor="pc", project=project, recipe=self.ref(key), quality=self.r.choice(("poor", "standard", "fine", "superior", "masterwork")), batch=1, public=True,
                               station=dict(kind="fixed", id=site, type=dict(id=kind, version=1), grant=permit), **vessel, **other), "pc", dm=False)
        if not begun: return
        for _ in range(24):
            row = self.me()["projects"].get(project)
            if not row or row["status"] in ("done", "failed", "complete", "finished"): break
            if row["status"] == "choice": self.send(dict(op="resolve_project", actor="pc", project=project, choice=self.r.choice(("rework", "abandon", "accept", "extend")), public=True))
            elif row["worked"] < row["required"]:
                self.send(dict(op="work_project", actor="pc", project=project, seconds=min(28800, row["required"] - row["worked"]), public=True))
                self.moment()
            else: self.send(dict(op="finish_project", actor="pc", project=project, public=True))
        self.stats["projects"] += 1

    def known(self, key): return bool(self.db.execute("select 1 from head where id=?", (key,)).fetchone())

    def tidy(self):
        for g in self.me()["gear"][:25]:
            if eq.where(g) == "carried":
                part = {x: g[x] for x in ("count", "micros") if x in g}
                self.send(dict(op="move_item", actor="pc", lot=eq.identity(g), location="ground/" + self.me()["place"]["id"], public=True, **({"count": 0} | part)))

    def use(self):
        items = [g for g in self.me()["gear"] if k.lookup(self.db, **g["entry"])["kind"] == "consumable"]
        if items:
            g = self.r.choice(items)
            if not self.send(dict(op="use_item", actor="pc", lot=eq.identity(g), public=True, safe=True)):
                self.send(dict(op="use_item", actor="pc", lot=eq.identity(g), public=True, safe=True, scene=dict(basis="Simulated", confirmed=[], at="here", distance_m=1)), dm=True)
        for g in self.me()["gear"]:
            for ref in g.get("enchants", []):
                name = ref["id"].split(".", 1)[1]
                if name in en.WORKS:
                    self.fit(dict(op="use_binding", actor="pc", lot=eq.identity(g), binding=ref, reason="Simulated", public=True, scene=dict(confirmed=list(en.WORKS[name].get("needs", [])))), "pc")
                else: self.send(dict(op="activate_binding", actor="pc", lot=eq.identity(g), binding=ref, public=True))
                self.stats["enchanted items used"] += self.error is None
                self.moment()
        gear = [g for g in self.me()["gear"] if eq.where(g) == "carried" and k.lookup(self.db, **g["entry"])["kind"] in ("weapon", "shield", "armor", "focus")]
        if gear:
            g = self.r.choice(gear)
            self.send(dict(op="move_item", actor="pc", lot=eq.identity(g), count=1, location=self.r.choice(("right", "left", "both", "torso")), public=True, **({"new_lot": f"m{self.n}"} if g.get("count", 1) > 1 else {})))

    def social(self):
        people = self.canon("npc")
        if not people: return
        x = self.r.choice(people)
        self.send(dict(op="introduce", id=x["id"]), dm=True)
        self.send(dict(op="attend", id=x["id"], place=self.me()["place"]["id"], basis="Simulated"), dm=True)
        self.send(dict(op="social_request", actor="pc", target=x["id"], feasibility="negotiable", reason="Simulated favour", public=True,
                       check=dict(skill="Persuasion", dc=self.r.randint(8, 18), modifier=0, stakes="Simulated")), dm=True)
        self.send(dict(op="social_observation", viewer="pc", id=f"o{self.n}", kind="relationship", display="warming", observed="A simulated smile"), dm=True)
        self.send(dict(op="reputation", subject="hero", kind="professional", scope="simulated-guild", standing="known", fame=self.r.choice(sorted(__import__("engine.social", fromlist=["FAME"]).FAME)), basis="Simulated"), dm=True)

    def quest(self):
        rows = self.db.execute("select id,status from arc order by id").fetchall()
        rows = [x for x in rows if x["status"] != "resolved" or self.r.random() < .02]
        if not rows: return
        row = self.r.choice(rows)
        x = next(q for q in self.canon("quest") if q["id"] == row["id"])
        step = {"dormant": dict(transition="discover"), "discovered": dict(transition="accept", participates=True)}.get(row["status"])
        if not step:
            step = dict(transition="develop", stage=self.r.choice(x["developments"])["id"]) if x["developments"] and self.r.random() < .7 else dict(transition="resolve", ending=self.r.choice(x["endings"])["id"])
        self.send(dict(op="story", id=x["id"], basis="Simulated", **step), dm=True)
        self.send(dict(op="award_coin", actor="pc", copper=self.r.randint(50, 6000), source=f"reward.{self.n}", basis="Simulated"), dm=True)
        self.send(dict(op="journal_entry", viewer="pc", id=x["id"], observed="Simulated note", basis="Simulated"), dm=True)
        self.moment()

    def fight(self):
        for _ in range(3): self.rest()
        if self.me()["resources"]["hp"] <= 0: return
        self.before = sqlite3.connect(":memory:")
        self.db.backup(self.before)
        level = c.derived(self.db, self.me())["level"]
        pool = [key for key in self.ids("creature")]
        limit = 10 + 30 * level
        folk = [x for x in pool if people.key_of(self.ref(x))]
        if folk and self.r.random() < .5: pool = folk
        pool = [x for x in pool if cr.source(self.db, self.ref(x))["reward_xp_reference"] <= limit] or pool[:3]
        foes = []
        for _ in range(self.r.choice((1, 1, 1, 1, 2, 3))):
            name = f"x{self.n}"
            if self.send(dict(op="spawn_creature", actor=name, creature=self.ref(self.r.choice(pool)), place=self.me()["place"], name="Simulated beast"), dm=True): foes.append(name)
        self.friend = None
        if folk and self.r.random() < .4:   # an ally for this fight
            name = f"x{self.n}"
            if self.send(dict(op="spawn_creature", actor=name, creature=self.ref(self.r.choice(folk)), place=self.me()["place"], name="Simulated ally"), dm=True): self.friend = name
        side = ["pc"] + [self.friend] * bool(self.friend)
        if not foes or not self.send(dict(op="start_battle", actors=[*side, *foes], public=True)): return
        self.stats["fights"] += 1
        self.stats["fights beside an ally"] += bool(self.friend)
        for _ in range(60):
            self.moment()
            if not self.db.execute("select 1 from battle").fetchone(): break
            who = self.db.execute("select actor from combatant where position=(select turn from battle)").fetchone()[0]
            up = [x for x in foes if self.able(x)]
            if not up or not self.able("pc"): break
            if not self.db.execute("select boundary_pending from battle").fetchone()[0]:
                if who == "pc": self.my_turn(self.r.choice(up))
                elif self.able(who): self.beast_turn(who, self.r.choice(up) if who == self.friend else self.r.choice([x for x in side if self.able(x)]))
            if self.send(dict(op="end_turn", actor=who, public=True)) is None: self.wild or self.find("STUCK", "end_turn", scrub(self.error or ""))
        row = self.db.execute("select actor from combatant where position=(select turn from battle)").fetchone()
        if row and self.send(dict(op="end_battle", actor=row[0], public=True, resolution="victory" if self.able("pc") else "withdrawal", reason="Simulated"), dm=True) is None:
            self.wild or self.find("STUCK", "end_battle", scrub(self.error or ""))
        for x in foes:
            if not self.me(x)["resources"]["hp"]:
                src = cr.source(self.db, self.me(x)["creature"]["entry"])
                self.send(dict(op="creature_reward", actor="pc", creature=x, amount=src["reward_xp_reference"], resolution="defeated", challenge="Simulated", basis="Simulated"), dm=True)
                if self.me(x).get("life") != "dead":
                    self.send(dict(op="decisive", actor="pc", target=x, defenseless=True, feasible=True, unprotected=True, uncertainty=False, reason="Simulated", outcome="dead", public=True), dm=True)
                self.harvest(x, src)
                self.loot(x)
        self.recover()

    def able(self, who):
        a = self.me(who)
        return a["resources"]["hp"] > 0 and a.get("life", "alive") == "alive"

    def my_turn(self, target):
        if self.r.random() < .5: self.send(dict(op="move", actor="pc", meters=self.r.randint(1, 10), public=True))
        me = self.me()
        if me["spells"] and self.r.random() < .5 and self.cast("pc", target): return
        held = [g for g in me["gear"] if eq.where(g) in ("right", "left", "both") and k.lookup(self.db, **g["entry"])["kind"] == "weapon"]
        weapon, skill = None, "Unarmed"
        if held:
            weapon = held[0]["entry"]
            skill = SKILL.get(k.lookup(self.db, **weapon)["data"]["profile"]["skill"], "Unarmed")
        a = dict(op="attack", actor="pc", target=target, reason="Simulated", weapon=weapon, skill=skill, attribute="AGI" if skill == "Archery" else "STR", modifier=0, advantage=False,
                 disadvantage=False, harm=self.harm(target), public=True)
        roll = self.r.random()
        if roll < .1: a["maneuver"] = self.r.choice(("power", "precise", "called", "cleave", "aggressive"))
        elif roll < .2:
            return self.send(dict(op="maneuver", name="shield_wall", actor="pc", allies=[self.friend] * bool(self.friend and any(k.lookup(self.db, **g["entry"])["kind"] == "shield" for g in self.me(self.friend)["gear"])), adjacent=True, public=True)) if self.r.random() < .2 else self.send(dict(op="maneuver", name=self.r.choice(("shove", "grapple", "disarm")), actor="pc", target=target, public=True, outcome=self.r.choice(("prone", "displaced", "restrained", "disarmed", "2 m")),
                                  opposition=dict(attribute="STR", skill="Athletics")), dm=True)
        self.fit(a, target)

    def harm(self, target):
        row = self.me(target).get("creature")
        return HARM if not row or cr.source(self.db, row["entry"])["living"] else dict(HARM, wound="structural")

    def beast_turn(self, who, target="pc"):
        src = cr.source(self.db, self.me(who)["creature"]["entry"])
        if people.key_of(self.me(who)["creature"]["entry"]):
            self.stats["turns by people"] += 1
            if self.me(who)["spells"] and self.r.random() < .7 and self.person_casts(who, target): return
            arms = [x for x in people.strikes(self.db, self.me(who)) if x["location"] in ("right", "left", "both")]
            if arms:
                x = arms[0]
                self.fit(dict(op="attack", actor=who, target=target, reason="Simulated", weapon=x["weapon"], skill=x["skill"], attribute=x["attribute"], modifier=0, advantage=False,
                              disadvantage=False, harm=self.harm(target), public=True), target)
                empty = next((g for g in self.me(who)["gear"] if g.get("unloaded")), None)
                if empty: self.send(dict(op="reload", actor=who, weapon_lot=eq.identity(empty), public=True))
                return
        a = src["attack"]
        view = cr.dm_view(self.db, who)
        names = [x.get("ability") or x.get("name") for x in view.get("abilities", [])] if isinstance(view.get("abilities"), list) else list(view.get("abilities", {}))
        if names and self.r.random() < .4:
            name = self.r.choice(names)
            if self.fit(dict(op="creature_ability", actor=who, ability=name, reason="Simulated", public=True), target) is not None:
                self.stats["creature abilities"] += 1
                return
            if "use creature_ability" in (self.error or ""): return
        self.fit(dict(op="attack", actor=who, target=target, reason="Simulated", weapon=None, skill=a["skill"], attribute=a["attribute"], modifier=0, advantage=False, disadvantage=False, harm=self.harm(target), public=True), target)

    def person_casts(self, who, target):
        ref = self.r.choice(self.me(who)["spells"])
        prog, spec = self.spec(ref)
        area = dict(shape=prog["area"]["shapes"][0], exposed=[dict(target=target, basis="Simulated", harm=self.harm(target))]) if "area" in prog else None
        for extra in ([area] if area else [dict(target=target, harm=self.harm(target)), dict(target=target), dict(target=who)]):
            if self.fit(dict(op="cast", actor=who, public=True, **{**spec, "vitality": False, **extra}), target):
                self.stats["casts by people"] += 1
                return True

    def loot(self, x):
        body = self.me(x)
        if not people.key_of(body["creature"]["entry"]): return
        lots = [dict(lot=eq.identity(g), new_lot=f"l{self.n}-{i}", count=g["count"]) for i, g in enumerate(body["gear"]) if self.r.random() < .3]
        if self.send(dict(op="loot", actor="pc", target=x, lots=lots, copper=body["copper"], basis="Simulated"), dm=True) and lots: self.stats["looted"] += 1

    def harvest(self, x, src):
        if not src["harvest_candidates"] or self.r.random() < .4: return
        h = self.r.choice(src["harvest_candidates"])
        for amount in (dict(count=1), dict(count=0, micros=100000)):
            if self.send(dict(op="harvest", actor="pc", creature=x, material=dict(id=h["material_id"], version=1), quantity=amount, check=dict(attribute="INT", skill="Survival", dc=12), tools=[],
                              feasibility="Simulated", risk="Simulated", seconds=1800, safe=True, basis="Simulated"), dm=True):
                self.stats["harvests"] += 1
                return self.moment()

    def recover(self):
        """Nobody dies for good here: a dying or dead character is stabilised by a DM ruling, or replaced by a fresh copy of the save."""
        self.moment()
        me = self.me()
        if me.get("life") == "dying":
            for _ in range(5):
                self.send(dict(op="advance", seconds=6)); self.moment()
                if self.me().get("life") != "dying": break
        if self.me().get("life") == "dead":
            self.stats["deaths"] += 1
            raise Dead
        for _ in range(4):
            if self.me()["resources"]["hp"] > 0: break
            self.rest()

    def tidy_scene(self):
        """A lawful broken request can leave a battle or an encounter open; the DM closes it."""
        row = self.db.execute("select actor from combatant where position=(select turn from battle)").fetchone()
        if row: self.send(dict(op="end_battle", actor=row[0], public=True, resolution="truce", reason="Simulated"), dm=True)
        if self.db.execute("select active from encounter_guard").fetchone()[0]: self.send(dict(op="encounter", actor="pc", active=False), dm=True)
        if self.me().get("life") in ("dying", "dead") or self.me()["resources"]["hp"] <= 0: self.recover()

    # -- whole-save checks ---------------------------------------------------------------------------------------------
    def look(self):
        for name in VIEWS:
            try: views.view(self.db, dict(view=name, viewer="pc"))
            except Exception as exc: self.find("VIEW", name, f"{type(exc).__name__} {scrub(str(exc))} @ {spot(traceback.extract_tb(exc.__traceback__))}")

    def audit(self):
        try: portable.validate(self.db)
        except Exception as exc:
            self.find("INVALID SAVE", self.where, f"{type(exc).__name__} {scrub(str(exc))} @ {spot(traceback.extract_tb(exc.__traceback__))}")
            self.broken = dict(request=self.last, folder=str(self.dir))
            raise Broken

    def transfer(self):
        self.moves = getattr(self, "moves", 0) + 1
        path = self.dir / f"save-{self.moves}.zip"
        start = time.perf_counter()
        receipt = portable.export(self.db, path)
        middle = time.perf_counter()
        portable.verified_restore(path, self.dir / f"back-{self.moves}", receipt["sha256"])
        done = time.perf_counter()
        again = k.connect(self.dir / f"back-{self.moves}/state.sqlite")
        if digest(again) != digest(self.db): self.find("TRANSFER", "restore", "the restored save differs")
        self.db.close()
        self.db = again
        self.transfers = getattr(self, "transfers", []) + [dict(turn=self.n, bytes=path.stat().st_size, export_ms=round((middle - start) * 1000), restore_ms=round((done - middle) * 1000))]
        if self.last:   # the last receipt still answers after the move
            out = host.turn(self.db, self.last, self.dice)
            if not out.get("retry"): self.find("RETRY", "restore", "the restored save must know the last request")

    def play(self, seconds, wild=0.0):
        self.wild = wild
        acts = dict(check=6, travel=3, downtime=6, magic=8, shop=5, craft=3, use=4, social=2, quest=3, fight=6)
        start, steps = time.time(), 0
        while time.time() - start < seconds:
            self.where = self.r.choices(list(acts), acts.values())[0]
            steps += 1
            try:
                if steps % 10 == 1 and self.able("pc") and not self.db.execute("select 1 from battle").fetchone():
                    self.before = sqlite3.connect(":memory:")
                    self.db.backup(self.before)
                wild, self.wild = self.wild, 0.0
                try: self.tidy_scene()
                finally: self.wild = wild
                if self.db.execute("select 1 from battle").fetchone(): self.find("STUCK", "battle", scrub(self.error or ""))
                getattr(self, self.where)()
                self.moment()
                if steps % 5 == 0: self.look()
                if steps % 8 == 0: self.audit()
                if steps % 60 == 0: self.transfer()
            except Dead:   # the story ends there; this simulation goes on from just before the fight
                if self.db.in_transaction: self.db.rollback()
                if hasattr(self, "before"): self.before.backup(self.db)
                self.last = None
            except Broken: break
        self.stats["scenes"] = steps
        if not any(x.startswith("INVALID") for x in self.findings):
            try: self.audit(); self.transfer()
            except Broken: pass
        return self.report()

    def report(self):
        ms = sorted(self.ms)
        me = self.me()
        d = c.derived(self.db, me)
        return dict(turns=self.n, days=round(k.state(self.db)["seconds"] / 86400, 1), level=d["level"], spells=len(me["spells"]), perks=len(me["perks"]), committed=sum(self.ops.values()), refused=sum(self.refusals.values()),
                    ops=dict(self.ops.most_common()), stats=dict(self.stats), spells_used=sorted(getattr(self, "used", ())), findings=self.findings, transfers=getattr(self, "transfers", []),
                    ms=dict(median=round(ms[len(ms) // 2], 1), p95=round(ms[int(len(ms) * .95)], 1), max=round(ms[-1], 1)), unreached=dict(getattr(self, "unreached", {})), refusals=dict(self.refusals.most_common(60)))


def inside(x):
    """Every object within a request."""
    if isinstance(x, dict): yield x
    for y in x.values() if isinstance(x, dict) else x if isinstance(x, list) else (): yield from inside(y)


class Dead(Exception): pass


class Broken(Exception): pass


def spot(tb):
    """The innermost engine line."""
    rows = [x for x in tb if "/engine/" in x.filename and not x.filename.endswith("resolution.py")]
    return " < ".join(f"{Path(x.filename).name}:{x.lineno}" for x in rows[:-4:-1]) if rows else "outside engine"


def scrub(text):
    """Engine message without any identifier of the world."""
    import re
    return re.sub(r"\b(npc|place|route|quest|milestone|faction|region|origin)\.[\w.-]+", r"\1.*", text)[:220]


def synthetic():
    """The beta tests' small staged world, returned as (staged save, launch request)."""
    import test_beta_activation

    class Stage(test_beta_activation.Activation):
        def runTest(self): pass
    t = Stage()
    t.setUp()
    return t, t.path, t.launch


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out"); p.add_argument("--seed", type=int, default=1); p.add_argument("--seconds", type=float, default=60)
    p.add_argument("--wild", type=float, default=0); p.add_argument("--each", type=int, default=0); p.add_argument("--world"); p.add_argument("--launch"); p.add_argument("--origin")
    a = p.parse_args()
    keep = None
    if a.world: path, launch = a.world, json.loads(Path(a.launch).read_text())
    else: keep, path, launch = synthetic()
    campaign = Campaign(path, launch, a.origin or launch["origins"][a.seed % len(launch["origins"])]["id"], a.seed, a.each)
    report = campaign.play(a.seconds, a.wild)
    if not hasattr(campaign, "broken"): shutil.rmtree(campaign.dir)   # its own temporary folder; a broken save is kept to be looked at
    if hasattr(campaign, "broken") and not a.world: print(json.dumps(campaign.broken))
    Path(a.out).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
