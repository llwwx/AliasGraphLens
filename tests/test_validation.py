"""Input validation and error-path tests for the analysis API."""

import sys
import unittest
from pathlib import Path

from aliasgraphlens import analyze, integer, num, rows

ROOT = Path(__file__).resolve().parents[1] / "examples"


def edge(source, target):
    return {"source": source, "target": target}


class HelperValidationTest(unittest.TestCase):
    def test_num_accepts_finite_numbers(self):
        self.assertEqual(num(3), 3.0)
        self.assertEqual(num(-2.5), -2.5)

    def test_num_rejects_bool_nan_inf_and_strings(self):
        for bad in (True, False, float("nan"), float("inf"), "1", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                num(bad)

    def test_integer_bounds_are_inclusive(self):
        self.assertEqual(integer(0, 0, 5), 0)
        self.assertEqual(integer(5, 0, 5), 5)

    def test_integer_rejects_out_of_range_bool_and_float(self):
        for bad in (-1, 6, True, 1.0, "1"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                integer(bad, 0, 5)

    def test_rows_requires_list_of_objects(self):
        self.assertEqual(rows({"k": [{"a": 1}]}, "k"), [{"a": 1}])
        for bad in ({"k": {}}, {"k": [1]}, {"k": "x"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                rows(bad, "k")


class CanonicalValidationTest(unittest.TestCase):
    def test_invalid_canonical_lists(self):
        cases = {
            "empty": [],
            "not_a_list": "water",
            "non_string": ["water", 1],
            "empty_string": ["water", ""],
            "duplicates": ["water", "water"],
            "bool": [True],
        }
        for name, canonical in cases.items():
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "canonical"):
                analyze({"canonical": canonical, "edges": []}, ROOT)

    def test_missing_keys_raise_key_error(self):
        with self.assertRaises(KeyError):
            analyze({"edges": []}, ROOT)
        with self.assertRaises(KeyError):
            analyze({"canonical": ["a"]}, ROOT)
        with self.assertRaises(KeyError):
            analyze({"canonical": ["a"], "edges": [{"target": "a"}]}, ROOT)
        with self.assertRaises(KeyError):
            analyze({"canonical": ["a"], "edges": [{"source": "b"}]}, ROOT)


class EdgeValidationTest(unittest.TestCase):
    def test_edges_must_be_list_of_objects(self):
        for bad in ({}, "x", [1], [["b", "a"]], None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                analyze({"canonical": ["a"], "edges": bad}, ROOT)

    def test_alias_names_must_be_non_empty_strings(self):
        for source, target in [("", "a"), ("b", ""), (1, "a"), ("b", 2), (None, "a"), ("b", None)]:
            with (
                self.subTest(source=source, target=target),
                self.assertRaisesRegex(ValueError, "invalid alias"),
            ):
                analyze({"canonical": ["a"], "edges": [edge(source, target)]}, ROOT)


class LimitTest(unittest.TestCase):
    def test_exactly_1000_aliases_is_allowed(self):
        edges = [edge(f"alias{i}", "a") for i in range(1000)]
        result = analyze({"canonical": ["a"], "edges": edges}, ROOT)
        self.assertTrue(result["ok"])
        self.assertEqual(result["summary"]["aliases"], 1000)

    def test_1001_aliases_is_rejected(self):
        edges = [edge(f"alias{i}", "a") for i in range(1001)]
        with self.assertRaisesRegex(ValueError, "max 1000 aliases"):
            analyze({"canonical": ["a"], "edges": edges}, ROOT)

    def test_repeated_source_counts_as_one_alias(self):
        edges = [edge("x", "a")] * 1500
        result = analyze({"canonical": ["a"], "edges": edges}, ROOT)
        self.assertEqual(result["summary"]["aliases"], 1)

    def test_deep_chain_is_reported_as_value_error(self):
        edges = [edge(f"n{i}", f"n{i + 1}") for i in range(400)] + [edge("n400", "a")]
        old = sys.getrecursionlimit()
        sys.setrecursionlimit(150)
        try:
            with self.assertRaisesRegex(ValueError, "alias chain too deep"):
                analyze({"canonical": ["a"], "edges": edges}, ROOT)
        finally:
            sys.setrecursionlimit(old)

    def test_moderately_long_chain_resolves(self):
        edges = [edge(f"n{i}", f"n{i + 1}") for i in range(200)] + [edge("n200", "a")]
        result = analyze({"canonical": ["a"], "edges": edges}, ROOT)
        self.assertTrue(result["ok"])
        self.assertEqual(result["details"]["resolution"]["n0"]["targets"], ["a"])


if __name__ == "__main__":
    unittest.main()
