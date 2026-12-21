from __future__ import annotations

import io
import json
import os
import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler

import psycopg

from traceweaver.web import application as create_application
from traceweaver.localweb import Response
from traceweaver.workspace import Workspace


STATE_KEY = "default"


def _database_url() -> str:
    value = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if not value:
        raise RuntimeError("DATABASE_URL is not configured")
    return value


def _ensure_schema(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS traceweaver_state (
          state_key TEXT PRIMARY KEY,
          archive BYTEA NOT NULL,
          updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )


def _checkpoint(root: Path) -> None:
    for path in root.glob("*.sqlite"):
        with sqlite3.connect(path) as conn:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def _pack(root: Path) -> bytes:
    _checkpoint(root)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(root.iterdir()):
            if path.is_file() and path.suffix in {".sqlite", ".json"}:
                archive.write(path, path.name)
    return output.getvalue()


def _unpack(blob: bytes, root: Path) -> None:
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        for member in archive.infolist():
            target = (root / member.filename).resolve()
            if not target.is_relative_to(root.resolve()):
                raise ValueError("invalid persisted workspace archive")
        archive.extractall(root)


def _seed_archive() -> bytes:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        Workspace(root)
        return _pack(root)


def _load_archive(conn) -> bytes:
    row = conn.execute(
        "SELECT archive FROM traceweaver_state WHERE state_key=%s FOR UPDATE",
        (STATE_KEY,),
    ).fetchone()
    if row:
        return bytes(row[0])
    archive = _seed_archive()
    conn.execute(
        "INSERT INTO traceweaver_state(state_key, archive) VALUES (%s, %s)",
        (STATE_KEY, archive),
    )
    return archive


def _json_response(handler: BaseHTTPRequestHandler, response: Response) -> None:
    response = response if isinstance(response, Response) else Response(response)
    body = response.body
    if isinstance(body, bytes):
        payload = body
        content_type = "application/octet-stream"
    else:
        payload = json.dumps(body, ensure_ascii=True, allow_nan=False).encode("utf-8")
        content_type = "application/json; charset=utf-8"
    handler.send_response(response.status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(payload)))
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("X-Content-Type-Options", "nosniff")
    for key, value in response.headers.items():
        handler.send_header(key, str(value))
    handler.end_headers()
    handler.wfile.write(payload)


class handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def _dispatch(self, method: str) -> None:
        try:
            body = None
            if method == "POST":
                if not self.headers.get("Content-Type", "").startswith("application/json"):
                    return _json_response(self, Response({"error": "JSON required"}, 415))
                length = int(self.headers.get("Content-Length", "-1"))
                if not 0 <= length <= 8 * 1024 * 1024:
                    return _json_response(self, Response({"error": "request body must be under 8 MiB"}, 413))
                body = json.loads(self.rfile.read(length).decode("utf-8-sig"))
                if not isinstance(body, dict):
                    raise ValueError("JSON object required")

            with psycopg.connect(_database_url()) as conn:
                _ensure_schema(conn)
                archive = _load_archive(conn)
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    _unpack(archive, root)
                    workspace = Workspace(root)
                    response = create_application(workspace)(method, urlsplit(self.path), body)
                    response = response if isinstance(response, Response) else Response(response)
                    if method == "POST" and response.status < 400:
                        conn.execute(
                            "UPDATE traceweaver_state SET archive=%s, updated_at=now() WHERE state_key=%s",
                            (_pack(root), STATE_KEY),
                        )
                conn.commit()
            _json_response(self, response)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            _json_response(self, Response({"error": str(exc)}, 400))
        except Exception:
            _json_response(self, Response({"error": "server operation failed"}, 500))
