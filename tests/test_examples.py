import unittest
from traceweaver.demo import run


class ExampleTests(unittest.TestCase):
    def test_demo_exposes_both_false_alarm_and_blind_spots(self):
        report = run()
        self.assertEqual(report["ingestion"]["duplicates"], 1)
        self.assertEqual(report["ingestion"]["quarantined"], 1)
        self.assertEqual(
            report["evaluation"]["correlated"]["false_alarm_cases"], ["authorized-remote-change"]
        )
        self.assertEqual(
            report["evaluation"]["correlated"]["missed_cases"],
            ["late-audit-event", "missing-permission-log"],
        )
        self.assertEqual(report["evaluation"]["correlated"]["true_positives"], 3)
        self.assertGreater(
            report["evaluation"]["correlated"]["precision"],
            report["evaluation"]["volume"]["precision"],
        )
        self.assertLess(
            report["evaluation"]["correlated"]["recall"], report["evaluation"]["volume"]["recall"]
        )
