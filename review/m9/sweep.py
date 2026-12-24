"""M9 sweep: every spell at every mastery, every creature ability and every consumable, used once by a weak and once by a strong character.

    python3.12 -B review/m9/sweep.py OUT.json [--part 0 --parts 4]

The random campaigns meet extreme attributes only by chance. Here a level 30 character has the lowest or the highest legal Spirit, Vitality and
Charisma, and the whole save is validated after every use, and again after eight hours. Requests are corrected from the engine's own refusals
(campaign.Campaign.fit), so `unreached` lists what that simple host could not phrase, with the last refusal: a limit of this script unless it says
otherwise. Synthetic world only."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

import campaign as sim
from engine import catalogue_map as cm, characters as c, creatures as cr, encounter as e, equipment as eq, kernel as k, quantities as q, workings as w


class Sweep(sim.Campaign):
    def ready(self, low):
        me = self.me()
        me["copper"] = 10 ** 6
        me["aptitude"], me["affinities"] = "Kindled", ["Arcane"]
        me["stats"] = dict(STR=2, AGI=2, INT=7, **dict.fromkeys(("SPI", "VIT", "CHA"), -3 if low else 5))
        me["xp"] = 300000
        me["bonus_points"], me["perks"] = 0, []
        self.keep(me)
        self.send(dict(op="spawn_creature", actor="wolf", creature=self.ref("creature.wolf"), place=me["place"], name="Simulated wolf"), dm=True)
        self.audit()
        self.base = sqlite3.connect(":memory:")
        self.db.backup(self.base)

    def keep(self, me, who="pc", full=True):
        if full: me["resources"].update({n: v for n, v in c.derived(self.db, me)["maxima"].items()})
        me["carried_g"] = eq.mass(self.db, me)
        e.save(self.db, who, me)
        if self.db.in_transaction: self.db.commit()

    def fresh(self):
        if self.db.in_transaction: self.db.rollback()
        self.base.backup(self.db)

    def after(self, name):
        self.where = name
        for step in (lambda: None, lambda: self.send(dict(op="advance", seconds=28800))):
            step(); self.moment()
            try: self.audit()
            except sim.Broken: return
        for v in ("sheet", "spellbook", "inventory"):
            try: sim.views.view(self.db, dict(view=v, viewer="pc"))
            except Exception as exc: self.find("VIEW", v, f"{name} {type(exc).__name__} {exc}")

    def one_spell(self, key, units):
        self.fresh()
        me = self.me()
        me["spells"], me["mastery"] = [self.ref(key)], {key: units}
        self.keep(me)
        self.unreached = sim.Counter()
        done = 0
        for foe in ("wolf", "pc"):
            if self.cast("pc", foe) or self.cast("wolf", foe): done = 1; break
        if done: self.after(f"{key} at {units // 3600}")
        return done, next(iter(self.unreached), self.error or "")

    def one_ability(self, key, name):
        self.fresh()
        self.send(dict(op="spawn_creature", actor="beast", creature=self.ref(key), place=self.me()["place"], name="Simulated beast"), dm=True)
        if self.send(dict(op="start_battle", actors=["beast", "pc", "wolf"], public=True, ambush=["beast"])) is None: return 0, self.error
        for _ in range(3):
            who = self.db.execute("select actor from combatant where position=(select turn from battle)").fetchone()[0]
            if who == "beast": break
            self.send(dict(op="end_turn", actor=who, public=True))
        done = self.fit(dict(op="creature_ability", actor="beast", ability=name, reason="Simulated", public=True), "pc", tries=12) is not None
        why = self.error or ""
        self.where = f"{key} {name}"
        self.audit()
        if done:
            self.tidy_battle()
            self.after(f"{key} {name}")
        return int(done), why

    def tidy_battle(self):
        for _ in range(4):
            row = self.db.execute("select actor from combatant where position=(select turn from battle)").fetchone()
            if not row or not self.send(dict(op="end_turn", actor=row[0], public=True)): break
            self.moment()
        row = self.db.execute("select actor from combatant where position=(select turn from battle)").fetchone()
        if row: self.send(dict(op="end_battle", actor=row[0], public=True, resolution="truce", reason="Simulated"), dm=True)

    def one_dose(self, key):
        self.fresh()
        me = self.me()
        rec = k.lookup(self.db, key)
        from engine.catalogue_map import IMPRINTS
        me["gear"] = [q.put(dict(entry=self.ref(key), lot="dose", location="right", quality="standard"), 1_000_000)]
        try: self.keep(me)
        except ValueError as exc: return 0, str(exc)
        needs = []
        for extra in ({}, dict(scene={}, safe=True), dict(safe=True), dict(scene={}), dict(target_lot="dose"), dict(area=dict(targets=[]))):
            if self.fit(dict(op="use_item", actor="pc", lot="dose", public=True, **extra), "pc", dm=bool(extra)) is not None:
                self.after(key)
                return 1, ""
            needs.append(self.error)
        return 0, " | ".join(dict.fromkeys(needs))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out"); p.add_argument("--part", type=int, default=0); p.add_argument("--parts", type=int, default=1)
    a = p.parse_args()
    keep, path, launch = sim.synthetic()
    out = dict(reached={}, tried={}, unreached={}, findings={})
    for low in (True, False):
        s = Sweep(path, launch, launch["origins"][0]["id"], 3)
        s.r.random = lambda: .99
        s.ready(low)
        jobs = [("spell", s.one_spell, (x, u)) for x in s.spellbook() for u in (0, 72000, 216000)]
        jobs += [("ability", s.one_ability, (x, n)) for x in s.ids("creature") for n in (cr.terms(s.db, cr.sheet(s.db, s.ref(x), s.me()["place"], "Simulated")[0]) or {}).get("abilities", {})]
        jobs += [("consumable", s.one_dose, (x,)) for x in s.ids("consumable")]
        for kind, call, args in jobs[a.part::a.parts]:
            s.where = " ".join(map(str, args))
            try: done, why = call(*args)
            except sim.Broken: done, why = 1, ""
            out["tried"][kind] = out["tried"].get(kind, 0) + 1
            out["reached"][kind] = out["reached"].get(kind, 0) + done
            if not done: out["unreached"][f"{kind} {args[0]}{' ' + args[1] if kind == 'ability' else ''}"] = why
        out["findings"].update({f"{'weak' if low else 'strong'}: {x}": v for x, v in s.findings.items()})
        s.db.close(); sim.shutil.rmtree(s.dir)
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
