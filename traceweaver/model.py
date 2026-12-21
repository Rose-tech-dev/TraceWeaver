"""Strict canonical event boundary and deliberately narrow CloudTrail adapter."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

KINDS = {
    "login_success",
    "login_failure",
    "permission_change",
    "permission_denied",
    "object_read",
    "audit_disabled",
    "heartbeat",
}


def timestamp(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("time must be an ISO 8601 string with timezone")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"invalid timestamp: {value!r}") from exc
    if result.tzinfo is None:
        raise ValueError("timezone is required")
    return result.astimezone(timezone.utc)


def canonical(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


@dataclass(frozen=True)
class Event:
    id: str
    time: str
    tenant: str
    source: str
    principal: str
    service: str
    kind: str
    attrs: dict[str, Any]

    @property
    def epoch(self) -> float:
        return timestamp(self.time).timestamp()

    def as_dict(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in self.__dataclass_fields__}

    @property
    def digest(self) -> str:
        return hashlib.sha256(canonical(self.as_dict()).encode()).hexdigest()


def normalize(raw: dict[str, Any]) -> Event:
    if not isinstance(raw, dict) or set(raw) != set(Event.__dataclass_fields__):
        raise ValueError(
            "event fields must be exactly id,time,tenant,source,principal,service,kind,attrs"
        )
    for name in ("id", "tenant", "source", "principal", "service", "kind"):
        value = raw[name]
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > 256
            or any(ord(c) < 32 for c in value)
        ):
            raise ValueError(f"invalid {name}")
    if raw["kind"] not in KINDS:
        raise ValueError("unknown kind; normalize with an explicit source adapter")
    if not isinstance(raw["attrs"], dict):
        raise ValueError("attrs must be an object")
    attrs = raw["attrs"]
    if "bytes" in attrs and (
        type(attrs["bytes"]) is not int or not 0 <= attrs["bytes"] <= 2**53 - 1
    ):
        raise ValueError("bytes must be a nonnegative safe integer")
    if raw["kind"] == "object_read" and "bytes" not in attrs:
        raise ValueError("object_read requires measured bytes")
    if "country" in attrs and (
        not isinstance(attrs["country"], str) or not re.fullmatch(r"[A-Z]{2}", attrs["country"])
    ):
        raise ValueError("country must be a two-letter uppercase code")
    if "mfa" in attrs and type(attrs["mfa"]) is not bool:
        raise ValueError("mfa must be a boolean")
    if len(canonical(raw)) > 65536:
        raise ValueError("event exceeds 64 KiB")
    at = timestamp(raw["time"]).isoformat().replace("+00:00", "Z")
    return Event(**(raw | {"time": at, "attrs": json.loads(canonical(attrs))}))


def cloudtrail(raw: dict[str, Any], *, service: str) -> Event:
    """Map four known management events; service identity is supplied by the caller.

    No claim is made that management events include S3 object byte counts.
    Object-read events require a separate storage/access-log adapter.
    """
    names = {
        "StopLogging": "audit_disabled",
        "PutRolePolicy": "permission_change",
        "AttachRolePolicy": "permission_change",
        "ConsoleLogin": "login_success",
    }
    try:
        kind = names[raw["eventName"]]
        if raw.get("errorCode"):
            kind = "login_failure" if raw["eventName"] == "ConsoleLogin" else "permission_denied"
        elif (
            raw["eventName"] == "ConsoleLogin"
            and raw.get("responseElements", {}).get("ConsoleLogin") != "Success"
        ):
            kind = "login_failure"
        return normalize(
            {
                "id": raw["eventID"],
                "time": raw["eventTime"],
                "tenant": raw["recipientAccountId"],
                "source": "cloudtrail",
                "principal": raw["userIdentity"]["arn"],
                "service": service,
                "kind": kind,
                "attrs": {"operation": raw["eventName"]},
            }
        )
    except (KeyError, TypeError) as exc:
        raise ValueError("unsupported or incomplete CloudTrail record") from exc
