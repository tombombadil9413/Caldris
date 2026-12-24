"""M9 large-save measurements: the same character after a short, a long and a very long campaign.

    python3.12 -B review/m9/scale.py OUT.json [--world STAGED.sqlite --launch LAUNCH.json]

Grows one activated save by real turns (checks, trades, notes, memories, waiting), then by real purchases of many lots, and at each size
measures what a session does: a turn, the opening `look`, the player's views, a one-second activity with and without an event due (BB-06),
validation, export and restore. Times are engine times in one process on this machine; a chat host adds its own."""
import argparse
import json
from pathlib import Path
import platform
import sys
import time

import campaign as sim
from engine import host, kernel as k, portable, scope, views


def spread(call, n):
    out = []
    for i in range(n):
        start = time.perf_counter()
        call(i)
        out.append((time.perf_counter() - start) * 1000)
    out.sort()
    return dict(n=n, median=round(out[n // 2], 2), p95=round(out[int(n * .95)], 2), max=round(out[-1], 2))


class Growing(sim.Campaign):
    def grow_history(self, turns):
        """Ordinary turns, straight through the kernel."""
        db, start = self.db, k.state(self.db)["revision"]
        kinds = [dict(op="character_check", actor="pc", attribute="INT", skill="Investigation", modifier=0, dc=12, stakes="Simulated", public=True), None, dict(op="advance", seconds=60), None]
        for i in range(turns):
            rev, a = k.state(db)["revision"], kinds[i % 4]
            if i % 4 == 1: a = dict(op="remember", observer="hero", event=f"e{rev}", memory=dict(participants=["hero"], fact=f"Simulated fact {rev}", certainty="firsthand", source="seen",
                                    significance="Simulated", consequences="none", confidential=False))
            if i % 4 == 3: a = dict(op="social_observation", viewer="pc", id=f"o{rev}", kind="relationship", display="warming", observed="A simulated smile")
            try: k.transact(db, dict(id=f"g{rev}", expected_revision=rev, actions=[a]), self.dice, dm=True)
            except ValueError:
                if not self.db.execute("select 1 from pending").fetchone() and not k.state(db)["waiting"]: raise
                self.moment()
        return k.state(db)["revision"] - start

    def grow_bag(self, lots):
        who = self.trader()
        items = [x for x in self.ids("equipment", "item.%")]
        for i in range(0, lots, 20):
            part = [dict(entry=self.ref(items[(i + j) % len(items)]), lot=f"s{self.n}-{j}", count=1) for j in range(20)]
            assert self.send(dict(op="npc_stock", actor=who, lines=part, retail=100, basis="Simulated"), dm=True), self.error
            offers = self.offers()
            for x in range(0, 20, 10): self.deal(dict(buyer="pc", seller=who, lines=[dict(lot=g["lot"], new_lot="b" + g["lot"], count=1, offer=offers[g["lot"]]) for g in part[x:x + 10]]))

    def offers(self): return {o["lot"]: o["offer"] for o in views.view(self.db, dict(view="market", viewer="pc"))["data"]["offers"]}

    def measure(self, n):
        db = self.db
        turn = lambda a, dm=False: self.send(a, dm=dm)
        sizes = {t: db.execute(f"select count(*) from {t}").fetchone()[0] for t in ("transaction_log", "dice", "memory", "scheduled", "offer")}
        out = dict(turns=k.state(db)["revision"], bag=len(self.me()["gear"]), rows=sizes, database_bytes=db.execute("select page_count*page_size from pragma_page_count,pragma_page_size").fetchone()[0])
        out["ms"] = ms = {}
        ms["check turn"] = spread(lambda i: turn(dict(op="character_check", actor="pc", attribute="INT", skill="Investigation", modifier=0, dc=12, stakes="Simulated", public=True)), n)
        ms["look"] = spread(lambda i: host.look(db, dict(viewer="pc")), n)
        for name in ("sheet", "inventory", "journal", "spellbook"): ms["view " + name] = spread(lambda i: views.view(db, dict(view=name, viewer="pc")), n)
        ms["one-second activity"] = spread(lambda i: turn(dict(op="activity", actor="pc", seconds=1, safe=True, public=True)), n)

        def eventful(i):
            """One second in which something private falls due: the actor is saved and read back (BB-06)."""
            db.execute("insert into scheduled values(?,?,?,0,0,0)", (f"m9-{k.state(db)['revision']}", k.state(db)["seconds"] + 1, "Simulated"))
            turn(dict(op="activity", actor="pc", seconds=1, safe=True, public=True))
        ms["one-second activity with an event"] = spread(eventful, n)
        ms["validate"] = spread(lambda i: portable.validate(db), 5)
        self.transfer()
        out["transfer"] = self.transfers[-1]
        return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out"); p.add_argument("--world"); p.add_argument("--launch"); p.add_argument("--n", type=int, default=100)
    a = p.parse_args()
    keep = None
    if a.world: path, launch = a.world, json.loads(Path(a.launch).read_text())
    else: keep, path, launch = sim.synthetic()
    s = Growing(path, launch, launch["origins"][0]["id"], 5)
    s.r.random = lambda: .5   # no sampled extra checks inside the measured turns
    me = s.me(); me["copper"] += 5000000; sim.e.save(s.db, "pc", me)
    if s.db.execute("select count(*) from persona where id='hero'").fetchone()[0] == 0: s.send(dict(op="persona", id="hero", sheet="pc", profile=dict(name="Simulated")), dm=True)
    report = dict(python=platform.python_version(), world="staged" if a.world else "synthetic", sizes=[])
    for turns, lots in ((200, 0), (4800, 80), (15000, 320)):
        s.grow_history(turns)
        if lots: s.grow_bag(lots)
        s.moment()
        report["sizes"].append(s.measure(a.n))
        print(json.dumps(report["sizes"][-1]), flush=True)
    report["findings"] = s.findings
    s.db.close(); sim.shutil.rmtree(s.dir)
    Path(a.out).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
