#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Script regression tests.

These pin the invariants **known to have failed before** -- each one corresponds
to a real incident, not coverage padding:

| test class | invariant it guards |
|---|---|
| TestPeriodResolver | natural periods do not drift (month end / leap year), trial wins, business-specified wins over keywords, unresolved is marked unknown |
| TestConsistencyCheck | identities, non-negativity, required fields and declared identities must fail if their inputs are missing |
| TestUnitEconomics | **before-share / after-share are equivalent under their declared conventions**, LTV shares ARPU's basis, refunds are not double-subtracted, exact payback vs crude estimate, null != 0 |
| TestRenewalOrdinal | ordinal starting point is normalized |
| TestCurveKnee | real bend, a straight curve, and insufficient points |
| TestStateMachineOracle | truncation, independent access and cancellation, and verified snapshot, grace and billing evidence |
| TestReportResidue | long placeholders are caught and query examples can contain literal braces |

Usage (from the skill package root or any directory):

    python3 scripts/tests/test_regression.py
    python3 scripts/tests/test_regression.py -v

Standard library only (unittest + subprocess), no pytest dependency -- the runtime
is not guaranteed to have third-party packages installed. Scripts are invoked with
`sys.executable`, so whichever interpreter runs this is the one under test (verified
on 3.9 / 3.11 / 3.12).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
SKILL_ROOT = os.path.dirname(SCRIPTS)
TEMPLATE = os.path.join(SKILL_ROOT, "references", "templates", "report_template.md")


def call(script, *args):
    """Run one script and return the CompletedProcess (no exception raised, so the test asserts the exit code itself)."""
    return subprocess.run(
        [sys.executable, os.path.join(SCRIPTS, script)] + list(args),
        capture_output=True, text=True,
    )


class TempWorkspace(unittest.TestCase):
    """Each test gets its own temporary directory, so tests never interfere."""

    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="sa-test-")

    def tearDown(self):
        shutil.rmtree(self.work, ignore_errors=True)

    def write_json(self, name, payload):
        path = os.path.join(self.work, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
        return path

    def read_json(self, name):
        with open(os.path.join(self.work, name), "r", encoding="utf-8") as handle:
            return json.load(handle)


# --------------------------------------------------------------------------- #
# period resolution
# --------------------------------------------------------------------------- #
class TestPeriodResolver(TempWorkspace):

    def _resolve(self, sku, event_time, trial_days=None, user_map=None):
        args = ["--mode", "resolve", "--sku", sku, "--event-time", event_time]
        if trial_days is not None:
            args += ["--trial-days", str(trial_days)]
        if user_map is not None:
            args += ["--user-map", self.write_json("user_map.json", user_map)]
        proc = call("period_resolver.py", *args)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)["resolved"][0]

    def test_month_end_does_not_drift(self):
        """01-31 plus one natural month is 02-28, not 03-02 (a hardcoded 30 days would drift)."""
        row = self._resolve("com.app.monthly", "2026-01-31 10:00:00")
        self.assertTrue(row["expire_time"].startswith("2026-02-28"), row)

    def test_leap_year_year_shift(self):
        """2024-02-29 plus one year is 2025-02-28."""
        row = self._resolve("com.app.yearly", "2024-02-29 10:00:00")
        self.assertTrue(row["expire_time"].startswith("2025-02-28"), row)

    def test_trial_beats_period_keyword(self):
        """A trial SKU containing week must still be computed from the trial days, not stolen by the keyword."""
        row = self._resolve("com.app.weekly.try", "2026-01-31 10:00:00", trial_days=3)
        self.assertTrue(row["expire_time"].startswith("2026-02-03"), row)
        self.assertIn("试用", row["resolution"])

    def test_business_rule_beats_keyword(self):
        """When the business specifies month, use the business convention even if the SKU contains week."""
        row = self._resolve("com.app.weekly", "2026-01-31 10:00:00",
                            user_map={"*": "month"})
        self.assertTrue(row["expire_time"].startswith("2026-02-28"), row)

    def test_exact_sku_beats_global_default(self):
        row = self._resolve("com.app.weekly", "2026-01-31 10:00:00",
                            user_map={"*": "month", "com.app.weekly": "week"})
        self.assertTrue(row["expire_time"].startswith("2026-02-07"), row)

    def test_unresolved_is_marked_not_guessed(self):
        """When the period cannot be resolved, leave it empty and count it -- never guess an expiry time."""
        proc = call("period_resolver.py", "--mode", "resolve",
                    "--sku", "com.app.premium", "--event-time", "2026-01-31 10:00:00")
        payload = json.loads(proc.stdout)
        self.assertIsNone(payload["resolved"][0]["expire_time"])
        self.assertEqual(payload["unresolved_count"], 1)

    def test_gen_case_puts_trial_branch_first(self):
        """In the generated SQL CASE, the trial branch must come first."""
        proc = call("period_resolver.py", "--mode", "gen-case",
                    "--time-column", "event_time", "--type-column", "sub_state",
                    "--trial-value", "try", "--trial-days", "3")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        body = proc.stdout
        trial_at = body.index("= 'try'")
        sku_trial_at = body.index(", 'trial') > 0")
        keyword_at = body.index(", 'week') > 0")
        self.assertLess(trial_at, sku_trial_at)
        self.assertLess(sku_trial_at, keyword_at)
        self.assertIn("date_add('day', 3, event_time)", body)

    def test_confirmed_trial_without_duration_stays_unknown(self):
        conventions = self.write_json("conventions.json", {
            "C9_period_source": "sku_keyword",
            "C9_trial_sku_keywords": ["trial"],
        })
        args = ["--conventions", conventions]
        proc = call("period_resolver.py", "--mode", "resolve", *args,
                    "--sku", "premium_week_trial", "--event-time", "2026-01-31")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIsNone(json.loads(proc.stdout)["resolved"][0]["expire_time"])
        proc = call("period_resolver.py", "--mode", "gen-case", *args)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(", 'trial') > 0 THEN NULL", proc.stdout)
        self.assertNotIn("date_add('day'", proc.stdout)

    def test_explicit_period_and_confirmed_fixed_days_generate_matching_rules(self):
        for convention, expected_expiry, expected_sql in (
            ({"C9_period_source": "explicit_field", "C9_period_field_map": {"30d": "month"}},
             "2026-02-28", "date_add('month', 1, event_time)"),
            ({"C9_period_source": "fixed_days", "C9_fixed_days": {"month": 30}},
             "2026-03-02", "date_add('day', 30, event_time)"),
        ):
            with self.subTest(source=convention["C9_period_source"]):
                config = self.write_json("conventions.json", convention)
                args = ["--conventions", config]
                proc = call("period_resolver.py", "--mode", "resolve", *args,
                            "--sku", "premium.monthly", "--period", "30d",
                            "--event-time", "2026-01-31")
                self.assertEqual(proc.returncode, 0, proc.stderr)
                row = json.loads(proc.stdout)["resolved"][0]
                self.assertTrue(row["expire_time"].startswith(expected_expiry), row)

                proc = call("period_resolver.py", "--mode", "gen-case", *args,
                            "--period-column", "period_key")
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn(expected_sql, proc.stdout)
                if convention["C9_period_source"] == "explicit_field":
                    self.assertIn("CAST(period_key AS varchar)", proc.stdout)


