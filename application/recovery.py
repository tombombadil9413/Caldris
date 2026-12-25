"""Create consistent private-beta backups and restore into a fresh directory."""
import argparse
from contextlib import ExitStack, closing
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from engine import kernel, portable
from application.game import REQUEST_SCHEMA

CAMPAIGN = "campaign.sqlite"
JOURNAL = CAMPAIGN + ".requests.sqlite"
LEDGER = "luna-audit.sqlite"
FILES = (JOURNAL, CAMPAIGN, LEDGER)


def checksum(path):
    with path.open("rb") as src:
        return file_digest(src, "sha256").hexdigest()


def connect(path, mode):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=" + mode, uri=True, timeout=12)


def snapshot(save, ledger, archive):
    save, ledger, archive = map(Path, (save, ledger, archive))
    journal = save.with_name(save.name + ".requests.sqlite")
    sources = (journal, save, ledger)
    if archive.resolve() in {p.resolve() for p in sources}:
        raise ValueError("Choose a backup filename separate from the databases")
    with TemporaryDirectory(dir=archive.parent) as tmp:
        folder = Path(tmp)
        with ExitStack() as locks:
            # Match the application's locking order. All three source files are
            # write-locked before the first copy; readers can continue playing back state.
            for src in sources:
                lock = locks.enter_context(closing(connect(src, "rwc" if src == journal else "rw")))
                if src == journal:
                    lock.execute(REQUEST_SCHEMA)
                lock.execute("BEGIN IMMEDIATE")
            for src, name in zip(sources, FILES):
                with closing(connect(src, "ro")) as source, closing(sqlite3.connect(folder / name)) as target:
                    source.backup(target)
            # Mark the accounting snapshot so it cannot accidentally become a fresh live allowance.
            with closing(sqlite3.connect(folder / LEDGER)) as audit, audit:
                audit.execute("CREATE TABLE backup_accounting_snapshot (archived INTEGER)")
                audit.execute("SELECT amount FROM calls LIMIT 1")
            with closing(kernel.connect(folder / CAMPAIGN)) as db:
                state = kernel.state(db)
            manifest = dict(format=1, build=portable.BUILD, save=state["save_uid"], revision=state["revision"],
                            files={name:checksum(folder / name) for name in FILES})
            package = folder / "package.zip"
            with ZipFile(package, "w", compression=ZIP_DEFLATED) as out:
                for name in FILES:
                    out.write(folder / name, name)
                out.writestr("manifest.json", json.dumps(manifest, sort_keys=True))
            os.chmod(package, 0o600)
            with package.open("rb") as src:
                os.fsync(src.fileno())
            os.replace(package, archive)
    return manifest


def restore(archive, destination, expected):
    archive, destination = Path(archive), Path(destination)
    if destination.exists():
        raise ValueError("Restore requires a new directory")
    with TemporaryDirectory(dir=destination.parent) as tmp, archive.open("rb") as src:
        if file_digest(src, "sha256").hexdigest() != expected:
            raise ValueError("Backup checksum mismatch")
        src.seek(0)
        folder = Path(tmp) / "restored"
        folder.mkdir(mode=0o700)
        with ZipFile(src) as package:
            if sorted(package.namelist()) != sorted((*FILES, "manifest.json")):
                raise ValueError("Unexpected backup contents")
            if sum(item.file_size for item in package.infolist()) > 256 * 1024**2:
                raise ValueError("Backup exceeds restore size limit")
            manifest = json.loads(package.read("manifest.json"))
            if manifest["format"] != 1 or manifest["build"] != portable.BUILD:
                raise ValueError("Unsupported backup format or engine build")
            for name in FILES:
                data = package.read(name)
                if sha256(data).hexdigest() != manifest["files"][name]:
                    raise ValueError("Database checksum mismatch")
                (folder / name).write_bytes(data)
        with closing(kernel.connect(folder / CAMPAIGN)) as db:
            state = portable.validate(db)
            if (state["save_uid"], state["revision"]) != (manifest["save"], manifest["revision"]):
                raise ValueError("Campaign identity or revision mismatch")
        for name, table in [(JOURNAL, "request"), (LEDGER, "calls")]:
            with closing(connect(folder / name, "ro")) as db:
                if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                    raise ValueError("Invalid companion database")
                db.execute("SELECT 1 FROM " + table + " LIMIT 1")
        folder.rename(destination)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("snapshot")
    create.add_argument("save")
    create.add_argument("ledger")
    create.add_argument("archive", type=Path)
    recover = sub.add_parser("restore")
    recover.add_argument("archive")
    recover.add_argument("destination")
    recover.add_argument("--sha256", required=True)
    args = parser.parse_args()
    if args.command == "snapshot":
        snapshot(args.save, args.ledger, args.archive)
        print(checksum(args.archive))
    else:
        print(json.dumps(restore(args.archive, args.destination, args.sha256)))
