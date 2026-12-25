from io import BytesIO
import json
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
import unittest
from unittest.mock import patch

from application import language, luna


class LunaBudgetTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "ledger.sqlite"
        luna.initialize(self.path)
        self.backend = luna.Luna(self.path)
        self.turn = luna.LunaTurn(self.backend, "campaign", "turn")
        self.options = ("Visit the Guild Hall",)
        self.enterContext(patch.dict(os.environ, OPEN_AI_KEY="mock-credential"))
        self.opener = self.enterContext(patch("application.luna.build_opener")).return_value
        self.answer({"choice":self.options[0]})

    def answer(self, selection):
        self.opener.open.return_value.__enter__.return_value.read.return_value = json.dumps({
            "status":"completed","usage":{"input_tokens":200,"output_tokens":150},
            "output":[{"type":"message","content":[{"type":"output_text","text":json.dumps(selection)}]}]
        }).encode()

    def test_high_effort_receipt_narration_and_cached_retry(self):
        result = self.turn.interpret("walk to the hall", self.options)
        payload = json.loads(self.opener.open.call_args.args[0].data)
        self.assertEqual((payload["model"], payload["reasoning"]), ("gpt-6-luna", {"effort":"high"}))
        restored = luna.LunaTurn(luna.Luna(self.path), "campaign", "turn")
        self.assertEqual(restored.interpret("walk to the hall", self.options), result)
        self.opener.open.assert_called_once()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT amount FROM calls").fetchone()[0], 95000)
        self.answer({"choice":"You gained 500 gold."})
        with self.assertRaises(ValueError):
            self.turn.arrival("The Square", "A market.", {"revision":8})

    def test_budget_blocks_concurrent_calls_across_sessions(self):
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT INTO calls (id,amount) VALUES ('prior',?)", (luna.LIMIT-luna.HOLD,))
        def reserve(i):
            try:
                with sqlite3.connect(self.path) as db:
                    self.backend.reserve(db, str(i))
                return True
            except luna.BudgetFull:
                return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(reserve, range(4))), 1)
        choice, error = language.resolve(self.turn, "go", self.options)
        self.assertIsNone(choice)
        self.assertIn("$20", error)
        self.opener.open.assert_not_called()

    def test_credit_refusal_releases_hold_and_is_replayed(self):
        self.opener.open.side_effect = HTTPError("https://api.openai.com/v1/responses", 429, "quota",
            {}, BytesIO(b'{"error":{"code":"credit_balance_exhausted"}}'))
        for _ in range(2):
            choice, error = language.resolve(self.turn, "go", self.options)
            self.assertIsNone(choice)
            self.assertIn("no available API credit", error)
        self.opener.open.assert_called_once()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT amount,error FROM calls").fetchone(), (0, "credit_balance_exhausted"))

    def test_timeout_retains_hold_and_never_resends_same_call(self):
        self.opener.open.side_effect = TimeoutError()
        for _ in range(2):
            self.assertEqual(language.resolve(self.turn, "go", self.options), (None, language.UNAVAILABLE))
        self.opener.open.assert_called_once()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT amount FROM calls").fetchone()[0], luna.HOLD)
        with self.assertRaises(FileExistsError):
            luna.initialize(self.path)
        with self.assertRaises(sqlite3.OperationalError):
            luna.Luna(self.path.with_name("missing.sqlite"))
