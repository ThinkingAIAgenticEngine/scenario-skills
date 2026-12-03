"""Regression tests for the AE runner and matching gates using synthetic data."""

import gzip
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import psm
import run_ae_psm


class AePsmTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.query = self.root / "query.sql"
        self.query.write_text("SELECT user_id, treatment, baseline, outcome, psm_total_rows FROM verified_ae_cohort")
        self.rows = [
            {"user_id": f"{arm}-{i:02}", "treatment": arm, "baseline": 1,
             "outcome": 12 + 8 * arm, "psm_total_rows": 30}
            for arm in (0, 1) for i in range(15)
        ]
        self.output = self.root / "result"
        self.flags = [
            "run_ae_psm.py", "--host", "https://ae.example.invalid", "--project-id", "123",
            "--query-file", str(self.query), "--covariates", "baseline", "--outcome-col", "outcome",
            "--output-dir", str(self.output),
        ]
        self.descriptor = {"status": "SUCCEEDED", "artifact_status": "COMPLETED",
                           "run_id": "run_test", "artifact_id": "artifact_test", "format": "jsonl"}
        self.envelope_meta = {}
        self.artifact_headers = []
        self.wrap_rows = False

    def cli(self, argv, **kwargs):
        self.assertEqual(argv[:4], ["ae-cli", "analysis", "adhoc", "export"])
        self.assertEqual(argv[argv.index("--project-id") + 1], "123")
        self.assertEqual(argv[argv.index("--artifact-format") + 1], "jsonl")
        path = Path(argv[argv.index("--output") + 1])
        self.transfer = path
        with gzip.open(path, "wt", encoding="utf-8") as stream:
            for header in self.artifact_headers:
                stream.write(json.dumps(header) + "\n")
            for row in self.rows:
                record = {"type": "row", "data": row} if self.wrap_rows else row
                stream.write(json.dumps(record) + "\n")
        fields = {"bytes": path.stat().st_size, "output_path": str(path), **self.descriptor}
        return SimpleNamespace(returncode=0, stdout=json.dumps(
            {"ok": True, "data": fields, "meta": self.envelope_meta}
        ))

    def invoke(self, *flags):
        with patch("sys.argv", [*self.flags, *flags]), patch("sys.stdout", new=io.StringIO()), \
                patch("run_ae_psm.subprocess.run", side_effect=self.cli) as cli, \
                patch("psm.fit_logistic", wraps=psm.fit_logistic) as fit:
            run_ae_psm.main()
        return cli.call_count, fit.call_count

    def report(self):
        return json.loads((self.output / "report.json").read_text())

    def test_one_ae_export_and_one_fit_for_sensitivity(self):
        calls = self.invoke("--sensitivity-caliper", "0.10", "--sensitivity-caliper", "0.25")
        self.assertEqual(calls, (1, 1))
        report = self.report()
        self.assertEqual(report["source"]["system"], "AE")
        self.assertEqual(report["source"]["run_id"], "run_test")
        self.assertEqual(report["effect"]["att"], 8)
        self.assertEqual(len(report["sensitivity"]), 2)
        self.assertFalse(self.transfer.exists())

    def test_no_data_file_input(self):
        with patch("sys.stderr", new=io.StringIO()), self.assertRaises(SystemExit) as failure:
            self.invoke("--input", "local.csv")
        self.assertEqual(failure.exception.code, 2)
        self.assertFalse(self.output.exists())

    def test_partial_or_incomplete_artifacts_stop(self):
        self.envelope_meta["partial"] = True
        with self.assertRaisesRegex(ValueError, "partial"):
            self.invoke()
        self.envelope_meta.clear()
        self.rows.pop()
        with self.assertRaisesRegex(ValueError, "received 29 of 30"):
            self.invoke()
        self.assertFalse(self.output.exists())

    def test_schema_and_wrapped_rows_are_read_as_one_complete_cohort(self):
        self.artifact_headers = [{"type": "meta"}, {"type": "schema", "data": list(self.rows[0])}]
        self.wrap_rows = True
        self.assertEqual(self.invoke("--sensitivity-caliper", "0.10"), (1, 1))
        report = self.report()
        self.assertEqual(report["input"]["rows_received"], 30)
        self.assertEqual(report["effect_status"], "ESTIMATED")
        self.assertEqual(report["effect"]["att"], 8)

    def test_wrapped_rows_must_match_the_declared_cohort_size(self):
        self.artifact_headers = [{"type": "schema"}]
        self.wrap_rows = True
        self.rows.pop()
        with self.assertRaisesRegex(ValueError, "received 29 of 30"):
            self.invoke()
        self.assertFalse(self.output.exists())

    def test_error_records_malformed_rows_and_late_headers_are_rejected(self):
        path = self.root / "invalid.jsonl"
        row = self.rows[0]
        cases = [
            ([{"type": "row", "data": []}], "Invalid AE data row"),
            ([row, {"type": "schema"}], "Unexpected AE artifact header"),
            ([row, {"type": "error", "data": {"message": "query failed"}}], "error record"),
            ([{"type": "metadata", "partial": True}, row], "declares partial results"),
            ([{"type": "schema"}], "empty eligible cohort"),
            ([
                {"type": "row", "data": row},
                {"type": "row", "data": {**row, "psm_total_rows": 29}},
            ], "Inconsistent AE cohort totals"),
        ]
        for records, message in cases:
            with self.subTest(message=message):
                path.write_text(
                    "".join(json.dumps(record) + "\n" for record in records), encoding="utf-8"
                )
                with self.assertRaisesRegex(ValueError, message):
                    list(run_ae_psm.artifact_rows(path))

    def test_failed_remote_run_cannot_produce_an_estimate(self):
        self.descriptor["artifact_status"] = "FAILED"
        with self.assertRaisesRegex(ValueError, "terminal success"):
            self.invoke()
        self.assertFalse(self.output.exists())

    def test_alternate_count_and_status_serialization(self):
        self.descriptor["status"] = "succeeded"
        self.descriptor["artifact_status"] = "completed"
        for row in self.rows:
            row["psm_total_rows"] = "30"
            row["type"] = "schema"
        self.invoke()
        self.assertEqual(self.report()["effect"]["att"], 8)

    def test_missing_outcome_preserves_pairs_and_withholds_effect(self):
        self.invoke()
        pairs = (self.output / "matched_pairs.csv").read_bytes()
        self.output = self.root / "missing"
        self.flags[-1] = str(self.output)
        self.rows[0]["outcome"] = None
        self.rows.reverse()
        self.invoke()
        report = self.report()
        self.assertEqual(pairs, (self.output / "matched_pairs.csv").read_bytes())
        self.assertEqual(report["quality"]["status"], "PASS")
        self.assertEqual(report["effect_status"], "WITHHELD_MISSING_MATCHED_OUTCOMES")
        self.assertNotIn("effect", report)

    def test_baseline_attrition_counts_against_eligible_coverage(self):
        self.rows[-1]["baseline"] = None
        self.invoke()
        report = self.report()
        self.assertAlmostEqual(report["matching"]["treated_match_rate"], 14 / 15)
        self.assertEqual(report["matching"]["complete_case_treated_match_rate"], 1)
        self.assertEqual(report["quality"]["status"], "WARN")
        self.assertNotIn("effect", report)

    def test_reused_controls_withhold_naive_interval(self):
        self.invoke("--with-replacement")
        report = self.report()
        self.assertEqual(report["effect"]["att"], 8)
        self.assertEqual(report["matching"]["effective_control_sample_size"], 1)
        self.assertIsNone(report["effect"]["ci95_approx"])

    def test_invalid_treatment_stops_before_output(self):
        self.rows[0]["treatment"] = 2
        with self.assertRaisesRegex(ValueError, "Treatment must be 0 or 1"):
            self.invoke()
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
