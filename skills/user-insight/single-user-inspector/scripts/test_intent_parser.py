import unittest
from datetime import datetime

from intent_parser import parse_query


class PropertyLookupTests(unittest.TestCase):
    def test_current_and_dated_rank(self):
        query = (
            "请用 single-user-inspector 查一下测试项目（项目 1）中用户 ID（#user_id）"
            "为 1543994597988896768 的用户，rank 字段现在是多少，2026-08-24 当天的快照值是多少？"
        )
        result = parse_query(query)
        self.assertEqual(result['intent'], 'property_lookup')
        self.assertEqual(result['user_id'], '1543994597988896768')
        self.assertEqual(result['identifier_field'], '#user_id')
        self.assertTrue(result['include_current'])
        self.assertEqual(result['time_range'], {
            'label': '2026-08-24', 'start': datetime(2026, 8, 24), 'end': datetime(2026, 8, 25),
        })

    def test_current_only_has_no_date_window(self):
        for query in ("看下用户12345的 rank 字段现在是多少？", "What is user 12345's rank?"):
            with self.subTest(query=query):
                result = parse_query(query)
                self.assertEqual(result['intent'], 'property_lookup')
                self.assertTrue(result['include_current'])
                self.assertIsNone(result['identifier_field'])
                self.assertEqual(result['time_range'], {'label': 'current', 'start': None, 'end': None})

    def test_snapshot_only_keeps_calendar_day_and_account_identity(self):
        result = parse_query("查询 #account_id=A-100 的会员等级字段在2024年2月29日的快照")
        self.assertEqual(result['intent'], 'property_lookup')
        self.assertEqual(result['user_id'], 'A-100')
        self.assertEqual(result['identifier_field'], '#account_id')
        self.assertFalse(result['include_current'])
        self.assertEqual(result['time_range']['end'], datetime(2024, 3, 1))

    def test_unknown_or_ambiguous_day_needs_clarification(self):
        for day in ("", "2025-02-29", "2026-01-01 or 2026-01-02"):
            with self.subTest(day=day):
                result = parse_query(f"rank field snapshot for user 12345 {day}")
                self.assertEqual(result['time_range'], {'label': 'clarify date', 'start': None, 'end': None})

    def test_other_workflows(self):
        for query, intent in (
            ("Check user 12345", "profile_query"),
            ("What did player 67890 do yesterday", "behavior_trace"),
            ("Payment records for user 11111", "economy_query"),
            ("Why did user 22222 churn", "churn_analysis"),
            ("Progress of user 33333", "progress_query"),
            ("Session duration of player 12345", "session_query"),
            ("Trace rank changes for user 12345 on 2026-08-24", "behavior_trace"),
        ):
            with self.subTest(query=query):
                self.assertEqual(parse_query(query)['intent'], intent)


if __name__ == '__main__':
    unittest.main()
