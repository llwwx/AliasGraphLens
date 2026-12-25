"""Domain regression tests: every flag and every resolution outcome."""

import json
import unittest
from pathlib import Path

from aliasgraphlens import analyze

ROOT = Path(__file__).resolve().parents[1] / "examples"


def edge(source, target):
    return {"source": source, "target": target}


def run(canonical, *pairs):
    return analyze({"canonical": canonical, "edges": [edge(s, t) for s, t in pairs]}, ROOT)


def res(result, alias):
    return result["details"]["resolution"][alias]


class GoldenReportTest(unittest.TestCase):
    def test_reports_match_committed_golden_files(self):
        for name in ("clean", "flagged"):
            with self.subTest(name=name):
                data = json.loads((ROOT / f"{name}.json").read_text(encoding="utf-8"))
                golden = json.loads((ROOT / f"{name}.report.json").read_text(encoding="utf-8"))
                self.assertEqual(analyze(data, ROOT), golden)

    def test_flagged_fixture_numbers(self):
        data = json.loads((ROOT / "flagged.json").read_text(encoding="utf-8"))
        summary = analyze(data, ROOT)["summary"]
        self.assertEqual(summary, {"canonical_classes": 2, "aliases": 3, "bad_aliases": 3})

    def test_report_envelope(self):
        result = run(["a"], ("b", "a"))
        self.assertEqual(sorted(result), ["details", "ok", "schema_version", "summary"])
        self.assertEqual(result["schema_version"], 1)
        self.assertIs(result["ok"], True)


class ResolutionTest(unittest.TestCase):
    def test_empty_graph_is_ok(self):
        result = run(["a"])
        self.assertTrue(result["ok"])
        self.assertEqual(result["summary"]["aliases"], 0)
        self.assertEqual(result["details"], {"resolution": {}, "bad_aliases": []})

    def test_direct_alias(self):
        result = run(["a"], ("b", "a"))
        self.assertEqual(
            res(result, "b"), {"targets": ["a"], "dangling": [], "cycles": [], "flags": []}
        )

    def test_chain_resolves_to_single_canonical(self):
        result = run(["a"], ("c", "b"), ("b", "a"))
        self.assertEqual(res(result, "c")["targets"], ["a"])
        self.assertTrue(result["ok"])

    def test_duplicate_edge_is_idempotent(self):
        result = run(["a"], ("b", "a"), ("b", "a"))
        self.assertTrue(result["ok"])
        self.assertEqual(result["summary"]["aliases"], 1)

    def test_ambiguous_alias_lists_all_targets_sorted(self):
        result = run(["water", "road"], ("x", "water"), ("x", "road"))
        self.assertFalse(result["ok"])
        self.assertEqual(res(result, "x")["targets"], ["road", "water"])
        self.assertEqual(res(result, "x")["flags"], ["ambiguous_or_unresolved"])

    def test_ambiguity_propagates_through_chain(self):
        result = run(["a", "b"], ("top", "mid"), ("mid", "a"), ("mid", "b"))
        self.assertEqual(result["details"]["bad_aliases"], ["mid", "top"])

    def test_dangling_target(self):
        result = run(["a"], ("b", "x"))
        self.assertEqual(
            res(result, "b"),
            {
                "targets": [],
                "dangling": ["x"],
                "cycles": [],
                "flags": ["ambiguous_or_unresolved", "dangling"],
            },
        )

    def test_partially_dangling_still_flagged_with_one_target(self):
        result = run(["a"], ("b", "a"), ("b", "ghost"))
        self.assertEqual(res(result, "b")["targets"], ["a"])
        self.assertEqual(res(result, "b")["flags"], ["dangling"])

    def test_self_loop(self):
        result = run(["a"], ("b", "b"))
        self.assertEqual(res(result, "b")["cycles"], ["b"])
        self.assertEqual(res(result, "b")["flags"], ["ambiguous_or_unresolved", "cycle"])

    def test_two_node_cycle_flags_both(self):
        result = run(["a"], ("y", "z"), ("z", "y"))
        self.assertEqual(result["details"]["bad_aliases"], ["y", "z"])

    def test_cycle_with_escape_to_canonical_is_still_flagged(self):
        result = run(["a"], ("b", "c"), ("c", "b"), ("c", "a"))
        self.assertEqual(res(result, "b")["targets"], ["a"])
        self.assertEqual(res(result, "b")["flags"], ["cycle"])
        self.assertFalse(result["ok"])

    def test_canonical_with_outgoing_edge_is_flagged(self):
        result = run(["a", "b"], ("a", "b"))
        self.assertEqual(res(result, "a")["targets"], ["a"])
        self.assertEqual(res(result, "a")["flags"], ["canonical_has_edges"])
        self.assertFalse(result["ok"])

    def test_diamond_to_same_canonical_is_valid(self):
        result = run(["a"], ("x", "y"), ("x", "z"), ("y", "a"), ("z", "a"))
        self.assertTrue(result["ok"])
        self.assertEqual(res(result, "x")["targets"], ["a"])

    def test_edge_order_does_not_change_report(self):
        pairs = [("x", "water"), ("x", "road"), ("y", "z"), ("z", "y"), ("q", "water")]
        forward = run(["water", "road"], *pairs)
        backward = run(["water", "road"], *reversed(pairs))
        self.assertEqual(json.dumps(forward, sort_keys=True), json.dumps(backward, sort_keys=True))

    def test_mixed_failure_modes_aggregate(self):
        result = run(
            ["a", "b"],
            ("ok", "a"),
            ("amb", "a"),
            ("amb", "b"),
            ("loop", "loop"),
            ("lost", "nowhere"),
        )
        self.assertEqual(
            result["summary"], {"canonical_classes": 2, "aliases": 4, "bad_aliases": 3}
        )
        self.assertEqual(result["details"]["bad_aliases"], ["amb", "loop", "lost"])
        self.assertEqual(res(result, "ok")["flags"], [])


if __name__ == "__main__":
    unittest.main()
