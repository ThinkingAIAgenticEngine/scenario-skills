#!/usr/bin/env python3
"""Local regressions: chart vocabulary is not an exhaustive product-capability gate."""

import itertools
import unittest

from choose_chart import choose, VALID_INTENTS, VALID_DATA_TYPES, VALID_SERIES, VALID_POINTS, VALID_LABELS
from validate_selection import validate


class ChartSelectionTests(unittest.TestCase):
    def test_original_minimal_payload_still_passes(self):
        self.assertEqual(validate({"primary": "line chart", "rationale": "Show change."})["status"], "SUCCESS")

    def test_chart_names_do_not_become_model_capability_whitelists(self):
        # This checks local vocabulary acceptance, not live platform support.
        for model, chart in (("retention", "line chart"), ("funnel", "line chart"),
                             ("prop_analysis", "pie chart"), ("prop_analysis", "column chart"),
                             ("distribution", "histogram"), ("event", "horizontal bar chart"),
                             ("sql", "scatter plot")):
            with self.subTest(model=model, chart=chart):
                data = {"primary": chart, "rationale": "Review the intended display.", "model_type": model}
                self.assertEqual(validate(data)["status"], "SUCCESS")

    def test_native_and_accumulated_display_names_are_accepted(self):
        for chart in ("retention matrix", "attribution diagram", "ranking table",
                      "cumulative line chart", "stacked area chart", "combination chart"):
            self.assertEqual(validate({"primary": chart, "rationale": "Matches intent."})["status"], "SUCCESS")

    def test_time_composition_is_not_one_pie(self):
        for series, points in itertools.product(VALID_SERIES, VALID_POINTS):
            result = choose("composition", "time_series", series, points)
            self.assertNotEqual(result["primary"], "pie chart")
            self.assertTrue(result["warnings"])

    def test_uncertain_shape_warns_instead_of_becoming_a_new_fatal_rule(self):
        for intent in ("trend", "distribution", "relationship"):
            result = choose(intent, "categorical", "1", "few")
            self.assertEqual(result["status"], "SUCCESS")
            self.assertTrue(result["warnings"])

    def test_original_pie_recommendation_does_not_require_new_input_fields(self):
        self.assertEqual(choose("composition", "categorical", "1", "few")["primary"], "pie chart")

    def test_all_original_enum_combinations_validate(self):
        for args in itertools.product(VALID_INTENTS, VALID_DATA_TYPES, VALID_SERIES, VALID_POINTS, VALID_LABELS):
            with self.subTest(args=args):
                result = choose(*args)
                self.assertEqual(result["status"], "SUCCESS")
                self.assertEqual(validate(result)["status"], "SUCCESS")

    def test_original_missing_and_unknown_input_checks_remain(self):
        self.assertEqual(choose(None, "time_series", "1", "few")["status"], "FATAL")
        self.assertEqual(validate({"primary": "line chart"})["status"], "ERROR")
        self.assertEqual(validate({"primary": "unknown chart", "rationale": "Example."})["status"], "ERROR")


if __name__ == "__main__":
    unittest.main()
