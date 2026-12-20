"""Integration candidate checks: Codex's M8D weapon bindings over current production lifetimes and amendments.

Developer evidence for the detached integration candidate only; not independent QA."""
import unittest

from engine import catalogue_integration as ci, characters, creatures as cr, equipment as eq, encounter
from test_m3 import HARM
import test_m8_enchantments as m8d

ROOT = m8d.ROOT
STRUCT = dict(HARM, wound="structural", lethal=False)


class Integration(m8d.Enchantments):
    for _name in [n for n in dir(m8d.Enchantments) if n.startswith("test_")]:
        locals()[_name] = None

    def population(self):
        ci.import_population(self.db, ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")

    def spawn_head(self, ident, key):
        (version,) = self.db.execute("SELECT version FROM head WHERE id=?", ("creature."+key,)).fetchone()
        from engine import kernel
        revision = kernel.state(self.db)["revision"]
        return kernel.transact(self.db, dict(id=f"spawn-{ident}", expected_revision=revision, actions=[dict(
            op="spawn_creature", actor=ident, creature=dict(id="creature."+key, version=version),
            place=m8d.ref("place"), name="Synthetic "+key)]), dm=True)

    def low(self, who):
        from engine import kernel
        body = characters.load(self.db, who)
        body["resources"]["hp"] = 1
        self.db.execute("UPDATE actor SET document=? WHERE id=?", (kernel.encode(body), who))

    def test_bound_component_reaches_the_typed_terminal_state_and_stops_there(self):
        # creature.skeleton (undead): Consecrated Edge's radiant component on the final hit gives R-M8-10's
        # destroyed state with no survival deadline; a further attack on the remains is refused before any die.
        self.population()
        self.spawn_head("sk", "skeleton")
        weapon = self.arm("consecrated_edge")
        self.low("sk")
        out = self.attack(weapon, [20, 2, 2, 20], target="sk", harm=STRUCT)   # last face: injury resistance
        self.assertTrue(out["hit"])
        body = characters.load(self.db, "sk")
        self.assertEqual((body["life"], body["creature"]["remains"]), ("dead", "destroyed"))
        self.assertFalse(self.db.execute("SELECT 1 FROM survival WHERE actor='sk'").fetchone())
        with self.assertRaisesRegex(ValueError, "irreversible"):
            self.attack(weapon, [], target="sk", harm=STRUCT)    # no faces supplied: refused before any roll

    def test_amended_creatures_classify_by_their_pinned_category(self):
        # The four reviewed revision-2 rows keep v1's category, life and intelligence, so their weapon target
        # family is unchanged (none of them is wildlife, giant fauna or undead).
        self.population()
        for key in ("night_owl", "world_turtle", "ember_hound", "thunderhawk"):
            self.spawn_head(key, key)
            sheet = characters.load(self.db, key)
            self.assertEqual(sheet["creature"]["entry"]["version"], 2)
            v1 = cr.source(self.db, {"id": "creature."+key, "version": 1})
            v2 = cr.source(self.db, sheet["creature"]["entry"])
            self.assertEqual([v1[f] for f in ("category", "living", "intelligence_label")],
                             [v2[f] for f in ("category", "living", "intelligence_label")])
            self.assertIsNone(eq.weapon_target_family(self.db, sheet))
        # A bound physical weapon against the A5 ember hound: the bite block no longer matters to the defender;
        # Huntsman's Point adds nothing to a magical beast.
        weapon = self.arm("huntsman_s_point")
        got = self.attack(weapon, [20, 2, 2], target="ember_hound")
        self.assertEqual(len(got["rolls"]), 2)


if __name__ == "__main__":
    unittest.main()
