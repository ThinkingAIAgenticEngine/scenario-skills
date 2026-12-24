"""Offline regressions. Run with python3 -B scripts/test_fragmentation.py."""
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import build_queries as sql
from generate_report import (PROBLEM_SERVER, PROBLEM_USER_PROPERTY, UNRESOLVED,
                             build_report, render_markdown, sequence_files, sequence_name)
from validate_results import validate_results

ROOT = Path(__file__).resolve().parent.parent


def fixture(name):
    return json.loads((ROOT / "assets" / "examples" / (name + ".json")).read_text(encoding="utf-8"))


def one_pair():
    data = fixture("results")
    for key in ("split_rows", "cause_checks", "pair_timing"):
        data[key] = data[key][:1]
    data["server_missing_rows"] = data["server_missing_rows"][:1]
    return data


class QueryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE events ("$part_date", "$part_event", "#lib", "#data_source",
                "#device_id", "#account_id", "#distinct_id", "#user_id", "#event_time");
            CREATE TABLE profiles ("#account_id", "#distinct_id", "#user_id", "#reg_time", "#active_time");
        """)
        self.config = sql.validate_config(dict(fixture("recheck-config"), event_table="events", user_table="profiles"))

    def rows(self, query):
        # SQLite stores these fixed-width local timestamps as text.
        return [dict(row) for row in self.db.execute(query.replace("TIMESTAMP '", "'"))]

    def event(self, name, time, lib, source, did=None):
        self.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?)",
                        (time[:10], name, lib, source, "dv", "a", did, 1, time))

    def test_detection_requires_distinct_users_and_strict_cutoff(self):
        self.event("both", "2026-10-20 13:00:00.000000", "Java", "Server", "d")
        self.db.execute("INSERT INTO profiles VALUES ('a',NULL,1,'2026-10-20 12:00:00.000001',NULL)")
        self.db.execute("INSERT INTO profiles VALUES (NULL,'d',1,NULL,NULL)")
        query = sql.detection_sql(self.config)
        self.assertEqual(self.rows(query), [])
        self.db.execute('UPDATE profiles SET "#user_id"=2 WHERE "#distinct_id" IS NOT NULL')
        self.assertEqual(len(self.rows(query)), 1)
        self.db.execute('UPDATE profiles SET "#reg_time"=?', ("2026-10-20 12:00:00.000000",))
        self.assertEqual(self.rows(query), [])
        self.config["check_mode"] = "initial"
        self.assertEqual(len(self.rows(sql.detection_sql(self.config))), 1)

    def test_audit_includes_unlabelled_sources_and_only_post_fix_events(self):
        self.event("before", "2026-10-20 11:59:59.999999", "Java", "Server")
        self.event("equal", "2026-10-20 12:00:00.000000", "Java", "Server")
        self.event("after", "2026-10-20 12:00:00.000001", "Java", "Server")
        self.event("api", "2026-10-20 12:30:00.000000", None, "Restful_API")
        self.event("tool", "2026-10-20 12:40:00.000000", "", "Import_Tools")
        self.event("client", "2026-10-20 12:45:00.000000", "Android", "Client")
        rows = self.rows(sql.server_audit_sql(self.config))
        self.assertEqual({row["event_name"] for row in rows}, {"after", "api", "tool"})
        validate_results(dict(fixture("recheck-no-split"), server_missing_rows=rows))
        self.config.update(server_lib_values=[], server_data_sources=["Restful_API"])
        query = sql.server_audit_sql(sql.validate_config(self.config))
        self.assertNotIn("IN ()", query)
        self.assertEqual({row["event_name"] for row in self.rows(query)}, {"api", "tool"})

    def test_coverage_requires_account_after_fix_within_window(self):
        query = sql.coverage_sql(self.config)
        self.event("at", "2026-10-20 12:00:00.000000", "Java", "Server")
        self.event("late", "2026-10-28 00:00:00.000000", "Java", "Server")
        self.event("guest", "2026-10-21 12:00:00.000000", "Android", "Client")
        self.db.execute("UPDATE events SET \"#account_id\"=NULL WHERE \"$part_event\"='guest'")
        self.assertEqual(self.rows(query), [{"post_fix_account_events": 0}])
        self.event("after", "2026-10-20 12:00:00.000001", "Java", "Server")
        self.assertEqual(self.rows(query), [{"post_fix_account_events": 1}])

    def test_history_outside_window_and_exact_time(self):
        when = "2026-10-03 10:00:00.000000"
        self.event("past", when, "OldSDK", "Archive")
        self.event("later", "2026-10-03 10:00:00.000001", "OldSDK", "Archive")
        config = dict(self.config, check_mode="initial")
        events = self.rows(sql.cause_sql(config, "a", when))
        self.assertEqual([e["event_name"] for e in events], ["past"])
        self.assertEqual(events[0]["data_source"], "Archive")

    def test_pair_timing_uses_separate_id_columns(self):
        self.event("both", "2026-10-20 13:00:00.000000", "Java", "Server", "d||1")
        rows = self.rows(sql.pair_timing_sql(self.config, [{"account_id": "a", "distinct_id": "d||1"}]))
        self.assertEqual((rows[0]["account_id"], rows[0]["distinct_id"]), ("a", "d||1"))


class EvidenceTests(unittest.TestCase):
    def test_historical_library_is_unresolved_until_confirmed(self):
        data = one_pair()
        data["server_missing_rows"] = []
        registered = "2026-09-30 10:00:00.000"
        data["split_rows"][0]["acc_side_reg_time"] = registered
        data["cause_checks"][0]["events"][0].update(lib="OldSDK", event_time=registered)
        report = build_report(data)
        self.assertEqual(report["findings"][0]["problem_type"], UNRESOLVED)
        self.assertEqual(report["summary"]["client_excluded_users"], 0)
        data["historical_server_lib_values"] = ["OldSDK"]
        self.assertEqual(build_report(data)["findings"][0]["problem_type"], PROBLEM_SERVER)

    def test_client_only_window(self):
        data = dict(one_pair(), server_lib_values=[], server_audit_skip=True, client_lib_values=["Android"],
                    server_missing_rows=[])
        data["cause_checks"][0]["events"][0]["lib"] = "Android"
        sql.validate_config(data)
        validate_results(data, require_causes=False)
        report = build_report(data)
        self.assertEqual(report["summary"]["client_excluded_users"], 1)
        self.assertEqual(report["summary"]["confirmed_split_users"], 1)
        self.assertEqual(report["status"], "SUCCESS")
        self.assertNotIn("ID 绑定无问题", render_markdown(report))
        self.assertIsNone(report["summary"]["server_missing_event_count"])
        self.assertIn("无服务端事件数据，审计不适用", render_markdown(report))
        self.assertNotIn("未发现服务端事件访客 ID 缺失", render_markdown(report))
        with self.assertRaises(ValueError):
            validate_results(dict(data, server_missing_rows=fixture("results")["server_missing_rows"]))

    def test_excluded_attribution_still_counts_as_split(self):
        data = fixture("results")
        for key in ("split_rows", "cause_checks", "pair_timing"):
            data[key] = data[key][-1:]
        data.update(server_missing_rows=[], check_mode="recheck", fix_time="2026-10-02 10:00:00",
                    post_fix_account_events=1)
        report = build_report(data)
        self.assertFalse(report["findings"])
        self.assertEqual(report["summary"]["confirmed_split_pairs"], 1)
        self.assertIn("发现 1 个割裂账号", render_markdown(report))
        self.assertNotIn("ID 绑定无问题", render_markdown(report))

    def test_recheck_without_coverage_is_not_healthy(self):
        data = fixture("recheck-no-split")
        self.assertEqual(build_report(data)["status"], "EMPTY")
        data["post_fix_account_events"] = 0
        report = build_report(data)
        self.assertEqual(report["status"], "INSUFFICIENT_DATA")
        self.assertIn("暂无足够数据验证修复效果", render_markdown(report))
        self.assertNotIn("ID 绑定无问题", render_markdown(report))
        del data["post_fix_account_events"]
        with self.assertRaisesRegex(ValueError, "post_fix_account_events"):
            validate_results(data)

    def test_server_evidence_must_agree_with_window_audit(self):
        data = dict(one_pair(), server_missing_rows=[])
        with self.assertRaisesRegex(ValueError, "missing from audit"):
            validate_results(data)
        data.update(server_audit_skip=True, server_lib_values=[])
        data["cause_checks"][0]["events"][0].update(lib=None, data_source="Restful_API")
        with self.assertRaisesRegex(ValueError, "skipped audit"):
            validate_results(data)
        data["cause_checks"][0]["events"][0]["lib"] = "Android"
        data["client_lib_values"] = ["Android"]
        with self.assertRaisesRegex(ValueError, "conflicting"):
            validate_results(data)

    def test_invalid_time_order_does_not_assign_a_scenario(self):
        data = one_pair()
        timing = data["pair_timing"][0]
        timing["co_occur_first_time"] = "2026-10-03 08:00:00"
        self.assertIn("时序异常", render_markdown(build_report(data)))
        timing["co_occur_first_time"] = timing["aid_solo_first_time"]
        self.assertIn("未判定", render_markdown(build_report(data)))
        timing["did_solo_first_time"] = "2026-10-28 12:00:00"
        with self.assertRaisesRegex(ValueError, "outside"):
            validate_results(data)

    def test_duplicate_and_out_of_window_audit_groups_fail(self):
        data = one_pair()
        row = data["server_missing_rows"][0]
        data["server_missing_rows"].append(dict(row, missing_event_count=2))
        with self.assertRaisesRegex(ValueError, "duplicate server"):
            validate_results(data)
        data["server_missing_rows"][1]["device_id"] = "different"
        validate_results(data)
        data["device_id_column"] = None
        with self.assertRaisesRegex(ValueError, "duplicate server"):
            validate_results(data)
        data = fixture("recheck-no-split")
        data["server_missing_rows"] = [dict(row, first_missing_time="2026-12-01 10:00:00",
                                             last_missing_time="2026-12-01 11:00:00")]
        with self.assertRaisesRegex(ValueError, "outside"):
            validate_results(data)

    def test_empty_event_batch_requires_direct_property_evidence(self):
        data = fixture("results")
        report = build_report(data)
        found = {row["account_id"]: row["problem_type"] for row in report["findings"]}
        self.assertEqual(found["a2"], PROBLEM_USER_PROPERTY)
        self.assertEqual(found["a4"], UNRESOLVED)
        self.assertEqual(found["a5"], PROBLEM_SERVER)
        self.assertEqual(report["summary"]["unresolved_users"], 1)
        data["cause_checks"][1]["property_evidence"]["user_id"] = 999
        with self.assertRaises(ValueError):
            build_report(data)

    def test_same_user_and_bad_evidence_fail_closed(self):
        for case in ("user", "time", "account", "missing", "timing", "user_id"):
            with self.subTest(case=case), self.assertRaises(ValueError):
                data = one_pair()
                event = data["cause_checks"][0]["events"][0]
                if case == "user":
                    data["split_rows"][0]["dis_side_user_id"] = "101"
                elif case == "time":
                    event["event_time"] = "2026-10-03 10:00:00.001"
                elif case == "account":
                    event["account_id"] = "different"
                elif case == "missing":
                    del event["distinct_id"]
                elif case == "timing":
                    del data["pair_timing"][0]["co_occur_first_time"]
                else:
                    event["user_id"] = 999
                validate_results(data)

    def test_recheck_rejects_old_results(self):
        with self.assertRaises(ValueError):
            validate_results(dict(one_pair(), check_mode="recheck", fix_time="2026-10-03 10:00:00", post_fix_account_events=1))
        with self.assertRaises(ValueError):
            validate_results(dict(fixture("recheck-no-split"), server_missing_rows=fixture("results")["server_missing_rows"]))

    def test_empty_recheck_preserves_audit_and_device_limit(self):
        data = fixture("recheck-no-split")
        data["device_id_column"] = None
        data["server_missing_rows"].append(dict(event_name="login", lib=None, data_source="Restful_API",
                                                missing_event_count=1, first_missing_time="2026-10-20 12:00:00.001",
                                                last_missing_time="2026-10-20 12:00:00.001"))
        report = build_report(data)
        self.assertEqual(report["status"], "EMPTY")
        self.assertIsNone(report["summary"]["affected_device_count"])
        self.assertIn("getDistinctId", render_markdown(report))
        self.assertIn("设备字段不可用", render_markdown(report))
        self.assertFalse(list(sequence_files(report)))
        with self.assertRaises(ValueError):
            sql.validate_config(dict(fixture("recheck-config"), fix_time="2026-10-29 12:00:00"))

    def test_multiple_ids_share_one_query(self):
        data = one_pair()
        data["split_rows"].append(dict(data["split_rows"][0], distinct_id="d'2", dis_side_user_id=211))
        data["pair_timing"].append(dict(data["pair_timing"][0], distinct_id="d'2"))
        files = list(sequence_files(build_report(data)))
        self.assertEqual(len(files), 1)
        self.assertIn("'d''2'", files[0][1])
        self.assertNotIn("/", sequence_name("acct/with/slash"))
        self.assertNotIn("入库顺序）", render_markdown(build_report(data)))

    def test_output_requires_only_final_accounts_and_exact_sql(self):
        def run(script, *arguments, success=True):
            process = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / script), *arguments],
                                     text=True, capture_output=True)
            self.assertEqual(process.returncode, 0 if success else 1, process.stdout + process.stderr)
            if not success:
                self.assertEqual(json.loads(process.stdout)["checks"][-1]["check"], "sequences_generated")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            src = ROOT / "assets/examples/results.json"
            outputs = (src, dest / "report.json", dest / "report.md")
            run("generate_report.py", "--input", src, "--output-json", outputs[1], "--output-md", outputs[2])
            run("validate_output.py", *outputs)
            seq = dest / "sequences"
            self.assertEqual(sorted(p.stem for p in seq.iterdir()), ["a1", "a2", "a3", "a4", "a5"])
            (seq / "a6.sql").write_text("extra")
            run("validate_output.py", *outputs, success=False)
            (seq / "a6.sql").unlink()
            (seq / "a1.sql").write_text("")
            run("validate_output.py", *outputs, success=False)
            (seq / "a1.sql").write_text((seq / "a2.sql").read_text())
            run("validate_output.py", *outputs, success=False)


if __name__ == "__main__":
    unittest.main()
