"""Event-time correlation and independent case-level evaluation."""

from __future__ import annotations

import hashlib
import heapq
from collections import deque
from dataclasses import dataclass, field
from typing import Iterable, Iterator

from .model import Event, canonical, timestamp


@dataclass
class Episode:
    login: Event | None = None
    grant: Event | None = None
    reads: deque = field(default_factory=deque)
    read_bytes: int = 0
    paged: bool = False
    last: float = 0


def alert(rule: str, event: Event, evidence: list[Event], count: int = 0) -> dict:
    ids = list(dict.fromkeys(e.id for e in evidence))
    identity = [rule, event.tenant, event.principal, event.service, ids]
    return {
        "id": hashlib.sha256(canonical(identity).encode()).hexdigest()[:24],
        "rule": rule,
        "time": event.time,
        "tenant": event.tenant,
        "principal": event.principal,
        "service": event.service,
        "evidence_ids": ids,
        "bytes": count,
        "severity": "high",
        "explanation": "Audit logging was disabled."
        if rule == "audit_logging_disabled"
        else "A login outside the configured country baseline without MFA was followed by a permission change and bulk reads in the same tenant and service."
        if rule == "identity_privilege_bulk_read"
        else "Read volume exceeded the configured baseline threshold; identity context was not required.",
    }


def detect(
    events: Iterable[Event],
    *,
    min_bytes: int = 1_000_000,
    window_seconds: int = 900,
    trusted_countries: tuple[str, ...] = ("LU", "BE", "FR", "DE"),
    mode: str = "correlated",
) -> Iterator[dict]:
    if (
        type(min_bytes) is not int
        or min_bytes < 1
        or type(window_seconds) is not int
        or not 1 <= window_seconds <= 86400
        or mode not in ("correlated", "volume")
    ):
        raise ValueError("invalid detector configuration")
    states: dict[tuple[str, str, str], Episode] = {}
    expiry: list[tuple[float, int, tuple[str, str, str]]] = []
    last_time = float("-inf")
    serial = 0
    for e in events:
        when = e.epoch
        if when < last_time:
            raise ValueError("events must be ordered by event time; replay through EventStore")
        last_time = when
        while expiry and expiry[0][0] < when:
            _, _, oldkey = heapq.heappop(expiry)
            old = states.get(oldkey)
            if old and old.last + window_seconds < when:
                del states[oldkey]
        if e.kind == "audit_disabled":
            yield alert("audit_logging_disabled", e, [e])
            continue
        if e.kind not in ("login_success", "permission_change", "object_read"):
            continue
        key = (e.tenant, e.principal, e.service)
        state = states.setdefault(key, Episode())
        state.last = when
        serial += 1
        heapq.heappush(expiry, (when + window_seconds, serial, key))
        if e.kind == "login_success":
            state.login = (
                e
                if e.attrs.get("country")
                and e.attrs["country"] not in trusted_countries
                and e.attrs.get("mfa") is False
                else None
            )
            state.grant = None
            state.reads.clear()
            state.read_bytes = 0
            state.paged = False
        elif e.kind == "permission_change":
            if state.login and when - state.login.epoch <= window_seconds:
                state.grant = e
                state.reads.clear()
                state.read_bytes = 0
        else:
            state.reads.append(e)
            state.read_bytes += e.attrs["bytes"]
            while state.reads and state.reads[0].epoch < when - window_seconds:
                state.read_bytes -= state.reads.popleft().attrs["bytes"]
            volume = state.read_bytes
            if volume < min_bytes or state.paged:
                continue
            if mode == "volume":
                yield alert("volume_baseline", e, list(state.reads), volume)
                state.paged = True
            elif state.login and state.grant and when - state.login.epoch <= window_seconds:
                yield alert(
                    "identity_privilege_bulk_read",
                    e,
                    [state.login, state.grant, *state.reads],
                    volume,
                )
                state.paged = True


def evaluate(alerts: Iterable[dict], truth: list[dict]) -> dict:
    """Ground truth is a separate case manifest; unknown alerts are an error.

    A case is detected when any alert falls within its labeled tenant, identity,
    service and time interval. Repeated alerts never inflate true positives.
    """
    cases: dict[str, dict] = {}
    intervals: dict[tuple, list[tuple]] = {}
    for case in truth:
        required = {"case_id", "tenant", "principal", "service", "start", "end", "malicious"}
        if (
            not isinstance(case, dict)
            or set(case) != required
            or type(case["malicious"]) is not bool
        ):
            raise ValueError("invalid case label schema")
        if case["case_id"] in cases:
            raise ValueError("duplicate case id")
        start, end = timestamp(case["start"]).timestamp(), timestamp(case["end"]).timestamp()
        if start > end:
            raise ValueError("reversed case interval")
        key = (case["tenant"], case["principal"], case["service"])
        for a, b in intervals.setdefault(key, []):
            if max(a, start) <= min(b, end):
                raise ValueError("overlapping case intervals are ambiguous")
        intervals[key].append((start, end))
        cases[case["case_id"]] = case | {"first_alert": None}
    for item in alerts:
        at = timestamp(item["time"]).timestamp()
        matches = [
            c
            for c in cases.values()
            if all(c[k] == item[k] for k in ("tenant", "principal", "service"))
            and timestamp(c["start"]).timestamp() <= at <= timestamp(c["end"]).timestamp()
        ]
        if len(matches) != 1:
            raise ValueError(
                f"alert is unlabeled or ambiguous: {item.get('id', item['principal'])}"
            )
        c = matches[0]
        if c["first_alert"] is None or at < c["first_alert"]:
            c["first_alert"] = at
    tp = sum(c["malicious"] and c["first_alert"] is not None for c in cases.values())
    fp = sum(not c["malicious"] and c["first_alert"] is not None for c in cases.values())
    fn = sum(c["malicious"] and c["first_alert"] is None for c in cases.values())
    tn = sum(not c["malicious"] and c["first_alert"] is None for c in cases.values())
    return {
        "unit": "labeled case",
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "true_negatives": tn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "false_positive_rate": fp / (fp + tn) if fp + tn else None,
        "missed_cases": sorted(
            k for k, c in cases.items() if c["malicious"] and c["first_alert"] is None
        ),
        "false_alarm_cases": sorted(
            k for k, c in cases.items() if not c["malicious"] and c["first_alert"] is not None
        ),
        "detection_delays_seconds": {
            k: c["first_alert"] - timestamp(c["start"]).timestamp()
            for k, c in cases.items()
            if c["malicious"] and c["first_alert"] is not None
        },
    }
