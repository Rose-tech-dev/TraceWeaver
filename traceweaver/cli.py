from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from .engine import detect, evaluate
from .model import cloudtrail
from .store import EventStore


def read_ndjson(path: str):
    with open(path, encoding="utf-8-sig") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            if len(line) > 65536:
                raise ValueError(f"line {line_no} exceeds 64 KiB")
            try:
                yield json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON at line {line_no}: {exc.msg}") from exc


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="TraceWeaver: investigate in event time and measure missed cases"
    )
    parser.add_argument("--db", default="traceweaver.sqlite")
    parser.add_argument("--out", help="write JSON to this path instead of stdout")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo")
    ingest = commands.add_parser("ingest")
    ingest.add_argument("file")
    ingest.add_argument("--lateness", type=int, default=120)
    replay = commands.add_parser("replay")
    replay.add_argument("--min-bytes", type=int, default=1_000_000)
    replay.add_argument("--window", type=int, default=900)
    replay.add_argument("--mode", choices=["correlated", "volume"], default="correlated")
    score = commands.add_parser("evaluate")
    score.add_argument("truth")
    score.add_argument("--min-bytes", type=int, default=1_000_000)
    score.add_argument("--window", type=int, default=900)
    commands.add_parser("health")
    commands.add_parser("quarantine")
    coverage = commands.add_parser("coverage")
    coverage.add_argument("--at", required=True)
    coverage.add_argument("--expected", nargs="+", required=True, help="tenant/source pairs")
    coverage.add_argument("--gap", type=int, default=120)
    adapter = commands.add_parser("normalize-cloudtrail")
    adapter.add_argument("file")
    adapter.add_argument("--service", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            from .demo import run

            result = run()
            text = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
            else:
                print(text, end="")
            return 0
        if args.command == "normalize-cloudtrail":
            for raw in read_ndjson(args.file):
                print(json.dumps(cloudtrail(raw, service=args.service).as_dict(), sort_keys=True))
            return 0
        with EventStore(args.db) as store:
            if args.command == "ingest":
                result = store.ingest(read_ndjson(args.file), lateness=args.lateness)
            elif args.command == "replay":
                result = list(
                    detect(
                        store.events(),
                        min_bytes=args.min_bytes,
                        window_seconds=args.window,
                        mode=args.mode,
                    )
                )
            elif args.command == "evaluate":
                truth = json.loads(Path(args.truth).read_text(encoding="utf-8-sig"))
                result = {
                    mode: evaluate(
                        detect(
                            store.events(),
                            min_bytes=args.min_bytes,
                            window_seconds=args.window,
                            mode=mode,
                        ),
                        truth,
                    )
                    for mode in ("volume", "correlated")
                }
                result["data_quality"] = store.health()
            elif args.command == "coverage":
                expected = [tuple(v.split("/", 1)) for v in args.expected]
                if any(len(v) != 2 for v in expected):
                    raise ValueError("--expected uses tenant/source pairs")
                result = store.coverage(at=args.at, expected=expected, gap_seconds=args.gap)
            elif args.command == "quarantine":
                result = store.quarantine()
            else:
                result = store.health()
        text = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
        else:
            print(text, end="")
        return 0
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(f"traceweaver: {exc}", file=sys.stderr)
        return 2
