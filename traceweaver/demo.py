"""Replay a fixed, labeled synthetic dataset without touching a real log source."""

import json
import tempfile
from pathlib import Path

from .engine import detect, evaluate
from .store import EventStore


def run() -> dict:
    examples = Path(__file__).resolve().parents[1] / "examples"
    raw = [
        json.loads(line)
        for line in (examples / "events.ndjson").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    truth = json.loads((examples / "truth.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="traceweaver-") as directory:
        with EventStore(Path(directory) / "demo.sqlite") as store:
            ingestion = store.ingest(raw)
            detections = list(detect(store.events()))
            return {
                "dataset": "hand-labeled synthetic cases; not production performance claims",
                "ingestion": ingestion,
                "evaluation": {
                    mode: evaluate(detect(store.events(), mode=mode), truth)
                    for mode in ("volume", "correlated")
                },
                "alerts": detections,
                "quarantine": store.quarantine(),
                "source_visibility": store.coverage(
                    at="2026-11-10T10:23:00Z",
                    expected=[
                        ("lu-fintech-lab", "idp"),
                        ("lu-fintech-lab", "cloud"),
                        ("lu-fintech-lab", "storage-heartbeats"),
                    ],
                    gap_seconds=180,
                ),
            }
