"""SQLite inbox: atomic batches, tenant-scoped watermarks, durable quarantine."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Iterable, Iterator

from .model import Event, canonical, normalize, timestamp


class EventStore:
    def __init__(self, path: str | Path):
        self.conn = sqlite3.connect(path, timeout=5)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            self.conn.close()
            raise ValueError(f"unsupported database version {version}")
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS events (
                tenant TEXT NOT NULL, event_id TEXT NOT NULL, event_time REAL NOT NULL,
                source TEXT NOT NULL, digest TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(tenant,event_id));
            CREATE INDEX IF NOT EXISTS events_time ON events(event_time,event_id,tenant);
            CREATE TABLE IF NOT EXISTS watermarks (tenant TEXT PRIMARY KEY, latest REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS quarantine (
                tenant TEXT NOT NULL,event_id TEXT NOT NULL,digest TEXT NOT NULL,payload TEXT NOT NULL,
                reason TEXT NOT NULL,PRIMARY KEY(tenant,event_id));
            PRAGMA user_version=1;
        """)

    def __enter__(self) -> EventStore:
        return self

    def __exit__(self, *args: object) -> None:
        self.conn.close()

    def ingest(self, events: Iterable[dict], *, lateness: int = 120) -> dict[str, int]:
        if type(lateness) is not int or not 0 <= lateness <= 86400:
            raise ValueError("lateness must be 0..86400 seconds")
        result = {"accepted": 0, "duplicates": 0, "quarantined": 0}
        with self.conn:
            # Reserve the writer before reading deduplication and watermark state.
            self.conn.execute("BEGIN IMMEDIATE")
            for raw in events:
                e = normalize(raw)
                duplicate = self.conn.execute(
                    "SELECT digest FROM events WHERE tenant=? AND event_id=? UNION ALL SELECT digest FROM quarantine WHERE tenant=? AND event_id=?",
                    (e.tenant, e.id, e.tenant, e.id),
                ).fetchone()
                if duplicate:
                    if duplicate[0] != e.digest:
                        raise ValueError(f"conflicting reused event id: {e.tenant}/{e.id}")
                    result["duplicates"] += 1
                    continue
                high = self.conn.execute(
                    "SELECT latest FROM watermarks WHERE tenant=?", (e.tenant,)
                ).fetchone()
                if high and e.epoch < high[0] - lateness:
                    self.conn.execute(
                        "INSERT INTO quarantine VALUES (?,?,?,?,?)",
                        (
                            e.tenant,
                            e.id,
                            e.digest,
                            canonical(e.as_dict()),
                            "older than tenant watermark minus allowed lateness",
                        ),
                    )
                    result["quarantined"] += 1
                    continue
                self.conn.execute(
                    "INSERT INTO events VALUES (?,?,?,?,?,?)",
                    (e.tenant, e.id, e.epoch, e.source, e.digest, canonical(e.as_dict())),
                )
                self.conn.execute(
                    "INSERT INTO watermarks VALUES (?,?) ON CONFLICT(tenant) DO UPDATE SET latest=MAX(latest,excluded.latest)",
                    (e.tenant, e.epoch),
                )
                result["accepted"] += 1
        return result

    def events(self) -> Iterator[Event]:
        for row in self.conn.execute(
            "SELECT payload FROM events ORDER BY event_time,event_id,tenant"
        ):
            yield normalize(json.loads(row[0]))

    def quarantine(self) -> list[dict]:
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT tenant,event_id,reason FROM quarantine ORDER BY tenant,event_id"
            )
        ]

    def health(self) -> dict:
        return {
            "accepted": self.conn.execute("SELECT COUNT(*) FROM events").fetchone()[0],
            "quarantined": self.conn.execute("SELECT COUNT(*) FROM quarantine").fetchone()[0],
            "latest_by_source": [
                dict(r)
                for r in self.conn.execute(
                    "SELECT tenant,source,MAX(event_time) AS latest_epoch FROM events GROUP BY tenant,source ORDER BY tenant,source"
                )
            ],
        }

    def coverage(
        self, *, at: str, expected: list[tuple[str, str]], gap_seconds: int = 120
    ) -> list[dict]:
        if gap_seconds < 1:
            raise ValueError("gap_seconds must be positive")
        now = timestamp(at).timestamp()
        result = []
        for tenant, source in expected:
            row = self.conn.execute(
                "SELECT MAX(event_time) FROM events WHERE tenant=? AND source=? AND event_time<=?",
                (tenant, source, now),
            ).fetchone()
            age = None if row[0] is None else now - row[0]
            result.append(
                {
                    "tenant": tenant,
                    "source": source,
                    "age_seconds": age,
                    "status": "missing"
                    if age is None
                    else "silent"
                    if age > gap_seconds
                    else "current",
                }
            )
        return result
