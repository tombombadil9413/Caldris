from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from application import opening
from application.game import Game
from application.screen import render
from engine import characters, kernel


class HollowThroneOpening(unittest.TestCase):
    def test_both_openings_resume_from_engine_state(self):
        for intent, destination in opening.ROADS["place.varrow.square"].items():
            with self.subTest(intent=intent), TemporaryDirectory() as tmp:
                path = Path(tmp) / "campaign.sqlite"
                opening.initialize(path)
                game = Game(path, hollow=True)

                def take(command):
                    return game.submit(str(uuid4()), command, game.state()["revision"])

                state, history = game.screen_state()
                self.assertIn(state["opening"]["statement"].split(",")[0], render(state, history, None))
                self.assertEqual(take("name/Before consent")["status"], "rejected")
                self.assertEqual(take("activate/unrelated-save")["status"], "rejected")
                self.assertEqual(game.state()["revision"], 0)
                self.assertEqual(take(state["opening"]["consent"])["status"], "committed")
                self.assertEqual(take(opening.CONFIRM)["status"], "rejected")
                self.assertEqual(take("name/Merrin")["status"], "committed")
                self.assertEqual(take("name/Rowan")["status"], "committed")
                draft = Game(path, hollow=True).screen_state()[0]["opening"]
                self.assertEqual((draft["stage"], draft["name"], draft["confirmable"]), ("review", "Rowan", True))
                self.assertEqual(take(opening.CONFIRM)["status"], "committed")
                self.assertEqual(take(intent)["status"], "rejected")
                self.assertEqual(take("Walk into the market square")["status"], "committed")
                key, rev = str(uuid4()), game.state()["revision"]
                result = game.submit(key, intent, rev)
                self.assertTrue(result["receipt"]["outcomes"][0]["arrived"])
                game = Game(path, hollow=True)
                self.assertEqual(game.submit(key, intent, rev), result)
                state, history = game.screen_state()
                self.assertEqual(state["revision"], rev + 1)
                self.assertGreater(state["seconds"], 0)
                self.assertEqual(history[0][0], intent)
                with closing(kernel.connect(path)) as db:
                    pc = characters.load(db, "pc")
                    self.assertEqual(pc["profile"]["name"], "Rowan")
                    self.assertEqual(pc["place"]["id"], "place.varrow." + destination.rsplit("--", 1)[1])
                html = render(state, history, None)
                self.assertIn("Rowan", html)
                self.assertIn("Your location is saved", html)
