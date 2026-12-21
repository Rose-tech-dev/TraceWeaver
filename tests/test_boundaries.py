import unittest
from traceweaver.model import cloudtrail, normalize
from traceweaver.engine import detect, evaluate
from test_detection import event, intrusion


class BoundaryTests(unittest.TestCase):
    def test_failed_management_request_does_not_become_successful_tampering(self):
        raw = {
            "eventName": "StopLogging",
            "eventID": "aws-1",
            "eventTime": "2026-11-10T10:00:00Z",
            "recipientAccountId": "123456789012",
            "userIdentity": {"arn": "arn:aws:iam::123456789012:role/lab"},
            "errorCode": "AccessDenied",
        }
        record = cloudtrail(raw, service="payments")
        self.assertEqual(record.kind, "permission_denied")
        self.assertEqual(list(detect([record])), [])
        del raw["errorCode"]
        self.assertEqual(len(list(detect([cloudtrail(raw, service="payments")]))), 1)

    def test_window_sum_excludes_reads_that_have_expired(self):
        events = [
            event("a", 0, "object_read", bytes=700_000),
            event("b", 60, "object_read", bytes=400_000),
        ]
        self.assertEqual(list(detect(map(normalize, events), window_seconds=30, mode="volume")), [])

    def test_exact_volume_boundary_is_detected(self):
        events = intrusion()
        events[-1]["attrs"]["bytes"] = 400_000
        self.assertEqual(len(list(detect(map(normalize, events)))), 1)

    def test_overlapping_truth_labels_are_not_silently_double_counted(self):
        label = dict(
            case_id="a",
            tenant="t",
            principal="p",
            service="s",
            start="2026-11-10T10:00:00Z",
            end="2026-11-10T10:05:00Z",
            malicious=True,
        )
        with self.assertRaises(ValueError):
            evaluate([], [label, label | {"case_id": "b"}])

    def test_new_episode_after_inactivity_can_alert_again(self):
        events = intrusion() + [
            e | {"id": "later-" + e["id"], "time": e["time"].replace("10:", "11:", 1)}
            for e in intrusion()
        ]
        self.assertEqual(len(list(detect(map(normalize, events)))), 2)
