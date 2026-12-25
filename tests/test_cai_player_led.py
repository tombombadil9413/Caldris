from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from uuid import uuid4

from application import evening, language, opening, scene_actions
from application.game import Game
from application.luna import LunaTurn
from engine import kernel, stories


class PlayerLedTurns(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.save = Path(folder.name) / "case.sqlite"
        opening.initialize(self.save)
        self.game = Game(self.save, hollow=True, session_play=True, interpreter=language.OfflineInterpreter())
        for cmd in (self.scene()["consent"], "name/Tay", opening.CONFIRM, "Walk into the market square"):
            self.assertEqual(self.send(cmd)["status"], "committed")

    def scene(self):
        return self.game.screen_state()[0]["opening"]

    def send(self, intent):
        return self.game.submit(str(uuid4()), intent, self.game.state()["revision"])

    def test_move_beyond_buttons_and_examine_a_character_specific_object(self):
        self.assertNotIn("place.varrow", self.scene()["roads"].values())
        self.assertEqual(self.send("say/walk to Varrow")["status"], "committed")
        self.assertEqual(self.scene()["place_id"], "place.varrow")
        for text in ("ask Oriel about work", "inspect a hidden key", "walk to the treasury"):
            revision = self.game.state()["revision"]
            self.assertEqual(self.send("say/" + text)["status"], "rejected")
            self.assertEqual(self.game.state()["revision"], revision)
        key, revision = str(uuid4()), self.game.state()["revision"]
        intent = "say/inspect my Spark"
        result = self.game.submit(key,intent,revision)
        self.assertIn("Mastery: Learned", result["narration"])
        self.game = Game(self.save, hollow=True, session_play=True, interpreter=language.OfflineInterpreter())
        self.assertEqual(result,self.game.submit(key,intent,revision))
        self.assertEqual(self.game.screen_state()[0]["chat"][-1][1], result["narration"])
        self.assertEqual(self.game.state()["revision"],revision+1)

    def test_luna_structured_query_does_not_disclose_quest_or_accept_generated_facts(self):
        self.send("Visit Oriel’s Scroll Shop")
        backend = Mock()
        self.game.interpreter = LunaTurn(backend,"test","test")
        backend.request.return_value = scene_actions.plan("talk","Oriel","plans")
        result = self.send("say/What are you hoping to get done this week, Oriel?")
        self.assertIn("order ink",result["narration"])
        vocabulary = backend.request.call_args.args[2]["scene"]
        self.assertNotIn("secrets", str(vocabulary))
        self.assertNotIn("authenticated example", str(vocabulary))
        rev = self.game.state()["revision"]
        for proposal in [scene_actions.plan("talk","Oriel","secret supplier"),
                         scene_actions.plan("case",evening.PAPER),
                         dict(verb="examine",target="exits",topic="",gold=500)]:
            backend.request.return_value = proposal
            self.assertEqual(self.send("say/tell me a secret")["status"], "rejected")
        with closing(kernel.connect(self.save)) as db:
            self.assertEqual(stories.arc(db,evening.QUEST)["status"],"dormant")
        self.assertEqual(self.game.state()["revision"],rev)

    def test_prose_uses_handover_and_survives_a_retry_and_offline_reopen(self):
        from application import luna
        self.send("Visit Oriel’s Scroll Shop")
        ledger = self.save.parent / "budget.sqlite"
        luna.initialize(ledger)
        provider = luna.Luna(ledger)
        calls = []
        def answer(key, prompt, data, schema):
            calls.append(key)
            if key.endswith("/scene-intent"):
                return scene_actions.plan("talk", "Oriel", "plans")
            self.assertIn("The player owns the protagonist", prompt)
            self.assertIn("Dialogue belongs to the speaker", prompt)
            self.assertNotIn("Example, synthetic", prompt)
            self.assertIn("revision", data["receipt"])
            return {"choice": data["lines"][1]}
        provider.request = answer
        self.game.interpreter = provider
        key, rev = str(uuid4()), self.game.state()["revision"]
        intent = "say/Anything left on your to-do list, Oriel?"
        result = self.game.submit(key,intent,rev)
        self.assertIn("Order ink.",result["narration"])
        self.assertEqual(self.game.submit(key,intent,rev), result)
        self.assertEqual(len(calls), 2)
        offline = Game(self.save, hollow=True, session_play=True, interpreter=language.OfflineInterpreter())
        self.assertEqual(offline.submit(key,intent,rev), result)
        self.assertEqual(offline.screen_state()[0]["chat"][-1][:2],(intent[4:],result["narration"]))
