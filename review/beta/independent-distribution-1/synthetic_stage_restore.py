"""Verify an inactive synthetic staging export can be restored by the native CLI."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from beta import stage_world
from test_beta_staging import StagingWorkflow


def logical_snapshot(connection):
    rows = connection.execute("SELECT * FROM session_info")
    session_fields = [field[0] for field in rows.description]
    session = dict(zip(session_fields, rows.fetchone(), strict=True))
    epoch = session.pop("epoch")
    # A trusted restore generates a new epoch to invalidate pre-restore action tokens.
    statements = sorted(
        line for line in connection.iterdump()
        if not line.startswith('INSERT INTO "session_info"')
    )
    return statements, session, epoch


def main():
    fixture = StagingWorkflow()
    fixture.setUp()
    try:
        receipt = stage_world.stage(fixture.plan())
        assert receipt["ok"], receipt
        restored = fixture.workspace / "restored"
        subprocess.run(
            [
                sys.executable, "-B", "caldris.py", "verify-restore",
                str(fixture.workspace / receipt["archive"]), str(restored),
                receipt["archive_sha256"],
            ],
            check=True, capture_output=True, text=True,
        )
        source = fixture.workspace / receipt["database"]
        result = restored / "state.sqlite"
        with (
            sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True) as original,
            sqlite3.connect(f"{result.as_uri()}?mode=ro", uri=True) as restored_db,
        ):
            assert restored_db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            original_data, original_session, original_epoch = logical_snapshot(original)
            restored_data, restored_session, restored_epoch = logical_snapshot(restored_db)
            assert original_data == restored_data
            assert original_session == restored_session
            assert original_epoch != restored_epoch
        print(json.dumps({
            "python": sys.version.split()[0],
            "synthetic_only": True,
            "mode": receipt["counts"]["mode"],
            "actors": receipt["counts"]["actors"],
            "armed_timers": receipt["counts"]["armed_timers"],
            "trusted_restore_verified": True,
            "sqlite_integrity": "ok",
            "restored_logical_database_identical_except_epoch": True,
            "session_epoch_rotated": True,
        }))
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    main()
