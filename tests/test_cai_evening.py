from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from application import evening as case, language, luna, opening, recovery
from application.game import Game
from application.screen import render
from engine import kernel, stories, world


class FixedRoll:
    def __init__(self, value):
        self.value = value

    def randint(self, low, high):
        return self.value


class VarrowEveningTests(TestCase):
    def test_evening_paths_and_restart(self):
        for public in (True, False):
            with self.subTest(public=public), TemporaryDirectory() as tmp:
                path = Path(tmp) / "campaign.sqlite"
                opening.initialize(path)

                def reopen():
                    return Game(path, hollow=True, session_play=True, interpreter=language.OfflineInterpreter())

                game = reopen()

                def take(cmd):
                    result = game.submit(str(uuid4()), cmd, game.state()["revision"])
                    self.assertEqual(result["status"], "committed", result)
                    return result

                def page():
                    return render(*game.screen_state(), None)

                def walk(destination):
                    take(language.SQUARE)
                    take(destination)

                take(game.screen_state()[0]["opening"]["consent"])
                take("name/Tess")
                take(opening.CONFIRM)
                take("Walk into the market square")
                shop, hall = "Visit Oriel’s Scroll Shop", "Visit the Guild Hall"
                take(shop)
                with closing(kernel.connect(path)) as db:
                    q = world.item(db, case.QUEST, "quest")
                for clue in q["clues"]:
                    self.assertNotIn(clue["revelation"], page())
                self.assertEqual(game.submit(str(uuid4()), case.CLOSE_PUBLIC, game.state()["revision"])["status"], "rejected")
                take("say/" + case.ASK.lower())
                take(case.BUYERS)
                take(case.HELP)
                if public:
                    take(case.PAPER)
                walk(hall)
                self.assertEqual(game.submit(str(uuid4()), case.PAPER, game.state()["revision"])["status"], "rejected")
                with patch("engine.kernel.secrets.SystemRandom", return_value=FixedRoll(20 if public else 1)):
                    key, rev = str(uuid4()), game.state()["revision"]
                    result = game.submit(key, case.CLERK, rev)
                self.assertEqual(result["receipt"]["outcomes"][1]["met_dc"], public)
                game = reopen()
                self.assertEqual(game.submit(key, case.CLERK, rev), result)
                self.assertNotIn(case.CLERK, game.screen_state()[0]["opening"]["case"]["choices"])
                if not public:
                    self.assertEqual(game.submit(str(uuid4()), case.TEXT, rev + 1)["status"], "rejected")
                    take(case.INDEX)
                take(case.TEXT)
                walk(shop)
                if not public:
                    take(case.PAPER)
                take(case.REPORT)
                take(case.PUBLIC if public else case.PRIVATE)
                game = reopen()
                if public:
                    walk(hall)
                    take(case.FILE)
                    walk(shop)
                    take(case.CLOSE_PUBLIC)
                else:
                    take(case.CUSTOMERS)
                    take(case.CLOSE_PRIVATE)
                game = reopen()
                self.assertIn("This case is closed", page())
                self.assertIn(q["clues"][0]["revelation"], page())
                with closing(kernel.connect(path)) as db:
                    self.assertEqual(stories.arc(db, case.QUEST)["ending"], "correct" if public else "private")
                self.assertEqual(game.screen_state()[0]["opening"]["case"]["choices"], [])
                ledger = Path(tmp) / "budget.sqlite"
                archive = Path(tmp) / "case.zip"
                recovered = Path(tmp) / "recovered"
                luna.initialize(ledger)
                recovery.snapshot(path, ledger, archive)
                recovery.restore(archive, recovered, recovery.checksum(archive))
                with closing(kernel.connect(recovered / recovery.CAMPAIGN)) as db:
                    self.assertEqual(stories.arc(db, case.QUEST)["ending"], "correct" if public else "private")