# --------------------------------------------------------------------------- #
# convention consistency check
# --------------------------------------------------------------------------- #
class TestConsistencyCheck(TempWorkspace):

    def _run(self, metrics, conventions=None, scope_id=None):
        metrics_path = self.write_json("metrics.json", metrics)
        out = os.path.join(self.work, "check.json")
        args = ["--metrics", metrics_path, "--output", out]
        if conventions is not None:
            args += ["--conventions", self.write_json("conv.json", conventions)]
        if scope_id is not None:
            args += ["--scope-id", scope_id]
        proc = call("consistency_check.py", *args)
        return proc, out

    def test_passing_check_records_exact_scope_inputs(self):
        conventions = {
            "metric_keys": {"active": "active_users"},
            "identities": [{"left": "total", "right": ["active", "inactive"]}],
        }
        for cohort_users in (7, 8):
            with self.subTest(cohort_users=cohort_users):
                counts = {"total": 10, "active_users": 5, "inactive": 5, "cohort_users": cohort_users}
                proc, _ = self._run(counts, conventions, scope_id="run-1:overall")
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(self.read_json("check.json")["checked_input"], {
                    "scope_id": "run-1:overall",
                    "counts": counts,
                    "metric_keys": conventions["metric_keys"],
                    "identities": conventions["identities"],
                })

    def test_identity_pass(self):
        proc, out = self._run(
            {"total": 100, "active": 60, "intermediate": 30, "cancelled": 10},
            {"identities": [{"name": "状态完备分区", "left": "total",
                             "right": ["active", "intermediate", "cancelled"]}]},
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(self.read_json("check.json")["passed"])

    def test_identity_fail(self):
        proc, _ = self._run(
            {"total": 100, "active": 60, "intermediate": 30, "cancelled": 5},
            {"identities": [{"name": "状态完备分区", "left": "total",
                             "right": ["active", "intermediate", "cancelled"]}]},
        )
        self.assertEqual(proc.returncode, 1)

    def test_negative_count_detected(self):
        proc, _ = self._run({"total": 100, "active": -1})
        self.assertEqual(proc.returncode, 1)

    def test_required_bound_with_missing_keys_fails(self):
        proc, _ = self._run({"订阅总数": 100, "有效订阅": 60})
        self.assertEqual(proc.returncode, 1)
        report = self.read_json("check.json")
        self.assertFalse(report["passed"])
        self.assertEqual(report["checks"]["upper_bounds"]["status"], "fail")

    def test_active_users_uses_required_total_bound(self):
        proc, _ = self._run({"total": 5, "active_users": 8, "cancelled": 2})
        self.assertEqual(proc.returncode, 1)
        self.assertFalse(self.read_json("check.json")["passed"])

    def test_active_and_unknown_counts_cannot_exceed_total(self):
        for unknown, expected in ((9, 1), (1, 0), (None, 1)):
            with self.subTest(unknown=unknown):
                proc, _ = self._run({"total": 10, "active_users": 9, "active_unknown": unknown})
                self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
                report = self.read_json("check.json")
                self.assertEqual(report["passed"], expected == 0)

        conventions = {"metric_keys": {"active_unknown": "unknown_members"}}
        proc, _ = self._run({"total": 10, "active": 8, "unknown_members": 2}, conventions)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_declared_identity_with_missing_operand_fails(self):
        proc, _ = self._run(
            {"total": 5, "active_users": 3, "cancelled": 2},
            {"identities": [{"name": "partition", "left": "total",
                             "right": ["active", "intermediate", "cancelled"]}]},
        )
        self.assertEqual(proc.returncode, 1)
        report = self.read_json("check.json")
        self.assertEqual(report["checks"]["identities"]["results"][0]["status"], "fail")

    def test_metric_keys_mapping_works(self):
        """After metric_keys is declared, localized key names should be validated too."""
        proc, _ = self._run(
            {"订阅总数": 100, "有效订阅": 60, "取消": 10},
            {"metric_keys": {"total": "订阅总数", "active": "有效订阅", "cancelled": "取消"}},
        )
        self.assertEqual(proc.returncode, 0)
        bounds = self.read_json("check.json")["checks"]["upper_bounds"]
        self.assertEqual(bounds["checked_count"], 2)
        self.assertEqual(bounds["skipped_count"], 1)


# --------------------------------------------------------------------------- #
# ratio computation
# --------------------------------------------------------------------------- #
BASE_ATOMS = {
    "revenue_total": 125000, "refund_amount": 3200,
    "revenue_d0": 30000, "revenue_d7": 88000, "revenue_d30": 140000,
    "paying_users": 4200, "active_users": 58000, "cohort_users": 61000,
    "install_count": 61000, "ad_cost": 78000,
    "acquisition_basis": "install", "cohort_scope": "install-cohort", "cost_scope": "install-cohort",
    "refund_d0": 0, "refund_d7": 200, "refund_d30": 3200,
    "cancelled": 4200, "paid_orders": 9000, "refund_orders": 320,
}


class TestUnitEconomics(TempWorkspace):

    def _run(self, atoms, expect=0):
        atoms_path = self.write_json("atoms.json", atoms)
        out = os.path.join(self.work, "ratios.json")
        proc = call("unit_economics.py", "--atoms", atoms_path, "--output", out)
        self.assertEqual(proc.returncode, expect, proc.stderr)
        return proc, self.read_json("ratios.json")

    def test_before_and_after_share_are_equivalent(self):
        """Gross (before share) and net (after share) inputs, each declaring its own
        convention, must produce bit-for-bit identical ratios.

        This is where the script was most likely to go wrong: ARPU used net revenue
        while LTV used gross revenue, so two conventions fought inside one report and
        ROI was inflated by roughly 18%.
        """
        gross = dict(BASE_ATOMS)
        gross.update({"revenue_basis": "before_share", "share_ratio": 0.85,
                      "refund_handling": "excluded"})
        _, ratios_gross = self._run(gross)

        net = dict(BASE_ATOMS, revenue_basis="after_share", refund_handling="negative",
                   revenue_total=103530, refund_amount=2720, revenue_d0=25500,
                   revenue_d7=74630, revenue_d30=116280)
        _, ratios_net = self._run(net)

        for key in ("net_revenue", "arpu_cohort", "ltv_d0", "ltv_d7", "ltv_d30", "roi_d30_by_install"):
            self.assertEqual(ratios_gross[key], ratios_net[key], key)

    def test_ltv_uses_same_basis_as_arpu(self):
        """LTV must share ARPU's basis: both are converted by the revenue-share ratio."""
        atoms = dict(BASE_ATOMS)
        atoms.update({"revenue_basis": "before_share", "share_ratio": 0.85,
                      "refund_handling": "excluded"})
        _, ratios = self._run(atoms)
        self.assertAlmostEqual(ratios["ltv_d30"], 116280 / 61000, places=4)
        self.assertAlmostEqual(ratios["roi_d30_by_install"], 116280 / 78000, places=4)

    def test_unconfirmed_c7_withholds_net_metrics_but_preserves_cac(self):
        basis = dict(BASE_ATOMS, revenue_basis="after_share", refund_handling="negative",
                     ltv_curve_scope=BASE_ATOMS["cohort_scope"],
                     ltv_curve=[{"day": 0, "ltv": 2.0}])
        for field, value in (
            ("revenue_basis", None), ("refund_handling", None), ("share_ratio", 1.2),
        ):
            with self.subTest(field=field):
                atoms = dict(basis)
                if field == "share_ratio":
                    atoms["revenue_basis"] = "before_share"
                atoms[field] = value
                _, ratios = self._run(atoms)
                self.assertIn(field, ratios["_notes"])
                for metric in ("net_revenue", "arpu_cohort", "arppu", "ltv_d30",
                               "roi_d30", "payback_days"):
                    self.assertIsNone(ratios[metric], metric)
                self.assertAlmostEqual(ratios["cac_aligned"], 78000 / 61000, places=4)

    def test_refund_negative_is_not_double_subtracted(self):
        """refund_handling=negative means refunds are already booked as negative revenue and must not be subtracted again."""
        atoms = dict(BASE_ATOMS)
        atoms.update({"revenue_basis": "after_share", "refund_handling": "negative"})
        _, ratios = self._run(atoms)
        self.assertEqual(ratios["net_revenue"], 125000)

    def test_payback_exact_from_curve(self):
        """With a daily curve, the payback period is the first day where LTV >= CAC (the crude version can never return 7)."""
        atoms = dict(BASE_ATOMS)
        atoms.update({"revenue_basis": "after_share", "refund_handling": "negative",
                      "ltv_curve_scope": atoms["cohort_scope"],
                      "revenue_d0": 0, "revenue_d7": (7 * 0.2) * atoms["cohort_users"],
                      "ltv_curve": [{"day": day, "ltv": day * 0.2} for day in range(8)]})
        _, ratios = self._run(atoms)
        self.assertEqual(ratios["payback_days"], 7)
        self.assertNotIn("payback_days", ratios["_notes"])

    def test_payback_crude_is_labelled(self):
        """Window observations with earlier gaps give an upper bound on the payback day."""
        atoms = dict(BASE_ATOMS)
        atoms.update({"revenue_basis": "before_share", "share_ratio": 0.85,
                      "refund_handling": "excluded"})
        _, ratios = self._run(atoms)
        self.assertEqual(ratios["payback_days"], 30)
        self.assertIn("粗估", ratios["_notes"]["payback_days"])

    def test_payback_uses_d30_with_sparse_or_complete_observations(self):
        atoms = dict(BASE_ATOMS, revenue_basis="after_share", refund_handling="negative",
                     cohort_users=100, install_count=100, ad_cost=100, revenue_d30=120,
                     revenue_d0=0, revenue_d7=80,
                     ltv_curve_scope=BASE_ATOMS["cohort_scope"])
        for day, value in ((1, 0.2), (45, 1.4)):
            with self.subTest(day=day):
                atoms["ltv_curve"] = [{"day": 0, "ltv": 0}, {"day": day, "ltv": value}]
                _, ratios = self._run(atoms)
                self.assertEqual(ratios["roi_d30"], 1.2)
                self.assertEqual(ratios["payback_days"], 30)
                self.assertIn("粗估上界", ratios["_notes"]["payback_days"])

        atoms["ltv_curve"] = [{"day": day, "ltv": 0.8 if day else 0} for day in range(30)]
        _, ratios = self._run(atoms)
        self.assertEqual(ratios["payback_days"], 30)
        self.assertNotIn("payback_days", ratios["_notes"])

    def test_earlier_window_crossing_survives_later_refunds(self):
        atoms = dict(BASE_ATOMS, revenue_basis="after_share", refund_handling="negative",
                     cohort_users=100, install_count=100, ad_cost=100, revenue_d0=0,
                     revenue_d7=120, ltv_curve_scope=BASE_ATOMS["cohort_scope"])
        for revenue_d30 in (None, 90, 140):
            with self.subTest(revenue_d30=revenue_d30):
                _, ratios = self._run(dict(atoms, revenue_d30=revenue_d30))
                self.assertEqual(ratios["roi_d7"], 1.2)
                self.assertEqual(ratios["payback_days"], 7)
                self.assertIn("粗估上界", ratios["_notes"]["payback_days"])

        _, ratios = self._run(dict(atoms, revenue_d30=140, ltv_curve=[{"day": 7, "ltv": 1.1}]))
        self.assertIsNone(ratios["payback_days"])
        self.assertIn("D7", ratios["_notes"]["payback_days"])

    def test_conflicting_d30_observations_withhold_payback(self):
        atoms = dict(BASE_ATOMS, revenue_basis="after_share", refund_handling="negative",
                     cohort_users=100, install_count=100, ad_cost=100, revenue_d30=120,
                     revenue_d0=0, revenue_d7=80,
                     ltv_curve_scope=BASE_ATOMS["cohort_scope"],
                     ltv_curve=[{"day": 0, "ltv": 0}, {"day": 30, "ltv": 0.8}])
        _, ratios = self._run(atoms)
        self.assertIsNone(ratios["payback_days"])
        self.assertIn("不一致", ratios["_notes"]["payback_days"])
        self.assertEqual(ratios["roi_d30"], 1.2)

        atoms["ltv_curve"][-1]["ltv"] = 1.2
        _, ratios = self._run(atoms)
        self.assertEqual(ratios["payback_days"], 30)
        self.assertIn("粗估上界", ratios["_notes"]["payback_days"])

    def test_roi_and_payback_require_matched_acquisition_population(self):
        atoms = dict(BASE_ATOMS, revenue_basis="after_share", refund_handling="negative",
                     revenue_d0=None, revenue_d7=None, revenue_d30=90,
                     ad_cost=100, cohort_users=100, install_count=200)
        _, ratios = self._run(atoms)
        self.assertIsNone(ratios["roi_d30_by_install"])
        self.assertIsNone(ratios["payback_days"])

        atoms["install_count"] = 100
        _, ratios = self._run(atoms)
        self.assertEqual(ratios["roi_d30_by_install"], 0.9)
        self.assertIsNone(ratios["payback_days"])

        atoms["cost_scope"] = "another-install-cohort"
        _, ratios = self._run(atoms)
        self.assertIsNone(ratios["roi_d30_by_install"])
        self.assertIsNone(ratios["payback_days"])

    def test_excluded_refunds_require_the_matching_window(self):
        atoms = dict(BASE_ATOMS, revenue_basis="after_share", refund_handling="excluded",
                     revenue_total=100, revenue_d0=None, revenue_d7=None, revenue_d30=100,
                     refund_amount=20, refund_d30=20, cohort_users=10, install_count=10, ad_cost=90)
        _, ratios = self._run(atoms)
        self.assertEqual(ratios["arpu_cohort"], 8)
        self.assertEqual(ratios["ltv_d30"], 8)
        self.assertEqual(ratios["roi_d30_by_install"], 0.8889)
        self.assertIsNone(ratios["payback_days"])

        del atoms["refund_d30"]
        _, ratios = self._run(atoms)
        self.assertIsNone(ratios["ltv_d30"])
        self.assertIsNone(ratios["roi_d30"])
        self.assertIsNone(ratios["payback_days"])

    def test_missing_denominator_yields_null_not_zero(self):
        """Uncomputable is null, not 0 -- 0 would be read as "there genuinely is none"."""
        atoms = {"revenue_basis": "after_share", "revenue_total": 1000}
        _, ratios = self._run(atoms)
        self.assertIsNone(ratios["arppu"])
        self.assertIsNone(ratios["arpu_active"])

    def test_missing_atoms_are_warned_on_stderr(self):
        """Missing fields must be called out, otherwise ratios silently become null while the step still reports success."""
        atoms = {"cohort_users": 61000, "ad_cost": 78000, "install_count": 90000}
        proc, _ = self._run(atoms)
        self.assertIn("输入里没有这些原子字段", proc.stderr)


# --------------------------------------------------------------------------- #
# renewal ordinal normalization
# --------------------------------------------------------------------------- #
class TestRenewalOrdinal(TempWorkspace):

    def test_includes_first_normalization(self):
        users = {"u1": [{"time": "2026-01-01 10:00:00", "type": "subscribe"},
                        {"time": "2026-01-08 10:00:00", "type": "renew"},
                        {"time": "2026-01-15 10:00:00", "type": "renew"}]}
        path = self.write_json("events.json", users)
        proc = call("renewal_ordinal.py", "--events", path, "--includes-first", "true")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        ordinals = [event["renewal_ordinal"]
                    for event in payload["normalized"]["u1"]["events"]]
        self.assertEqual(ordinals, [None, 1, 2])


    def test_only_renewals_advance_ordinal(self):
        events = [
            {"time": "2026-01-01", "type": "subscribe"},
            {"time": "2026-01-08", "type": "billing_retry"},
            {"time": "2026-01-09", "type": "renew"},
            {"time": "2026-01-10", "type": "cancel"},
            {"time": "2026-01-16", "type": "renew"},
        ]
        path = self.write_json("events.json", {"u1": events})
        for includes_first, expected_raw in (
            ("true", [1, None, 2, None, 3]),
            ("false", [None, None, 1, None, 2]),
        ):
            with self.subTest(includes_first=includes_first):
                proc = call("renewal_ordinal.py", "--events", path, "--includes-first", includes_first)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                result = json.loads(proc.stdout)["normalized"]["u1"]
                self.assertEqual(result["renewal_count"], 2)
                self.assertEqual([event["raw_ordinal"] for event in result["events"]], expected_raw)
                self.assertEqual(
                    [event["renewal_ordinal"] for event in result["events"]],
                    [None, None, 1, None, 2],
                )


# --------------------------------------------------------------------------- #
# knee point detection
# --------------------------------------------------------------------------- #
class TestCurveKnee(TempWorkspace):

    def test_knee_detected(self):
        path = self.write_json("curve.json", {"points": [
            {"seq": 1, "retention": 1.0}, {"seq": 2, "retention": 0.62},
            {"seq": 3, "retention": 0.48}, {"seq": 4, "retention": 0.44},
            {"seq": 5, "retention": 0.43}]})
        proc = call("curve_knee.py", "--input", path, "--x-col", "seq",
                    "--y-col", "retention")
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["detected"])
        self.assertEqual(payload["knee"]["knee_x"], 2.0)

    def test_straight_curves_have_no_knee(self):
        for rates in ((0.8, 0.8, 0.8), (0.8, 0.6, 0.4), (80, 60, 40)):
            with self.subTest(rates=rates):
                path = self.write_json("curve.json", [
                    {"seq": seq, "retention": rate} for seq, rate in enumerate(rates, 1)
                ])
                proc = call("curve_knee.py", "--input", path, "--x-col", "seq", "--y-col", "retention")
                self.assertEqual(proc.returncode, 0, proc.stderr)
                result = json.loads(proc.stdout)
                self.assertFalse(result["detected"])
                self.assertEqual(result["point_count"], 3)

    def test_too_few_points(self):
        path = self.write_json("curve.json", {"points": [{"seq": 1, "retention": 1.0}]})
        proc = call("curve_knee.py", "--input", path, "--x-col", "seq",
                    "--y-col", "retention")
        self.assertFalse(json.loads(proc.stdout)["detected"])


