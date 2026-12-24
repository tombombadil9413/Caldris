"""M8 balance and exploit checks that no other module covers. The full matrix is review/m8/balance.py; findings are in review/m8/BALANCE.md."""
from pathlib import Path
import sys
import unittest

from engine import characters as c, commerce
import test_m5

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "review/m8"))
import balance  # noqa: E402


class Shops(test_m5.Fixture):
    def test_a_shop_never_buys_back_at_what_it_sells_for(self):
        self.assertLess(commerce.BANDS["merchant"][1], commerce.BANDS["retail"][0])
        self.assertLess(commerce.BANDS["liquidation"][1], commerce.BANDS["retail"][0])
        self.make("npc")
        for side, channel, modifier in (("ask", "retail", 99), ("ask", "retail", 121), ("bid", "merchant", 76), ("bid", "retail", 100),
                                        ("ask", "merchant", 60), ("bid", "liquidation", 51), ("ask", "wholesale", 59), ("bid", "direct", 111)):
            with self.subTest(side=side, channel=channel, modifier=modifier), self.assertRaises(ValueError):
                self.offer(side=side, channel=channel, modifier=modifier)


class Matrix(unittest.TestCase):
    def test_every_build_is_legal_and_a_seeded_duel_repeats_exactly(self):
        first = balance.base()
        self.addCleanup(first.db.close)
        for name in balance.BUILDS:
            for level in balance.PLAN:
                with self.subTest(build=name, level=level):
                    t = balance.copy.copy(first)
                    t.db = balance.clone(first.db)
                    stats, perks = balance.dress(t, name, level)   # saved through validate_actor
                    sheet = c.derived(t.db, c.load(t.db, "pc"))
                    self.assertEqual((sheet["level"], sheet["attribute_points"]), (level, 0))
                    self.assertGreaterEqual(sheet["perk_points"], 0)
                    if level == 1:
                        self.assertLessEqual(max(stats.values()), 3)
                        t.db.commit()
                        balance.SAVES[(name, level)] = t.db.serialize()
                        job = (name, level, "wolf", range(2))
                        self.assertEqual(balance.duel(job), balance.duel(job))
                    t.db.close()

    def test_income_follows_the_production_outcomes(self):
        row = dict(base_dc=15, base_output_value_copper=1000, input_cost_copper=100, base_work_minutes=480)
        self.assertAlmostEqual(sum(balance.degrees(5, 15).values()), 1)
        self.assertEqual(balance.income(dict(row, base_output_value_copper=0), 30)[0], -25)   # B-4: masterwork takes four days, so a worthless item loses least per day
        self.assertGreater(balance.income(row, 13)[0], balance.income(row, 5)[0])
