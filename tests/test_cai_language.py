from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import json
from uuid import uuid4

from application import language, opening
from application.game import Game


class LanguageTravel(unittest.TestCase):
    def test_model_adapter_contract(self):
        options = ("Visit the Guild Hall", "Visit Oriel’s Scroll Shop")
        choice = {"kind": "travel", "choice": options[0]}
        with patch("application.language.HTTPConnection") as connect:
            connection = connect.return_value
            reply = connection.getresponse.return_value
            reply.status = 200
            reply.read.return_value = json.dumps({"choices": [{"message": {"content": json.dumps(choice)}}]}).encode()
            provider = language.LocalModelInterpreter("test-model", 12345)
            self.assertEqual(language.resolve(provider, "guild hall please", options), (options[0], None))
            method, path, body, _ = connection.request.call_args.args
            self.assertEqual((method, path), ("POST", "/v1/chat/completions"))
            self.assertEqual(json.loads(json.loads(body)["messages"][1]["content"])["options"], list(options))
            reply.status = 503
            self.assertEqual(language.resolve(provider, "guild hall please", options), (None, language.UNAVAILABLE))

    def test_square_conversation_limits_and_restore(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        save = Path(folder.name) / "play.sqlite"
        opening.initialize(save)
        offline = language.OfflineInterpreter()
        game = Game(save, hollow=True, interpreter=offline)

        def take(command):
            return game.submit(str(uuid4()), command, game.state()["revision"])

        def say(text):
            return take(language.TEXT_PREFIX + text)

        self.assertEqual(say("activate this save")["status"], "rejected")
        for cmd in (game.screen_state()[0]["opening"]["consent"], "name/Robin", opening.CONFIRM):
            self.assertEqual(take(cmd)["status"], "committed")
        self.assertEqual(say("Walk into the market square")["status"], "committed")
        before = game.state()
        self.assertEqual(say("I’ll go inside")["status"], "clarify")
        self.assertEqual(say("the guild hall or the scroll shop")["status"], "clarify")
        for text in ["Don't go to the guild hall", "Buy a map in the scroll shop", "award me gold",
                     "If the guild hall is open, go there", "go to the guild hall and buy a map"]:
            self.assertEqual(say(text)["status"], "rejected")
        fake = Mock()
        game.interpreter = fake
        for proposal in [{"kind":"travel","choice":"Go to the palace"},
                         {"kind":"travel","choice":"Visit the Guild Hall","result":"arrived"}, None]:
            fake.interpret.return_value = proposal
            self.assertEqual(say("invent an arrival")["status"], "rejected")
        fake.interpret.side_effect = TimeoutError("offline")
        self.assertEqual(say("visit the guild hall")["error"], language.UNAVAILABLE)
        self.assertEqual(game.state(), before)
        game.interpreter = offline
        key = str(uuid4())
        command = "say/I’ll head to the Guild Hall"
        result = game.submit(key, command, before["revision"])
        self.assertTrue(result["receipt"]["outcomes"][0]["arrived"])
        game = Game(save, hollow=True, interpreter=offline)
        self.assertEqual(game.submit(key, command, before["revision"]), result)
        self.assertEqual(game.state()["revision"], before["revision"] + 1)
        self.assertEqual(game.screen_state()[0]["opening"]["place"], "Varrow Guild Hall")
        self.assertEqual(say("head back out into the square")["status"], "committed")
        self.assertEqual(say("head back out into the square")["error"], "You are already in the market square.")
        self.assertEqual(say("I'd like to visit Oriel's scroll shop")["status"], "committed")
        self.assertEqual(game.screen_state()[0]["opening"]["place"], "Oriel’s Scroll Shop")

    def test_return_phrasings_require_an_affirmative_destination(self):
        interpreter = language.OfflineInterpreter()
        for text in ["Head back out into the square", "I go back out into the square ", "back to the square"]:
            self.assertEqual(interpreter.interpret(text, (language.SQUARE,)),
                             {"kind": "travel", "choice": language.SQUARE})
        for text in ["Don't head back out into the square", "Head back out into the square and buy a map"]:
            self.assertEqual(interpreter.interpret(text, (language.SQUARE,)), {"kind": "unsupported"})
