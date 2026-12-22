"""Beta 0.1 host session tool: the few commands a non-persistent chat host runs, each checking its own result.

    python3 -I -B host_session.py start PACKAGE.zip --package-sha SHA256 [--save ARCHIVE --save-sha SHA256] [--home DIR]
    python3 -I -B host_session.py status     [--home DIR]
    python3 -I -B host_session.py selftest   [--home DIR]
    python3 -I -B host_session.py statement  [--home DIR]
    python3 -I -B host_session.py activate --statement-file FILE [--home DIR]
    python3 -I -B host_session.py checkpoint [--home DIR]
    python3 -I -B host_session.py cli COMMAND [ARGS...] [--home DIR]

The private launch package carries a copy of this file at its root, so it runs before anything is unpacked.

start      Checks the whole package against the trusted SHA-256 and every PACKAGE.json digest (missing or unlisted
           members refuse), unpacks it, unpacks the distribution and checks its integrity and runtime fingerprint,
           then restores the newest save the player kept (--save with its trusted SHA-256), or else the inactive
           staged world. The save's runtime must equal the distribution's, and an active save must be this
           package's world. Refuses if a live save already exists here.
status     The one state readback: save identity, CURRENT revision, activation, drafts with their IDs, characters,
           clock, last checkpoint and how many committed revisions no checkpoint holds yet.
selftest   The distribution's targeted verification (one to two minutes).
statement  The exact activation statement for this package's launch request.
activate   Activates only if FILE holds exactly the statement the player confirmed. Builds the guarded request
           itself, then checkpoints at once.
checkpoint Exports the save, proves the export restores against its own SHA-256, and names the two files the player
           must download. An unchanged save returns its existing checkpoint.
cli        Runs one caldris.py command on this save, prints its output unchanged, then one status line.

Every command prints JSON and exits non-zero on refusal. Nothing here changes a rule or draws dice.
Persistence on a chat host exists only in the files the player downloads; this tool cannot make /mnt/data persist.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

PACKAGE = "Caldris-Beta-0.1-Private-Launch"
FORMAT = "caldris.beta.private-launch.1"
DIST_PREFIX = "Caldris-Beta-0.1-Host-Candidate-"
DEFAULT_HOME = "/mnt/data/caldris-session"
WORLD = "world/staging-edition-1.zip"
LAUNCH = "world/launch-edition-1.json"


class Refused(Exception):
    pass


def refuse(message):
    raise Refused(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hexdigest(value, what):
    if not (isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)):
        refuse(f"{what}: a trusted 64-digit lowercase SHA-256 is required")
    return value


class Session:
    def __init__(self, home):
        self.home = Path(home).expanduser().resolve()
        self.record_path = self.home / "session.json"
        self.db = self.home / "save" / "state.sqlite"

    # ---- session record -------------------------------------------------------------------------------------
    def record(self):
        if not self.record_path.exists() or not self.db.exists():
            refuse(f"no live save in {self.home}: the sandbox may have been reset. Run start with the package and the "
                   "newest checkpoint the player kept")
        return json.loads(self.record_path.read_text())

    def save_record(self, rec):
        tmp = self.record_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
        os.replace(tmp, self.record_path)

    def runtime(self, rec=None):
        return Path((rec or self.record())["runtime"])

    # ---- native calls ---------------------------------------------------------------------------------------
    def caldris(self, args, runtime=None, db=True, check=True):
        runtime = runtime or self.runtime()
        cmd = [sys.executable, "-B", str(runtime / "caldris.py")] + (["--db", str(self.db)] if db else []) + list(args)
        proc = subprocess.run(cmd, cwd=runtime, capture_output=True, text=True)
        if not check:
            return proc
        out = (proc.stdout or proc.stderr).strip()
        try:
            doc = json.loads(out)
        except ValueError:
            refuse(f"caldris {args[0]} gave no JSON (exit {proc.returncode}): {out[-300:]}")
        if proc.returncode != 0:
            refuse(f"caldris {args[0]} refused: {doc.get('error', doc) if isinstance(doc, dict) else doc}")
        return doc

    def verify_runtime(self, runtime):
        """Integrity of the unpacked distribution (every listed member, nothing else) and its runtime fingerprint."""
        code = ("import json,sys; sys.path.insert(0,'.'); from beta.verify_distribution import integrity; "
                "m=integrity(); print(json.dumps(dict(distribution=m['distribution'],commit=m['commit'],"
                "runtime_fingerprint=m['runtime_fingerprint'],members=len(m['files']))))")
        proc = subprocess.run([sys.executable, "-B", "-c", code], cwd=runtime, capture_output=True, text=True)
        if proc.returncode != 0:
            refuse("distribution integrity: " + (proc.stderr or proc.stdout).strip()[-400:])
        return json.loads(proc.stdout)

    # ---- start ----------------------------------------------------------------------------------------------
    def start(self, package, package_sha, save=None, save_sha=None):
        hexdigest(package_sha, "--package-sha")
        if save is not None:
            hexdigest(save_sha, "--save-sha")
        if self.db.exists() or self.record_path.exists():
            refuse(f"a live save already exists in {self.home}; run status (start never replaces a live save)")
        data = Path(package).read_bytes()
        if sha(data) != package_sha:
            refuse("the package does not match the trusted SHA-256; stop and ask for the correct package")
        z = zipfile.ZipFile(io.BytesIO(data))
        prefix = PACKAGE + "/"
        names = [n for n in z.namelist() if not n.endswith("/")]
        if len(set(names)) != len(names) or any(not n.startswith(prefix) for n in names):
            refuse("package layout is not a single Caldris private launch folder")
        try:
            manifest = json.loads(z.read(prefix + "PACKAGE.json"))
        except KeyError:
            refuse("PACKAGE.json is missing")
        if manifest.get("format") != FORMAT or manifest.get("active") is not False:
            refuse("PACKAGE.json is not an inactive Beta 0.1 private launch manifest")
        files = manifest["files"]
        present = {n[len(prefix):] for n in names} - {"PACKAGE.json"}
        if present != set(files):
            refuse(f"package inventory mismatch: missing {sorted(set(files) - present)}, unlisted {sorted(present - set(files))}")
        for name, digest in files.items():
            if sha(z.read(prefix + name)) != digest:
                refuse("package member digest mismatch: " + name)
        for name in files:
            parts = name.split("/")
            if name.startswith("/") or "\\" in name or ".." in parts:
                refuse("unsafe package member path: " + name)
        dists = [n for n in files if "/" not in n and n.startswith(DIST_PREFIX) and n.endswith(".zip")]
        if len(dists) != 1 or WORLD not in files or LAUNCH not in files:
            refuse("the package needs exactly one host distribution, the staged world and its launch request")
        if save is None and WORLD.replace(".zip", ".receipt.json") not in files:
            refuse("the staged world's receipt is missing")
        self.home.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.home) as tmp:
            work = Path(tmp)
            pkg = work / "package"
            for name in files:
                target = pkg / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(prefix + name))
            runtime = self.unpack_distribution(pkg / dists[0], work / "runtime")
            dist = self.verify_runtime(runtime)
            for leftover in ("package", "runtime"):
                if (self.home / leftover).exists():
                    shutil.rmtree(self.home / leftover)
            os.rename(pkg, self.home / "package")
            os.rename(work / "runtime", self.home / "runtime")
        runtime = self.home / "runtime" / runtime.name
        launch = json.loads((self.home / "package" / LAUNCH).read_text())
        if save is None:
            source = self.home / "package" / WORLD
            trusted = "@" + str(source.with_suffix(".receipt.json"))
            origin = "staged world (inactive)"
        else:
            source = Path(save).expanduser().resolve()
            trusted = save_sha
            origin = "player checkpoint " + source.name
        restored = self.caldris(["verify-restore", str(source), str(self.db.parent), trusted], runtime=runtime, db=False)
        saved = (restored.get("runtime") or {}).get("sha256")
        try:
            if saved != dist["runtime_fingerprint"]:
                refuse(f"the save was made by runtime {str(saved)[:16]}, not this distribution's "
                       f"{dist['runtime_fingerprint'][:16]}; use the package that made it")
            status = self.caldris(["campaign-status", "{}"], runtime=runtime)
            if status["campaign_active"]:
                bound = (status.get("activation") or {}).get("manifest")
                if bound is not None and bound != launch["manifest"]:
                    refuse("this save is a different world's campaign than the package's launch request")
            elif save is not None and self.caldris(["status", "{}"], runtime=runtime)["revision"] != 0:
                refuse("an inactive save must be the fresh staged world")
        except Refused:
            shutil.rmtree(self.db.parent)
            raise
        rec = dict(package_sha256=package_sha, distribution=dist, runtime=str(runtime), launch=str(self.home / "package" / LAUNCH),
                   source=origin, source_sha256=restored["sha256"], start_revision=restored["resume"]["revision"],
                   checkpoint=None if save is None else dict(file=source.name, sha256=save_sha,
                                                              revision=restored["resume"]["revision"]))
        self.save_record(rec)
        return dict(started=True, source=origin, distribution=dist, status=self.status())

    def unpack_distribution(self, archive, dest):
        with zipfile.ZipFile(archive) as z:
            names = [n for n in z.namelist() if not n.endswith("/")]
            tops = {n.split("/")[0] for n in names}
            if len(tops) != 1 or not next(iter(tops)).startswith(DIST_PREFIX):
                refuse("the distribution must hold one Caldris host folder")
            for n in names:
                parts = n.split("/")
                if n.startswith("/") or "\\" in n or ".." in parts:
                    refuse("unsafe distribution member path: " + n)
                target = dest / n
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(n))
        return dest / next(iter(tops))

    # ---- readback -------------------------------------------------------------------------------------------
    def status(self):
        rec = self.record()
        state = self.caldris(["status", "{}"])
        campaign = self.caldris(["campaign-status", "{}"])
        import sqlite3
        ro = sqlite3.connect(f"file:{self.db}?mode=ro", uri=True)
        try:
            drafts = ro.execute("SELECT id, draft_revision FROM creator_draft ORDER BY id").fetchall()
            actors = [r[0] for r in ro.execute("SELECT id FROM actor ORDER BY id").fetchall()]
        finally:
            ro.close()
        draft_rows = []
        for ident, revision in drafts:
            view = self.caldris(["draft-view", ident])
            draft_rows.append(dict(id=ident, draft_revision=revision, missing=view["missing"],
                                   confirmable=view["confirmable"], invalid=view.get("invalid")))
        checkpoint = rec.get("checkpoint")
        # The restored source is itself a file the player holds (the package's staged world, or their checkpoint).
        unsaved = state["revision"] - (checkpoint["revision"] if checkpoint else rec["start_revision"])
        activation = campaign.get("activation") or None
        result = dict(
            save_uid=state["save_uid"], revision=state["revision"], mode=state["mode"],
            campaign_active=campaign["campaign_active"], play_allowed=campaign["play_allowed"],
            activated_at_revision=activation["revision"] if activation else None,
            seconds=state["seconds"], waiting=state["waiting"], drafts=draft_rows, characters=actors,
            last_checkpoint=checkpoint, revisions_not_in_a_checkpoint=unsaved,
            cli=f"python3 -I -B {Path(__file__).resolve()} cli <command> <args> --home {self.home}",
        )
        if unsaved:
            result["warning"] = ("this save has committed work that no checkpoint holds; a sandbox reset loses it. "
                                 "Run checkpoint and have the player download both files")
        return result

    def selftest(self):
        runtime = self.runtime()
        proc = subprocess.run([sys.executable, "-B", "beta/verify_distribution.py"], cwd=runtime, capture_output=True, text=True)
        out = (proc.stdout or "").strip()
        if proc.returncode != 0:
            refuse("selftest failed: " + (proc.stderr or proc.stdout).strip()[-400:])
        doc = json.loads(out)
        return dict(passed=True, python=doc["python"], regression=doc["regression"], runtime_fingerprint=doc["runtime_fingerprint"])

    # ---- activation -----------------------------------------------------------------------------------------
    def statement(self):
        rec = self.record()
        return self.caldris(["activation-statement", "@" + rec["launch"]])

    def activate(self, statement_file):
        rec = self.record()
        confirmed = Path(statement_file).read_text()
        current = self.statement()
        if confirmed.strip() != current["statement"]:
            refuse("the confirmed text is not exactly the current activation statement; show the player the statement "
                   "from the statement command and record their confirmation of that text")
        launch = json.loads(Path(rec["launch"]).read_text())
        guard = self.caldris(["dm-guard", "{}"])
        request = dict(id="campaign-activation", expected_revision=0, guard=guard,
                       actions=[dict(op="activate_campaign", edition=launch["edition"], launch=launch,
                                     save_uid=current["save"], authorization=dict(by="player", statement=current["statement"]))])
        request_path = self.home / "activation-request.json"
        request_path.write_text(json.dumps(request))
        receipt = self.caldris(["adjudicate", "@" + str(request_path)])
        if not self.caldris(["campaign-status", "{}"])["campaign_active"]:
            refuse("activation did not take effect; nothing was checkpointed")
        return dict(activated=True, receipt=receipt, checkpoint=self.checkpoint())

    # ---- checkpoint -----------------------------------------------------------------------------------------
    def checkpoint(self):
        rec = self.record()
        state = self.caldris(["status", "{}"])
        kept = rec.get("checkpoint")
        folder = self.home / "checkpoints"
        if kept and kept["revision"] == state["revision"] and (folder / kept["file"]).exists():
            return dict(checkpoint=kept, unchanged=True, download=self.download(folder / kept["file"]), status=self.status())
        folder.mkdir(exist_ok=True)
        archive = folder / f"caldris-{state['save_uid'][:8]}-r{state['revision']}.zip"
        n = 1
        while archive.exists() or archive.with_suffix(".receipt.json").exists():
            n += 1
            archive = folder / f"caldris-{state['save_uid'][:8]}-r{state['revision']}-{n}.zip"
        exported = self.caldris(["export", str(archive)])
        with tempfile.TemporaryDirectory(dir=self.home) as tmp:
            self.caldris(["verify-restore", str(archive), str(Path(tmp) / "proof"), exported["sha256"]], db=False)
        if sha(archive.read_bytes()) != exported["sha256"]:
            refuse("the exported archive does not match its receipt")
        rec["checkpoint"] = dict(file=archive.name, sha256=exported["sha256"], revision=exported["resume"]["revision"])
        self.save_record(rec)
        return dict(checkpoint=rec["checkpoint"], unchanged=False, download=self.download(archive), status=self.status())

    @staticmethod
    def download(archive):
        return dict(files=[str(archive), str(archive.with_suffix(".receipt.json"))],
                    sha256=sha(archive.read_bytes()),
                    instruction="The player must download both files and keep the SHA-256. A later chat starts with "
                                "start --save <archive> --save-sha <SHA-256>.")

    # ---- passthrough ----------------------------------------------------------------------------------------
    def cli(self, args):
        self.record()
        # caldris.py runs in the runtime folder: an @file argument is resolved from the caller's directory first.
        args = ["@" + str(Path(a[1:]).expanduser().resolve()) if a.startswith("@") else a for a in args]
        proc = self.caldris(args, check=False)
        line = self.status()
        return proc, dict(revision=line["revision"], revisions_not_in_a_checkpoint=line["revisions_not_in_a_checkpoint"],
                          warning=line.get("warning"))


def option(args, name):
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            refuse(name + " needs a value")
        value = args[i + 1]
        del args[i:i + 2]
        return value
    return None


def main(argv):
    args = list(argv)
    if not args:
        print(__doc__)
        return 2
    command = args.pop(0)
    home = option(args, "--home") or DEFAULT_HOME
    session = Session(home)
    try:
        if command == "start":
            package_sha, save, save_sha = option(args, "--package-sha"), option(args, "--save"), option(args, "--save-sha")
            if len(args) != 1 or (save is None) != (save_sha is None):
                refuse("start PACKAGE.zip --package-sha SHA256 [--save ARCHIVE --save-sha SHA256] [--home DIR]")
            result = session.start(args[0], package_sha, save, save_sha)
        elif command == "activate":
            path = option(args, "--statement-file")
            if path is None or args:
                refuse("activate --statement-file FILE [--home DIR]")
            result = session.activate(path)
        elif command == "cli":
            if not args:
                refuse("cli COMMAND [ARGS...] [--home DIR]")
            proc, line = session.cli(args)
            sys.stdout.write(proc.stdout or proc.stderr)
            print(json.dumps({"session": line}, sort_keys=True))
            return proc.returncode
        elif command in ("status", "selftest", "statement", "checkpoint") and not args:
            result = getattr(session, command)()
        else:
            refuse("unknown command or extra arguments; run without arguments for usage")
    except Refused as exc:
        print(json.dumps({"refused": str(exc)}, sort_keys=True))
        return 1
    print(json.dumps(result, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
