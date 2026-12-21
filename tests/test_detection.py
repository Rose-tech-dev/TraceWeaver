import tempfile
import unittest
from pathlib import Path

from traceweaver.model import normalize
from traceweaver.store import EventStore
from traceweaver.engine import detect, evaluate


def event(
    eid, second, kind, *, principal="supplier", tenant="lu-payments", service="records", **attrs
):
    return {
        "id": eid,
        "time": f"2026-11-10T10:{second // 60:02d}:{second % 60:02d}Z",
        "tenant": tenant,
        "source": "idp" if kind.startswith("login") else "cloud",
        "principal": principal,
        "service": service,
        "kind": kind,
        "attrs": attrs,
    }


def intrusion():
    return [
        event("login", 0, "login_success", country="US", mfa=False),
        event("grant", 20, "permission_change"),
        event("read-a", 30, "object_read", bytes=600_000),
        event("read-b", 40, "object_read", bytes=500_000),
    ]


class DetectionTests(unittest.TestCase):
    def test_correlates_weak_signals_with_explainable_evidence(self):
        alerts = list(detect(map(normalize, intrusion())))
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["rule"], "identity_privilege_bulk_read")
        self.assertEqual(alerts[0]["evidence_ids"], ["login", "grant", "read-a", "read-b"])
        self.assertEqual(alerts[0]["bytes"], 1_100_000)

    def test_normal_backup_is_not_correlated_intrusion(self):
        events = [event("backup", 0, "object_read", principal="backup", bytes=50_000_000)]
        self.assertEqual(list(detect(map(normalize, events))), [])

    def test_separates_tenants_even_when_identity_and_service_match(self):
        events = intrusion()
        events[1]["tenant"] = "other"
        self.assertEqual(list(detect(map(normalize, events))), [])

    def test_separates_service_context(self):
        events = intrusion()
        events[1]["service"] = "unrelated"
        self.assertEqual(list(detect(map(normalize, events))), [])

    def test_expired_login_does_not_link_to_later_activity(self):
        self.assertEqual(list(detect(map(normalize, intrusion()), window_seconds=25)), [])

    def test_same_episode_does_not_page_repeatedly(self):
        events = intrusion() + [event("read-c", 50, "object_read", bytes=2_000_000)]
        self.assertEqual(len(list(detect(map(normalize, events)))), 1)

    def test_audit_shutdown_alerts_without_a_login(self):
        alerts = list(detect([normalize(event("audit", 0, "audit_disabled"))]))
        self.assertEqual(alerts[0]["rule"], "audit_logging_disabled")

    def test_requires_monotonic_event_time(self):
        with self.assertRaises(ValueError):
            list(detect(map(normalize, list(reversed(intrusion())))))

    def test_resets_privilege_signal_after_new_login(self):
        events = (
            intrusion()[:2]
            + [event("new-login", 25, "login_success", country="US", mfa=False)]
            + intrusion()[2:]
        )
        self.assertEqual(list(detect(map(normalize, events))), [])

    def test_evaluation_counts_cases_once_and_reports_misses(self):
        alerts = [
            {
                "principal": "a",
                "tenant": "t",
                "service": "s",
                "time": "2026-11-10T10:01:00Z",
                "rule": "r",
            }
        ] * 2
        truth = [
            dict(
                case_id="attack",
                tenant="t",
                principal="a",
                service="s",
                start="2026-11-10T10:00:00Z",
                end="2026-11-10T10:05:00Z",
                malicious=True,
            ),
            dict(
                case_id="miss",
                tenant="t",
                principal="b",
                service="s",
                start="2026-11-10T10:00:00Z",
                end="2026-11-10T10:05:00Z",
                malicious=True,
            ),
            dict(
                case_id="clean",
                tenant="t",
                principal="c",
                service="s",
                start="2026-11-10T10:00:00Z",
                end="2026-11-10T10:05:00Z",
                malicious=False,
            ),
        ]
        report = evaluate(alerts, truth)
        self.assertEqual(report["true_positives"], 1)
        self.assertEqual(report["false_negatives"], 1)
        self.assertEqual(report["missed_cases"], ["miss"])
        self.assertEqual(report["recall"], 0.5)

    def test_evaluation_refuses_unlabeled_alerts(self):
        with self.assertRaises(ValueError):
            evaluate(
                [
                    {
                        "principal": "unknown",
                        "tenant": "t",
                        "service": "s",
                        "time": "2026-11-10T10:01:00Z",
                        "rule": "r",
                    }
                ],
                [],
            )

    def test_normalization_rejects_ambiguous_data(self):
        for change in [
            {"time": "not a time"},
            {"time": "2026-11-10T10:00:00"},
            {"id": ""},
            {"attrs": {"bytes": True}},
            {"attrs": {"bytes": -1}},
            {"kind": "unknown"},
            {"tenant": ""},
            {"attrs": {"country": 123}},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                normalize(event("x", 0, "object_read") | change)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "events.sqlite"

    def tearDown(self):
        self.temp.cleanup()

    def test_deduplicates_and_replays_in_event_time_after_restart(self):
        events = intrusion()
        with EventStore(self.path) as store:
            result = store.ingest([events[1], events[0], *events[2:], events[0]])
            self.assertEqual(result, {"accepted": 4, "duplicates": 1, "quarantined": 0})
        with EventStore(self.path) as store:
            replay = list(store.events())
            self.assertEqual([e.id for e in replay], ["login", "grant", "read-a", "read-b"])
            self.assertEqual(len(list(detect(replay))), 1)

    def test_conflicting_id_rolls_back_entire_batch(self):
        with EventStore(self.path) as store:
            store.ingest([intrusion()[0]])
            changed = intrusion()[0] | {"principal": "someone-else"}
            with self.assertRaises(ValueError):
                store.ingest([intrusion()[1], changed])
            self.assertEqual(len(list(store.events())), 1)

    def test_quarantines_late_events_without_silently_dropping_them(self):
        with EventStore(self.path) as store:
            result = store.ingest(
                [event("new", 300, "heartbeat"), event("old", 0, "audit_disabled")], lateness=120
            )
            self.assertEqual(result["quarantined"], 1)
            self.assertEqual(store.health()["quarantined"], 1)
            self.assertEqual(store.quarantine()[0]["event_id"], "old")

    def test_watermarks_are_tenant_scoped(self):
        with EventStore(self.path) as store:
            result = store.ingest(
                [event("new", 300, "heartbeat"), event("old", 0, "audit_disabled", tenant="other")]
            )
            self.assertEqual(result["quarantined"], 0)

    def test_invalid_batch_does_not_commit_partial_data(self):
        with EventStore(self.path) as store:
            with self.assertRaises(ValueError):
                store.ingest([intrusion()[0], {"oops": True}])
            self.assertEqual(list(store.events()), [])

    def test_sql_sensitive_identifiers_are_data(self):
        with EventStore(self.path) as store:
            store.ingest([event("'; DROP TABLE events; --", 0, "heartbeat")])
            self.assertEqual(len(list(store.events())), 1)


if __name__ == "__main__":
    unittest.main()
