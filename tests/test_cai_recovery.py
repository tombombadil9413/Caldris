from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4

from application import luna, recovery
from application.game import Game
from engine import kernel


class PrivateBackup(TestCase):
    def test_restore_validates_and_replays_without_rewinding_budget(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            save, ledger, backup = (root / name for name in ("live.sqlite", "budget.sqlite", "backup.zip"))
            kernel.init(save, synthetic=True)
            luna.initialize(ledger)
            with closing(luna.Luna(ledger).connect()) as db:
                luna.Luna(ledger).reserve(db, "existing/pending")
            game = Game(save)
            key = str(uuid4())
            confirmed = game.submit(key, "wait one minute", 0)
            manifest = recovery.snapshot(save, ledger, backup)
            digest = recovery.checksum(backup)
            game.submit(str(uuid4()), "wait one minute", 1)
            with sqlite3.connect(ledger) as db:
                db.execute("UPDATE calls SET amount=123 WHERE id='existing/pending'")
            destination = root / "restored"
            with self.assertRaisesRegex(ValueError, "checksum"):
                recovery.restore(backup, destination, "0"*64)
            self.assertFalse(destination.exists())
            self.assertEqual(recovery.restore(backup, destination, digest), manifest)
            restored = Game(destination / recovery.CAMPAIGN)
            self.assertEqual(restored.state()["save_uid"], game.state()["save_uid"])
            self.assertEqual(restored.submit(key, "wait one minute", 0), confirmed)
            self.assertEqual((restored.state()["revision"], game.state()["revision"]), (1, 2))
            with sqlite3.connect(destination / recovery.LEDGER) as audit:
                self.assertEqual(audit.execute("SELECT amount FROM calls").fetchone()[0], luna.HOLD)
            with self.assertRaisesRegex(ValueError, "recovery auditing"):
                luna.Luna(destination / recovery.LEDGER)
            with self.assertRaisesRegex(ValueError, "new directory"):
                recovery.restore(backup, destination, digest)
            with sqlite3.connect(ledger) as live:
                self.assertEqual(live.execute("SELECT amount FROM calls").fetchone()[0], 123)

    def test_backup_before_first_turn(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            save = root / "new.sqlite"
            ledger = root / "budget.sqlite"
            kernel.init(save, synthetic=True)
            luna.initialize(ledger)
            archive = root / "backup.zip"
            self.assertEqual(recovery.snapshot(save, ledger, archive)["revision"], 0)
            self.assertTrue(archive.is_file())
