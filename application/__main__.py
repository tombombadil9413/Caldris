"""Run a local single-player session. Only the demo command creates a save."""
import argparse
import json
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs
from uuid import uuid4

from application.game import Game
from engine import kernel


def serve(game, port):
    class Handler(BaseHTTPRequestHandler):
        def page(self, result=None, code=200):
            state = game.state()
            report = escape(json.dumps(result, indent=2)) if result else ""
            body = f"""<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Caldris</title>
<style>body{{font:18px system-ui;max-width:38em;margin:2em auto;padding:0 1em}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere}} input,button{{font:inherit}}</style>
<h1>Caldris</h1><p>Campaign time: {state['seconds']} seconds · Revision {state['revision']}</p>
<form method=post action="/"><input type=hidden name=id value="{uuid4()}">
<input type=hidden name=revision value="{state['revision']}">
<label>Action <input name=intent value="Wait one minute" maxlength=500 required></label>
<button>Take turn</button></form><pre>{report}</pre></html>""".encode()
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
            # Local form submissions only.
            if self.headers.get("Origin") != f"http://127.0.0.1:{port}":
                return self.send_error(403)
            try:
                size = int(self.headers["Content-Length"] or "0")
                if not 0 < size <= 4096:
                    raise ValueError()
                form = parse_qs(self.rfile.read(size).decode(), strict_parsing=True)
                if set(form) != {"id", "revision", "intent"} or any(len(v) != 1 for v in form.values()):
                    raise ValueError()
                result = game.submit(form["id"][0], form["intent"][0], int(form["revision"][0]))
            except (ValueError, KeyError):
                return self.send_error(400)
            except Exception:
                return self.send_error(503, "Outcome unavailable. Retry the original request.")
            self.page(result, 200 if result["status"] == "committed" else 409)

    with HTTPServer(("127.0.0.1", port), Handler) as server:
        port = server.server_port
        print(f"Caldris running at http://127.0.0.1:{port}/", flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["init-demo", "state", "serve"])
    parser.add_argument("save")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.command == "init-demo":
        kernel.init(args.save, synthetic=True)
    game = Game(args.save)
    print(json.dumps(game.state()), flush=True)
    if args.command == "serve":
        serve(game, args.port)


if __name__ == "__main__":
    main()
