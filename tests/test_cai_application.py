import json
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from application.decision import CHECKPOINT, CONTINUE, END, PROMPT, initialize
from application.game import Game, MockProvider
from engine import host, kernel


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.save = Path(folder.name) / "campaign.sqlite"
        kernel.init(self.save, synthetic=True)
        self.game = Game(self.save)
        self.key = str(uuid4())

    def submit(self):
        return self.game.submit(self.key, "wait one minute", 0)

    def test_canonical_state_and_receipt(self):
        result = self.submit()
        with closing(kernel.connect(self.save)) as db:
            self.assertEqual(self.game.state(), kernel.state(db))
            row = db.execute("SELECT id,result FROM transaction_log").fetchone()
            self.assertEqual(result["receipt"], dict(id=row[0], **json.loads(row[1])))
        self.assertEqual(self.game.state()["seconds"], 60)
        self.assertEqual(result["narration"], "Campaign time is now 60 seconds.")

    def test_invalid_proposal_is_logged(self):
        result = self.game.submit(self.key, "make up a reward", 0)
        self.assertEqual(result["status"], "rejected")
        self.assertNotIn("receipt", result)
        with closing(sqlite3.connect(self.game.journal)) as db:
            self.assertEqual(db.execute("SELECT error FROM request").fetchone()[0], result["error"])
        self.assertEqual(self.game.state()["revision"], 0)

    def test_staging_engine_refusal(self):
        save = self.save.with_name("staging.sqlite")
        kernel.init(save)
        game = Game(save)
        result = game.submit(self.key, "wait one minute", 0)
        self.assertEqual(result["status"], "rejected")
        self.assertIn("staging", result["error"])
        self.assertEqual(game.state()["seconds"], 0)

    def test_concurrent_retries_and_conflict(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.submit(), range(8)))
        self.assertTrue(all(item == results[0] for item in results))
        self.assertEqual(self.game.state()["revision"], 1)
        self.assertEqual(self.game.submit(self.key, "changed", 0)["status"], "rejected")
        self.assertEqual(self.game.submit(str(uuid4()), "wait one minute", 0)["status"], "rejected")

    def test_invented_result_in_proposal(self):
        provider = Mock()
        provider.propose.return_value = {"op": "advance", "seconds": 60, "result": "success"}
        self.game.provider = provider
        self.assertEqual(self.submit()["status"], "rejected")
        provider.narrate.assert_not_called()
        self.assertEqual(self.game.state()["revision"], 0)

    def test_invented_result_after_execution(self):
        class Fabricator(MockProvider):
            def narrate(self, receipt):
                receipt["outcomes"][0]["seconds"] = 900
                return super().narrate(receipt)
        self.game.provider = Fabricator()
        result = self.submit()
        self.assertNotIn("narration", result)
        self.assertIn("narration_error", result)
        self.assertEqual(result["receipt"]["outcomes"][0]["seconds"], 60)

    def test_interrupted_wait_narrates_only_elapsed_time(self):
        with closing(kernel.connect(self.save)) as db:
            kernel.transact(db, dict(id="setup", expected_revision=0, actions=[
                dict(op="schedule", id="choose", due=15, notice="Choose", decision=True, public=True)
            ]))
        result = self.game.submit(self.key, "wait one minute", 1)
        self.assertEqual(result["narration"], "Campaign time is now 15 seconds.")
        self.assertTrue(result["receipt"]["outcomes"][0]["decision_required"])
        self.assertEqual(self.game.state()["waiting"], "choose")

    def test_checkpoint_choices_survive_reopen_and_concurrent_answer(self):
        for choice, elapsed in [(END, 15), (CONTINUE, 60)]:
            with self.subTest(choice=choice):
                save = self.save.with_name(f"decision-{elapsed}.sqlite")
                initialize(save)
                game = Game(save)
                self.assertEqual(game.submit(str(uuid4()), choice, 1)["status"], "rejected")
                game.submit(str(uuid4()), "Wait one minute", 1)
                game = Game(save)
                state, history = game.screen_state()
                self.assertEqual(state["seconds"], 15)
                self.assertEqual(state["waiting"], CHECKPOINT)
                self.assertEqual(state["next"]["prompt"], PROMPT)
                self.assertEqual(len(history), 1)
                self.assertEqual(game.submit(str(uuid4()), "Wait one minute", 2)["status"], "rejected")
                with ThreadPoolExecutor(max_workers=2) as pool:
                    answers = list(pool.map(lambda _: game.submit(self.key, choice, 2), range(2)))
                self.assertEqual(answers[0], answers[1])
                self.assertTrue(answers[0]["receipt"]["outcomes"][0]["answered"])
                state, history = Game(save).screen_state()
                self.assertEqual((state["seconds"], state["revision"], state["waiting"]), (elapsed, 3, None))
                self.assertEqual([title for title, _ in history], [choice, "Wait one minute"])

    def test_missing_transaction_cannot_display_success(self):
        with patch.object(host, "turn", return_value={"committed": True, "receipt": {}}):
            with self.assertRaisesRegex(RuntimeError, "Missing engine receipt"):
                self.submit()

    def test_recover_after_commit_before_response(self):
        execute = host.turn

        def interrupted(*args):
            execute(*args)
            raise OSError("lost response")

        with patch.object(host, "turn", side_effect=interrupted):
            with self.assertRaises(OSError):
                self.submit()
        self.game = Game(self.save)
        self.assertEqual(self.submit()["receipt"]["revision"], 1)
        self.assertEqual(self.game.state()["seconds"], 60)

    def test_browser_request_replayed_after_process_restart(self):
        @contextmanager
        def server():
            proc = subprocess.Popen(
                [sys.executable, "-m", "application", "serve", str(self.save), "--port", "0"],
                stdout=subprocess.PIPE, text=True)
            try:
                state = json.loads(proc.stdout.readline())
                address = proc.stdout.readline().strip().split()[-1]
                yield state, address
            finally:
                proc.terminate()
                proc.wait(timeout=10)
                proc.stdout.close()

        def post(address, body):
            req = Request(address, body, headers={"Origin": address.rstrip("/")})
            with urlopen(req, timeout=5) as response:
                return response.read().decode()

        with server() as (initial, address):
            with urlopen(address, timeout=5) as response:
                form = response.read().decode()
            key = re.search(r'name=id value="([^"]+)"', form)[1]
            body = urlencode(dict(id=key, intent="wait one minute", revision=0)).encode()
            self.assertIn("Campaign time is now 60 seconds.", post(address, body))
        with server() as (restored, address):
            self.assertEqual(restored["save_uid"], initial["save_uid"])
            self.assertEqual(restored["seconds"], 60)
            self.assertIn("Campaign time is now 60 seconds.", post(address, body))
        self.assertEqual(self.game.state()["revision"], 1)
