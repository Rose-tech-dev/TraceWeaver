import json
import tempfile
import unittest
from pathlib import Path
from traceweaver.workspace import Workspace


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.workspace = Workspace(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_sample_is_computed_and_new_file_has_an_independent_dataset(self):
        sample = self.workspace.report()
        self.assertEqual(sample["health"]["accepted"], 28)
        self.assertEqual(len(sample["alerts"]), 4)
        source = sample["events"][0].copy()
        source["id"] = "my-event"
        source["tenant"] = "my-organization"
        source["kind"] = "audit_disabled"
        source["attrs"] = {}
        imported = self.workspace.import_logs(
            name="my-events.ndjson", content=json.dumps(source), format="canonical"
        )
        result = self.workspace.report(imported["id"])
        self.assertEqual(result["health"]["accepted"], 1)
        self.assertEqual(len(result["alerts"]), 1)
        self.assertEqual(self.workspace.report()["health"]["accepted"], 28)

    def test_import_errors_leave_existing_data_untouched(self):
        with self.assertRaises(ValueError):
            self.workspace.import_logs(name="bad", content='{"id":"broken"}', format="canonical")
        self.assertEqual(self.workspace.report()["health"]["accepted"], 28)

    def test_classification_survives_restart_and_stale_edit_is_rejected(self):
        report = self.workspace.report()
        alert = report["alerts"][0]
        self.workspace.classify(
            report["dataset"]["id"], alert["id"], "benign", "Approved maintenance", 0
        )
        restarted = Workspace(self.root)
        updated = restarted.report()["dispositions"][alert["id"]]
        self.assertEqual(updated["status"], "benign")
        self.assertEqual(updated["version"], 1)
        with self.assertRaises(ValueError):
            restarted.classify(report["dataset"]["id"], alert["id"], "incident", "", 0)

    def test_tuning_recalculates_instead_of_changing_display_only(self):
        before = self.workspace.report()
        after = self.workspace.configure(
            before["dataset"]["id"],
            {"min_bytes": 10_000_000, "window_seconds": 900, "mode": "correlated"},
        )
        self.assertLess(len(after["alerts"]), len(before["alerts"]))
        self.assertEqual(len(after["alerts"]), 1)

    def test_nonexistent_dataset_and_alert_are_rejected(self):
        with self.assertRaises(ValueError):
            self.workspace.report("../../outside")
        with self.assertRaises(ValueError):
            self.workspace.classify(
                self.workspace.report()["dataset"]["id"], "missing", "benign", "", 0
            )

    def test_unlabeled_upload_never_gets_an_invented_precision_score(self):
        source = self.workspace.report()["events"][0]
        imported = self.workspace.import_logs(
            name="own logs", content=json.dumps([source]), format="canonical"
        )
        self.assertIsNone(self.workspace.report(imported["id"])["evaluation"])
