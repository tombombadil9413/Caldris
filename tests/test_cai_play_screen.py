from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4

from application import language, opening
from application.game import Game
from application.screen import render


class PlayScreenTests(TestCase):
    def test_reference_panels_and_typed_chat_survive_reopen(self):
        with TemporaryDirectory() as tmp:
            save = Path(tmp) / "campaign.sqlite"
            opening.initialize(save)
            game = Game(save, hollow=True, session_play=True, interpreter=language.OfflineInterpreter())
            state, history = game.screen_state()
            initial = render(state, history, None)
            self.assertEqual(initial.count("data-tab="), 6)
            self.assertIn("Available after character confirmation", initial)
            for action in [state["opening"]["consent"], "name/Tay", opening.CONFIRM,
                           "Walk into the market square", "Visit Oriel’s Scroll Shop",
                           "say/head back out into the square"]:
                result = game.submit(str(uuid4()), action, game.state()["revision"])
                self.assertEqual(result["status"], "committed")
            reopened = Game(save, hollow=True, session_play=True, interpreter=language.OfflineInterpreter())
            current = reopened.state()
            state, history = reopened.screen_state()
            sheet = state["character_view"]
            self.assertEqual(sheet["stats"], ["28/28", "12/12", "15/15", "0.5", "0"])
            self.assertEqual([name for name,_ in sheet["spells"]], ["Spark", "Veil"])
            self.assertIn("Oriel’s Scroll Shop", sheet["destinations"])
            self.assertEqual(sheet["gear"], [])
            self.assertEqual(state["chat"][-1][0], "head back out into the square")
            self.assertEqual(reopened.state(), current)
