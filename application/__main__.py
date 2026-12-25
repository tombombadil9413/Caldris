"""Run a local single-player session. Only the demo command creates a save."""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs
from application import language, luna, opening
from application.screen import render
from application.decision import initialize

from application.game import Game
from engine import kernel


def serve(game, port, bind="127.0.0.1"):
    preview_host = os.environ.get("CODEX_PREVIEW_HOST")
    class Handler(BaseHTTPRequestHandler):
        def page(self, result=None):
            state, history = game.screen_state()
            body = render(state, history, result).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.page()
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
            self.page(result)

    with HTTPServer((bind, port), Handler) as server:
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
    parser.add_argument("--evening", action="store_true", help="enable the Varrow evening session")
    parser.add_argument("--model-port", type=int, default=11434)
    args = parser.parse_args()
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
        if not os.environ.get("OPEN_AI_KEY"):
            parser.error("the Luna backend needs the OPEN_AI_KEY environment binding")
        interpreter = luna.Luna(args.luna_ledger)
    game = Game(args.save, hollow=args.command in ("serve-hollow", "serve-language"), interpreter=interpreter, session_play=args.evening)
    print(json.dumps(game.state()), flush=True)
    if args.command in ("serve", "serve-hollow", "serve-language"):
        serve(game, args.port, args.bind)


if __name__ == "__main__":
    main()