# --------------------------------------------------------------------------- #
# state machine oracle
# --------------------------------------------------------------------------- #
FULL_CONVENTIONS = {
    "C1_cancel_semantics": "until_period_end",
    "C2_active_definition": "not_expired",
    "C2_as_of_basis": "observation_point",
    "C4_trial_counts_as_active": True,
    "C9_period_source": "sku_keyword",
}

PATTERN1_EVENTS = {
    "user_future_cancel": [
        {"time": "2026-01-20 10:00:00", "type": "subscribe", "sku": "app.monthly"},
        {"time": "2026-03-15 10:00:00", "type": "cancel", "sku": "app.monthly"},
    ],
    "user_clean": [
        {"time": "2026-01-15 10:00:00", "type": "subscribe", "sku": "app.monthly"},
    ],
}


class TestStateMachineOracle(TempWorkspace):

    def _run(self, events, conventions, as_of, expect=0):
        events_path = self.write_json("events.json", events)
        conv_path = self.write_json("conventions.json", conventions)
        out = os.path.join(self.work, "state.json")
        proc = call("state_machine_reference.py", "--events", events_path,
                    "--conventions", conv_path, "--as-of", as_of, "--output", out)
        self.assertEqual(proc.returncode, expect, proc.stdout + proc.stderr)
        return proc, out

    def test_refuses_to_run_without_full_conventions(self):
        """With incomplete conventions it must refuse to run -- filling in defaults would report a false mismatch."""
        _, out = self._run(PATTERN1_EVENTS,
                           {"C1_cancel_semantics": "until_period_end"},
                           "2026-02-01", expect=2)
        self.assertFalse(os.path.exists(out))

    def test_rejects_invalid_convention_value(self):
        broken = dict(FULL_CONVENTIONS)
        broken["C2_active_definition"] = "whatever"
        self._run(PATTERN1_EVENTS, broken, "2026-02-01", expect=2)

    def test_pattern1_truncates_future_cancellation(self):
        conventions = dict(FULL_CONVENTIONS, C1_cancel_semantics="immediate")
        self._run(PATTERN1_EVENTS, conventions, "2026-02-01")
        state = self.read_json("state.json")["user_states"]["user_future_cancel"]
        self.assertTrue(state["active"])
        self.assertFalse(state["cancelled"])

        conventions["C2_as_of_basis"] = "today"
        proc, _ = self._run(PATTERN1_EVENTS, conventions, "2026-02-01")
        state = self.read_json("state.json")["user_states"]["user_future_cancel"]
        self.assertFalse(state["active"])
        self.assertTrue(state["cancelled"])
        self.assertIn("C2_as_of_basis=today", proc.stdout)

    def test_active_and_cancelled_overlap_until_entitlement_ends(self):
        conventions = dict(FULL_CONVENTIONS)
        del conventions["C4_trial_counts_as_active"]
        events = {"u1": [
            {"time": "2026-01-01", "type": "subscribe", "sku": "app.monthly"},
            {"time": "2026-01-20", "type": "cancel"},
        ]}
        self._run(events, conventions, "2026-01-25")
        report = self.read_json("state.json")
        state = report["user_states"]["u1"]
        self.assertEqual(state["state"], "cancelled_in_service")
        self.assertTrue(state["active"])
        self.assertTrue(state["cancelled"])

        self._run(events, conventions, "2026-02-01")
        state = self.read_json("state.json")["user_states"]["u1"]
        self.assertFalse(state["active"])
        self.assertTrue(state["cancelled"])

    def test_grace_uses_confirmed_boundary_or_stays_unknown(self):
        conventions = dict(FULL_CONVENTIONS, C1_cancel_semantics="grace_period")
        initial = [
            {"time": "2026-01-01", "type": "subscribe", "sku": "app.monthly"},
            {"time": "2026-01-20", "type": "cancel"},
        ]
        histories = {
            "verified_grace": initial + [
                {"time": "2026-02-01", "type": "billing_retry", "grace_end": "2026-02-08"},
            ],
            "unknown_grace": initial + [{"time": "2026-02-01", "type": "billing_retry"}],
        }
        self._run(histories, conventions, "2026-02-03")
        states = self.read_json("state.json")["user_states"]
        self.assertTrue(states["verified_grace"]["active"])
        self.assertTrue(states["verified_grace"]["cancelled"])
        self.assertIsNone(states["unknown_grace"]["active"])

        self._run(histories, conventions, "2026-02-08")
        states = self.read_json("state.json")["user_states"]
        self.assertFalse(states["verified_grace"]["active"])

    def test_paid_not_refunded_requires_billing_evidence(self):
        conventions = dict(FULL_CONVENTIONS, C2_active_definition="paid_not_refunded")
        start = {"time": "2026-01-10", "type": "subscribe", "sku": "app.monthly"}
        payment = {"time": "2026-01-11", "type": "payment"}
        histories = {
            "paid": [{**start, "paid": True, "refunded": False}],
            "refunded": [start, payment, {"time": "2026-01-15", "type": "refund"}],
            "subscription_without_payment": [start],
            "unconfirmed_refund_status": [start, payment],
        }
        self._run(histories, conventions, "2026-02-01")
        states = self.read_json("state.json")["user_states"]
        self.assertTrue(states["paid"]["active"])
        self.assertEqual(states["refunded"]["state"], "refunded")
        self.assertFalse(states["refunded"]["active"])
        self.assertIsNone(states["subscription_without_payment"]["active"])
        self.assertIsNone(states["unconfirmed_refund_status"]["active"])

        conventions["C2_refund_history_complete"] = True
        self._run(histories, conventions, "2026-02-01")
        states = self.read_json("state.json")["user_states"]
        self.assertTrue(states["unconfirmed_refund_status"]["active"])
        self.assertIsNone(states["subscription_without_payment"]["active"])

    def test_snapshots_do_not_renew_or_assume_access(self):
        conventions = dict(FULL_CONVENTIONS, C3_state_mapping={"subscribed": "active"})
        snapshot = {"time": "2026-01-28", "type": "snapshot",
                    "state": "subscribed", "sku": "app.monthly"}
        start = {"time": "2026-01-01", "type": "subscribe", "sku": "app.monthly"}
        self._run({
            "snapshot_after_start": [start, snapshot],
            "snapshot_only": [snapshot],
            "snapshot_with_verified_end": [{**snapshot, "entitlement_end": "2026-03-01"}],
        }, conventions, "2026-02-15")
        states = self.read_json("state.json")["user_states"]
        self.assertFalse(states["snapshot_after_start"]["active"])
        self.assertEqual(states["snapshot_after_start"]["tracked_state"], "active")
        self.assertIsNone(states["snapshot_only"]["active"])
        self.assertTrue(states["snapshot_with_verified_end"]["active"])

    def test_latest_verified_entitlement_observation_wins(self):
        self._run({
            "later_flag": [
                {"time": "2026-01-01", "type": "subscribe", "entitlement_end": "2026-01-20"},
                {"time": "2026-01-24", "type": "snapshot", "entitlement_active": True},
            ],
            "later_end": [
                {"time": "2026-01-20", "type": "snapshot", "entitlement_active": False},
                {"time": "2026-01-24", "type": "snapshot", "entitlement_end": "2026-02-01"},
            ],
            "same_row_bound": [
                {"time": "2026-01-20", "type": "snapshot",
                 "entitlement_active": True, "entitlement_end": "2026-01-25"},
            ],
        }, FULL_CONVENTIONS, "2026-01-25")
        states = self.read_json("state.json")["user_states"]
        self.assertTrue(states["later_flag"]["active"])
        self.assertTrue(states["later_end"]["active"])
        self.assertFalse(states["same_row_bound"]["active"])

    def test_unknown_state_keeps_default_stdout_valid_json(self):
        conventions = dict(FULL_CONVENTIONS, C3_state_mapping={"subscribed": "active"})
        events = self.write_json("events.json", {
            "u1": [{"time": "2026-01-20", "type": "snapshot", "state": "subscribed"}],
        })
        config = self.write_json("conventions.json", conventions)
        proc = call("state_machine_reference.py", "--events", events, "--conventions", config,
                    "--as-of", "2026-01-25")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIsNone(json.loads(proc.stdout)["user_states"]["u1"]["active"])
        self.assertIn("unknown", proc.stderr)

    def test_mapped_intermediate_state_preserves_access_evidence(self):
        conventions = dict(FULL_CONVENTIONS, C3_state_mapping={"paused": "intermediate"})
        start = {"time": "2026-01-01", "type": "subscribe", "sku": "app.monthly"}
        pause = {"time": "2026-01-20", "type": "snapshot", "state": None, "sub_state": "paused"}
        self._run({
            "unknown": [start, pause],
            "no_access": [start, {**pause, "entitlement_active": False}],
            "has_access": [start, {**pause, "entitlement_active": True}],
        }, conventions, "2026-01-25")
        states = self.read_json("state.json")["user_states"]
        for state in states.values():
            self.assertEqual(state["state"], "intermediate")
            self.assertEqual(state["tracked_state"], "intermediate")
        self.assertIsNone(states["unknown"]["active"])
        self.assertFalse(states["no_access"]["active"])
        self.assertTrue(states["has_access"]["active"])

    def test_trial_snapshot_requires_an_actual_trial_anchor(self):
        conventions = dict(FULL_CONVENTIONS, C9_trial_values=["in_trial"], C9_trial_days=7)
        start = {"time": "2026-01-01", "type": "subscribe", "sku": "app.monthly"}
        self._run({
            "snapshot": [start, {"time": "2026-01-02", "type": "snapshot", "state": "in_trial"}],
            "trial_event": [{"time": "2026-01-02", "type": "trial", "state": "in_trial"}],
        }, conventions, "2026-01-04")
        states = self.read_json("state.json")["user_states"]
        self.assertIsNone(states["snapshot"]["active"])
        self.assertTrue(states["trial_event"]["active"])


