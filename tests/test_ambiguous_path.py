"""Regressions for ambiguous path."""

import json
import unittest
from pathlib import Path

from aliasgraphlens import analyze

ROOT = Path(__file__).resolve().parents[1] / "examples"


def example(name="ambiguous_path"):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


class AmbiguousPathTests(unittest.TestCase):
    def test_published_report_and_input_stability(self):
        data = example()
        self.assertEqual(analyze(data, ROOT), example("ambiguous_path.report"))
        self.assertEqual(data, example())

    def test_witness_paths_exist_and_are_permutation_invariant(self):
        data = example()
        report = analyze(data, ROOT)
        data["edges"].reverse()
        self.assertEqual(report, analyze(data, ROOT))
        for item in report["details"]["resolution"]["bank"]["witnesses"]:
            path = item["path"]
            self.assertEqual(path[0], "bank")
            self.assertIn(path[-1], data["canonical"])
            for a, b in zip(path, path[1:], strict=False):
                self.assertIn({"source": a, "target": b}, data["edges"])
        self.assertNotIn("witnesses", report["details"]["resolution"]["verge"])

    def test_cycle_and_dangling_witnesses(self):
        data = example("flagged")
        data["trace_alias"] = "y"
        data["edges"].append({"source": "z", "target": "lost"})
        got = analyze(data, ROOT)["details"]["resolution"]["y"]
        self.assertEqual(
            got["witnesses"],
            [
                {"kind": "dangling", "path": ["y", "z", "lost"]},
                {"kind": "cycle", "path": ["y", "z", "y"]},
            ],
        )

    def test_diamond_collapses_one_target(self):
        data = example()
        data["edges"][-1]["target"] = "water"
        got = analyze(data, ROOT)
        self.assertTrue(got["ok"])
        self.assertEqual(len(got["details"]["resolution"]["bank"]["witnesses"]), 1)

    def test_canonical_source_and_unknown_trace(self):
        data = example()
        data["canonical"].append("bank")
        got = analyze(data, ROOT)["details"]["resolution"]["bank"]
        self.assertEqual(got["outgoing"], ["riverside", "verge"])
        for trace in (None, [], "unknown"):
            with self.assertRaises(ValueError):
                analyze(dict(data, trace_alias=trace), ROOT)
