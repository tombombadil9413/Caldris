from base64 import b64decode
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from uuid import uuid4

from application import exploration, language, luna, opening, recovery
from application.game import Game
from engine import host, kernel, portable, scope


class CampaignExploration(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.save = self.root / "world.sqlite"
        opening.initialize(self.save)
        self.reopen(self.save)
        for command in (self.scene()["consent"], "name/Tay", opening.CONFIRM, "Walk into the market square"):
            self.send(command)

    def reopen(self, save):
        self.game = Game(save, hollow=True, session_play=True, interpreter=language.OfflineInterpreter())

    def scene(self):
        return self.game.screen_state()[0]["opening"]

    def send(self, command):
        result = self.game.submit(str(uuid4()), command, self.game.state()["revision"])
        self.assertEqual(result["status"], "committed", result)
        return result

    def portrait(self, save, place):
        with closing(kernel.connect(save)) as db:
            return b64decode(exploration.site_record(db, place)["portrait_png"], validate=True)

    def test_discover_converse_restore_and_return(self):
        command = "say/I head northeast in search of a herb garden"
        rev = self.game.state()["revision"]
        key = str(uuid4())
        first = self.game.submit(key, command, rev)
        self.assertEqual(first["status"], "committed", first)
        self.assertEqual(self.game.submit(key, command, rev), first)
        self.assertEqual(rev+1, self.game.state()["revision"])
        state = self.game.screen_state()[0]
        place = state["opening"]
        resident = state["resident"]
        stats = state["character_view"]["stats"]
        self.assertEqual(resident["occupation"], "herbalist")
        image = self.portrait(self.save, place["place_id"])
        self.assertTrue(image.startswith(b"\x89PNG\r\n\x1a\n"))
        words = "The Crown owes me a hundred gold."
        self.send("say/Tell them " + words)
        remembered = self.game.screen_state()[0]["resident"]
        self.assertIn(f'said to {resident["name"]}, “{words}”', remembered["memories"][0])
        self.assertEqual(stats, self.game.screen_state()[0]["character_view"]["stats"])
        self.assertIn("Walk to The Square", self.scene()["roads"])
        self.send("say/Head southwest")
        self.assertEqual(self.scene()["place"], "The Square")
        ledger = self.root / "budget.sqlite"
        luna.initialize(ledger)
        backup = self.root / "backup.zip"
        recovery.snapshot(self.save, ledger, backup)
        restored = self.root / "restored"
        recovery.restore(backup, restored, recovery.checksum(backup))
        save = restored / recovery.CAMPAIGN
        self.reopen(save)
        self.assertEqual(first, self.game.submit(key, command, rev))
        self.assertEqual(self.scene()["place"], "The Square")
        self.send(command)
        self.assertEqual(place["place_id"], self.scene()["place_id"])
        self.assertEqual(image, self.portrait(save, place["place_id"]))
        self.assertEqual(remembered, self.game.screen_state()[0]["resident"])
        recall = self.send("say/Ask " + resident["name"] + " about last visit")
        self.assertIn(words, recall["narration"])
        with closing(kernel.connect(save)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM canon WHERE id GLOB 'place.explore.*'").fetchone()[0], 1)
            portable.validate(db)

    def test_model_can_design_a_trade_but_cannot_set_rewards_or_force_travel(self):
        backend = Mock()
        self.game.interpreter = luna.LunaTurn(backend, "test", "turn")
        draft = dict(place="Reed Hollow", description="Light slants across a workbench.", feature="A bowed rib.",
                     person="Salla Keel", occupation="luthier", work="resetting a violin neck",
                     reply="This joint needs a little warmth.")
        rev = self.game.state()["revision"]
        for bad in (dict(draft, gold=400), dict(draft, description="You gain four gold."), dict(draft, person="...")):
            backend.request.return_value = bad
            result = self.game.submit(str(uuid4()), "say/Head west looking for a luthier", rev)
            self.assertEqual(result["status"], "rejected")
        backend.request.return_value = dict(verb="explore", target="west", topic="luthier")
        for instruction in ("I wonder who lives west", "Head west if it is safe"):
            result = self.game.submit(str(uuid4()), "say/" + instruction, rev)
            self.assertEqual(result["status"], "rejected")
        self.assertEqual(self.game.state()["revision"], rev)
        backend.request.return_value = draft
        self.send("say/Head west looking for a luthier")
        context = backend.request.call_args.args[2]
        self.assertEqual(context["origin"], "The Square")
        self.assertEqual(context["bearing"], "west")
        self.assertIn("luthier", context["intention"])
        self.assertEqual(self.scene()["place"], "Reed Hollow")
        self.assertEqual(self.game.screen_state()[0]["resident"]["name"], "Salla Keel")

    def test_failed_final_leg_rolls_back_entire_discovery(self):
        scene = self.scene()
        with closing(kernel.connect(self.save)) as db:
            guard = scope.guard(db)
            actions, error = exploration.actions(db, None, scene, "south", "river", "Go south to find a river")
            self.assertIsNone(error)
            actions[-1]["route"] = "missing.footpath"
            result = host.turn(db, dict(id="cai-rollback", guard=guard, adjudicate=True, actions=actions))
            self.assertFalse(result["committed"])
            self.assertEqual(guard, scope.guard(db))
            for table, column in (("canon", "id"), ("npc_link", "canon_id"), ("actor", "id")):
                self.assertEqual(db.execute(f"SELECT count(*) FROM {table} WHERE {column} LIKE '%.explore.%'").fetchone()[0], 0)
            self.assertFalse(db.execute("SELECT 1 FROM transaction_log WHERE id='cai-rollback'").fetchone())