# --------------------------------------------------------------------------- #
# report placeholder residue gate
# --------------------------------------------------------------------------- #
class TestReportResidue(TempWorkspace):

    def test_unfilled_template_fails(self):
        """An unsubstituted template must make the gate fail -- it used to grep for `{{` and always pass."""
        report = os.path.join(self.work, "report.md")
        shutil.copyfile(TEMPLATE, report)
        proc = call("check_report_residue.py", "--template", TEMPLATE,
                    "--report", report)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("FAIL", proc.stdout)

    def test_filled_report_passes(self):
        import re
        with open(TEMPLATE, "r", encoding="utf-8") as handle:
            text = handle.read()
        text = re.sub(r"\{\{[^{}\n]+\}\}|\{[^{}\n]+\}", "已填", text)
        report = os.path.join(self.work, "report.md")
        with open(report, "w", encoding="utf-8") as handle:
            handle.write(text)
        proc = call("check_report_residue.py", "--template", TEMPLATE,
                    "--report", report)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_only_long_placeholder_left_fails(self):
        token = "{The complete atomic field values behind each metric, so that every ratio can be recomputed by hand}"
        with open(TEMPLATE, "r", encoding="utf-8") as handle:
            self.assertIn(token, handle.read())
        report = os.path.join(self.work, "report.md")
        with open(report, "w", encoding="utf-8") as handle:
            handle.write("## Appendix\n\n" + token)
        proc = call("check_report_residue.py", "--template", TEMPLATE, "--report", report)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn(token, proc.stdout)

    def test_code_and_sql_parameter_literals_ignored(self):
        report = os.path.join(self.work, "report.md")
        example = (
            "Query parameter `${value}`.\n\n"
            "  ```sql\nSELECT ${value}, {value}\n  ```\n\n"
            "~~~~text\n{value}\n~~~\n{value}\n~~~~\n"
        )
        with open(report, "w", encoding="utf-8") as handle:
            handle.write(example)
        proc = call("check_report_residue.py", "--template", TEMPLATE, "--report", report)
        self.assertEqual(proc.returncode, 0, proc.stdout)

        with open(report, "a", encoding="utf-8") as handle:
            handle.write("\n{value}\n")
        proc = call("check_report_residue.py", "--template", TEMPLATE, "--report", report)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("{value} × 1", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
