"""Run a local single-player session. Only the demo command creates a save."""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs
from application import opening
from application.screen import render
from application.decision import initialize

from application.game import Game
from engine import kernel


def serve(game, port, bind="127.0.0.1"):
    preview_host = os.environ.get("CODEX_PREVIEW_HOST")
    class Handler(BaseHTTPRequestHandler):
        def page(self, result=None, code=200):
            state, history = game.screen_state()
            body = render(state, history, result).encode()
            self.send_response(code)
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
                if game.hollow and set(form) == {"id", "revision", "name"}:
                    form["intent"] = ["name/" + value for value in form.pop("name")]
                if set(form) != {"id", "revision", "intent"} or any(len(v) != 1 for v in form.values()):
                    raise ValueError()
                result = game.submit(form["id"][0], form["intent"][0], int(form["revision"][0]))
            except (ValueError, KeyError):
                return self.send_error(400)
            except Exception:
                return self.send_error(503, "Outcome unavailable. Retry the original request.")
            self.page(result, 200 if result["status"] == "committed" else 409)

    with HTTPServer((bind, port), Handler) as server:
        port = server.server_port
        print(f"Caldris running at http://127.0.0.1:{port}/", flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["init-demo", "init-choice-demo", "init-hollow", "state", "serve", "serve-hollow"])
    parser.add_argument("save")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--bind", default="127.0.0.1", choices=["127.0.0.1", "0.0.0.0"])
    args = parser.parse_args()
    if args.command == "init-demo":
        kernel.init(args.save, synthetic=True)
    if args.command == "init-choice-demo":
        initialize(args.save)
    if args.command == "init-hollow":
        opening.initialize(args.save)
    game = Game(args.save, hollow=args.command == "serve-hollow")
    print(json.dumps(game.state()), flush=True)
    if args.command in ("serve", "serve-hollow"):
        serve(game, args.port, args.bind)


if __name__ == "__main__":
    main()
