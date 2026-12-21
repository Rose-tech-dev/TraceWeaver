"""Small loopback-only web transport for this independent application."""

from __future__ import annotations
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote


class Response:
    def __init__(self, body, status=200, headers=None):
        self.body = body
        self.status = status
        self.headers = headers or {}


def serve(application, static: Path, port: int, name: str):
    static = Path(static).resolve()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.handle_request()

        def do_POST(self):
            self.handle_request()

        def handle_request(self):
            try:
                host = urlsplit("//" + self.headers.get("Host", ""))
                if (
                    host.hostname not in ("127.0.0.1", "localhost", "::1")
                    or host.port != self.server.server_port
                ):
                    return self.reply(Response({"error": "local host required"}, 403))
                origin = self.headers.get("Origin")
                if origin and origin != "http://" + self.headers.get("Host"):
                    return self.reply(Response({"error": "same-origin requests required"}, 403))
                route = urlsplit(self.path)
                if self.command == "GET" and route.path == "/api/health":
                    return self.reply(Response({"ok": True, "project": name}))
                if route.path.startswith("/api/"):
                    body = None
                    if self.command == "POST":
                        if self.headers.get("X-Workspace") != name:
                            return self.reply(Response({"error": "workspace header required"}, 403))
                        if not self.headers.get("Content-Type", "").startswith("application/json"):
                            return self.reply(Response({"error": "JSON required"}, 415))
                        try:
                            length = int(self.headers.get("Content-Length", "-1"))
                        except ValueError:
                            length = -1
                        if not 0 <= length <= 8 * 1024 * 1024:
                            return self.reply(
                                Response({"error": "request body must be under 8 MiB"}, 413)
                            )
                        body = json.loads(
                            self.rfile.read(length).decode("utf-8-sig"),
                            parse_constant=lambda x: (_ for _ in ()).throw(
                                ValueError("non-finite JSON value")
                            ),
                        )
                        if not isinstance(body, dict):
                            raise ValueError("JSON object required")
                    return self.reply(application(self.command, route, body))
                if self.command != "GET":
                    return self.reply(Response({"error": "route not found"}, 404))
                relative = "index.html" if route.path == "/" else unquote(route.path).lstrip("/")
                if relative != "index.html" and not relative.startswith("assets/"):
                    return self.reply(Response({"error": "route not found"}, 404))
                target = (static / relative).resolve()
                if not target.is_relative_to(static) or not target.is_file():
                    return self.reply(Response({"error": "file not found"}, 404))
                return self.reply(
                    Response(
                        target.read_bytes(),
                        headers={
                            "Content-Type": mimetypes.guess_type(target.name)[0]
                            or "application/octet-stream"
                        },
                    )
                )
            except (ValueError, KeyError, TypeError) as exc:
                self.reply(Response({"error": str(exc)}, 400))
            except Exception:
                self.reply(Response({"error": "local operation failed"}, 500))

        def reply(self, response):
            response = response if isinstance(response, Response) else Response(response)
            if isinstance(response.body, bytes):
                data = response.body
                content_type = "application/octet-stream"
            else:
                data = json.dumps(response.body, ensure_ascii=True, allow_nan=False).encode()
                content_type = "application/json; charset=utf-8"
            self.send_response(response.status)
            headers = {
                "Content-Type": content_type,
                "Content-Length": str(len(data)),
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
            }
            headers.update(response.headers)
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    print(f"{name}: http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
