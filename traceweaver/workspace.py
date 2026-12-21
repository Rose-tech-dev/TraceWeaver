"""Independent imported investigations, persistent triage, and actual rule replay."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .engine import detect, evaluate
from .model import canonical, cloudtrail, normalize
from .store import EventStore

DEFAULT_CONFIG = {"min_bytes": 1_000_000, "window_seconds": 900, "mode": "correlated"}


class Workspace:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        with self.catalog() as conn:
            conn.executescript(
                """CREATE TABLE IF NOT EXISTS datasets(id TEXT PRIMARY KEY,name TEXT NOT NULL,created_at TEXT NOT NULL,config TEXT NOT NULL,truth TEXT,ingestion TEXT NOT NULL);"""
            )
        examples = Path(__file__).resolve().parents[1] / "examples"
        content = (examples / "events.ndjson").read_text(encoding="utf-8")
        self.sample_id = self.import_logs(
            name="Sample log set",
            content=content,
            format="canonical",
            preserve_order=True,
            truth=json.loads((examples / "truth.json").read_text()),
        )["id"]

    @contextmanager
    def catalog(self):
        conn = sqlite3.connect(self.root / "catalog.sqlite", timeout=5)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def dataset(self, identifier=None):
        identifier = identifier or self.sample_id
        if not isinstance(identifier, str) or not re.fullmatch("[a-f0-9]{20}", identifier):
            raise ValueError("invalid investigation id")
        with self.catalog() as conn:
            row = conn.execute("SELECT * FROM datasets WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ValueError("investigation does not exist")
        return dict(row)

    def import_logs(
        self,
        *,
        name,
        content,
        format="canonical",
        service="customer-vault",
        preserve_order=False,
        truth=None,
    ):
        if not isinstance(name, str) or not name.strip() or len(name) > 160:
            raise ValueError("name must be 1..160 characters")
        if not isinstance(content, str) or len(content.encode()) > 8 * 1024 * 1024:
            raise ValueError("log import exceeds 8 MiB")
        if format not in ("canonical", "cloudtrail"):
            raise ValueError("unsupported log adapter")
        try:
            raw = json.loads(content)
            records = (
                raw.get("Records", [])
                if isinstance(raw, dict) and "Records" in raw
                else raw
                if isinstance(raw, list)
                else [raw]
            )
        except json.JSONDecodeError:
            try:
                records = [json.loads(line) for line in content.splitlines() if line.strip()]
            except json.JSONDecodeError as exc:
                raise ValueError("log file is not valid JSON or NDJSON") from exc
        if not 1 <= len(records) <= 20000:
            raise ValueError("import requires 1..20000 records")
        normalized = [
            (
                cloudtrail(item, service=service) if format == "cloudtrail" else normalize(item)
            ).as_dict()
            for item in records
        ]
        if not preserve_order:
            normalized.sort(key=lambda e: (e["time"], e["id"], e["tenant"]))
        identity = hashlib.sha256(
            canonical([normalized, truth, format, preserve_order]).encode()
        ).hexdigest()[:20]
        with self.lock:
            with self.catalog() as conn:
                if conn.execute("SELECT 1 FROM datasets WHERE id=?", (identity,)).fetchone():
                    return {"id": identity, "existing": True}
            database = self.root / (identity + ".sqlite")
            try:
                with EventStore(database) as store:
                    ingestion = store.ingest(normalized)
                    # A label file must be valid and complete for both modes.
                    if truth is not None:
                        for mode in ("volume", "correlated"):
                            evaluate(detect(store.events(), mode=mode), truth)
                    store.conn.executescript(
                        """CREATE TABLE IF NOT EXISTS dispositions(alert_id TEXT PRIMARY KEY,status TEXT NOT NULL,note TEXT NOT NULL,version INTEGER NOT NULL,updated_at TEXT NOT NULL);"""
                    )
                with self.catalog() as conn:
                    conn.execute(
                        "INSERT INTO datasets VALUES (?,?,?,?,?,?)",
                        (
                            identity,
                            name,
                            datetime.now(timezone.utc).isoformat(),
                            canonical(DEFAULT_CONFIG),
                            None if truth is None else canonical(truth),
                            canonical(ingestion),
                        ),
                    )
            except Exception:
                # Only this newly owned failed-import database may be removed.
                for suffix in ("", "-wal", "-shm"):
                    path = Path(str(database) + suffix)
                    if path.is_file() and path.resolve().is_relative_to(self.root.resolve()):
                        path.unlink()
                raise
        return {"id": identity, "existing": False}

    def report(self, identifier=None):
        row = self.dataset(identifier)
        config = json.loads(row["config"])
        with EventStore(self.root / (row["id"] + ".sqlite")) as store:
            events = list(store.events())
            alerts = list(detect(iter(events), **config))
            health = store.health()
            quarantine = store.quarantine()
            dispositions = {
                r["alert_id"]: dict(r) for r in store.conn.execute("SELECT * FROM dispositions")
            }
            truth = None if row["truth"] is None else json.loads(row["truth"])
            evaluation = None if truth is None else evaluate(alerts, truth)
        with self.catalog() as conn:
            datasets = [
                dict(r)
                for r in conn.execute("SELECT id,name,created_at FROM datasets ORDER BY created_at")
            ]
        return {
            "dataset": {"id": row["id"], "name": row["name"], "created_at": row["created_at"]},
            "datasets": datasets,
            "config": config,
            "events": [e.as_dict() for e in events],
            "alerts": alerts,
            "health": health,
            "quarantine": quarantine,
            "dispositions": dispositions,
            "evaluation": evaluation,
            "ingestion": json.loads(row["ingestion"]),
        }

    def configure(self, identifier, config):
        if not isinstance(config, dict) or set(config) != set(DEFAULT_CONFIG):
            raise ValueError("invalid detection configuration")
        # Validate configuration through the engine before committing it.
        list(detect([], **config))
        self.dataset(identifier)
        with self.lock, self.catalog() as conn:
            conn.execute("UPDATE datasets SET config=? WHERE id=?", (canonical(config), identifier))
        return self.report(identifier)

    def classify(self, identifier, alert_id, status, note, expected_version):
        if (
            status not in ("open", "benign", "incident")
            or not isinstance(note, str)
            or len(note) > 2000
            or type(expected_version) is not int
        ):
            raise ValueError("invalid disposition")
        report = self.report(identifier)
        if alert_id not in {a["id"] for a in report["alerts"]}:
            raise ValueError("alert is not part of the current investigation")
        with self.lock, EventStore(self.root / (identifier + ".sqlite")) as store:
            with store.conn:
                store.conn.execute("BEGIN IMMEDIATE")
                previous = store.conn.execute(
                    "SELECT version FROM dispositions WHERE alert_id=?", (alert_id,)
                ).fetchone()
                version = previous[0] if previous else 0
                if version != expected_version:
                    raise ValueError("disposition version conflict")
                store.conn.execute(
                    "INSERT INTO dispositions VALUES (?,?,?,?,?) ON CONFLICT(alert_id) DO UPDATE SET status=excluded.status,note=excluded.note,version=excluded.version,updated_at=excluded.updated_at",
                    (alert_id, status, note, version + 1, datetime.now(timezone.utc).isoformat()),
                )
        return self.report(identifier)
