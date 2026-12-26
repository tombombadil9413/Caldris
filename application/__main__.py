"""Run a local single-player session. Only the demo command creates a save."""
import argparse
from base64 import b64decode
from contextlib import closing
import re
import json
import sqlite3
import os
from pathlib import Path
from hashlib import sha256
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs
from application import language, luna, opening, recovery
from application.play_screen import SCENE_ART
from application.screen import render
from application.decision import initialize

from application.game import Game
from engine import kernel


PORTRAIT_PATH = re.compile(r"/portrait/(place\.explore\.[0-9a-f]{20})\.png")


def serve(game, port, bind="127.0.0.1", beta_ledger=None):
    archive = game.save.with_name(game.save.name + ".latest.zip")
    def backup():
        recovery.snapshot(game.save, beta_ledger, archive)

    preview_host = os.environ.get("CODEX_PREVIEW_HOST")
    class Handler(BaseHTTPRequestHandler):
        def page(self, result=None, ack="", backup_warning=False):
            state, history = game.screen_state()
            tools = ""
            footer = ""
            if beta_ledger:
                tools = (f'<aside id="turn-recovery" data-campaign="{escape(state["save_uid"])}" '
                         f'data-ack="{escape(ack)}" hidden><p>A turn has no confirmed reply on this device.</p>'
                         '<button type="button">Recover last turn</button></aside>')
                if backup_warning:
                    tools += '<aside>Automatic backup failed. Use Download backup to try again.</aside>'
                if not isinstance(game.interpreter, luna.Luna):
                    tools += '<p>Offline play · Listed actions available.</p>'
                footer = '<p><a href="/backup" download>Download campaign backup</a></p><script src="/retry.js" defer></script>'
            body = render(state, history, result, recovery_panel=tools, backup_link=footer).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.page()
            elif match := PORTRAIT_PATH.fullmatch(self.path):
                from application.exploration import site_record
                with closing(kernel.connect(game.save)) as db:
                    record = site_record(db, match[1])
                if record is None:
                    return self.send_error(404)
                body = b64decode(record["portrait_png"])
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Cache-Control", "private, max-age=3600")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path in SCENE_ART.values():
                body = (Path(__file__).parent / self.path.lstrip("/")).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/webp")
                self.send_header("Cache-Control", "private, max-age=3600")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/retry.js" and beta_ledger:
                body = Path(__file__).with_name("retry.js").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/javascript; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/backup" and beta_ledger:
                try:
                    backup()
                    body = archive.read_bytes()
                except (OSError, ValueError, sqlite3.Error):
                    return self.send_error(503, "Backup unavailable. Try again.")
                digest = sha256(body).hexdigest()
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Disposition", f'attachment; filename="caldris-{digest}.zip"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/":
                return self.send_error(404)
            allowed = {f"http://127.0.0.1:{port}"}
            if preview_host:
                allowed.add(f"https://{preview_host}")
            if self.headers.get("Origin") not in allowed:
                return self.send_error(403)
            try:
                size = int(self.headers["Content-Length"] or "0")
                if not 0 < size <= 4096:
                    raise ValueError()
                form = parse_qs(self.rfile.read(size).decode(), strict_parsing=True)
                if game.interpreter is not None and set(form) == {"id", "revision", "instruction"}:
                    form["intent"] = [language.TEXT_PREFIX + value for value in form.pop("instruction")]
                if game.hollow and set(form) == {"id", "revision", "name"}:
                    form["intent"] = ["name/" + value for value in form.pop("name")]
                if set(form) != {"id", "revision", "intent"} or any(len(v) != 1 for v in form.values()):
                    raise ValueError()
                result = game.submit(form["id"][0], form["intent"][0], int(form["revision"][0]))
            except (ValueError, KeyError):
                return self.send_error(400)
            except Exception:
                return self.send_error(503, "Outcome unavailable. Retry the original request.")
            warning = False
            if beta_ledger and result["status"] == "committed":
                try:
                    backup()
                except (OSError, ValueError, sqlite3.Error):
                    warning = True
            self.page(result, form["id"][0], warning)

    if beta_ledger:
        backup()
    with ThreadingHTTPServer((bind, port), Handler) as server:
        port = server.server_port
        print(f"Caldris running at http://127.0.0.1:{port}/", flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["init-demo", "init-choice-demo", "init-hollow", "state", "serve", "serve-hollow", "serve-language"])
    parser.add_argument("save")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--bind", default="127.0.0.1", choices=["127.0.0.1", "0.0.0.0"])
    providers = parser.add_mutually_exclusive_group()
    providers.add_argument("--luna-ledger", help="enable GPT-6 Luna High with the existing $20 budget ledger")
    providers.add_argument("--local-model", help="model ID served by a local Chat Completions runtime")
    parser.add_argument("--private-beta", action="store_true",
                        help="enable backups, lost-response recovery and offline play after wake")
    parser.add_argument("--evening", action="store_true", help="enable the Varrow evening session")
    parser.add_argument("--model-port", type=int, default=11434)
    args = parser.parse_args()
    if args.private_beta and not (args.evening and args.luna_ledger):
        parser.error("--private-beta requires --evening and the shared --luna-ledger")
    if args.evening and args.command != "serve-language":
        parser.error("--evening requires serve-language")
    if (args.local_model or args.luna_ledger) and args.command != "serve-language":
        parser.error("model selection requires serve-language")
    if args.command == "init-demo":
        kernel.init(args.save, synthetic=True)
    if args.command == "init-choice-demo":
        initialize(args.save)
    if args.command == "init-hollow":
        opening.initialize(args.save)
    interpreter = language.OfflineInterpreter() if args.command == "serve-language" else None
    if args.local_model:
        interpreter = language.LocalModelInterpreter(args.local_model, args.model_port)
    if args.luna_ledger:
        backend = luna.Luna(args.luna_ledger)
        if os.environ.get("OPEN_AI_KEY"):
            interpreter = backend
        elif not args.private_beta:
            parser.error("the Luna backend needs the OPEN_AI_KEY environment binding")
    game = Game(args.save, hollow=args.command in ("serve-hollow", "serve-language"), interpreter=interpreter, session_play=args.evening)
    print(json.dumps(game.state()), flush=True)
    if args.command in ("serve", "serve-hollow", "serve-language"):
        serve(game, args.port, args.bind, args.luna_ledger if args.private_beta else None)


if __name__ == "__main__":
    main()
