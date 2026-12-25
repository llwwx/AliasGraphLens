import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from aliasgraphlens import analyze

ROOT = Path(__file__).resolve().parents[1] / "examples"
GOOD = json.loads((ROOT / "clean.json").read_text(encoding="utf-8"))
BAD = json.loads((ROOT / "flagged.json").read_text(encoding="utf-8"))


class AcceptanceTest(unittest.TestCase):
    def test_positive(self):
        self.assertTrue(analyze(GOOD, ROOT)["ok"])

    def test_negative(self):
        self.assertFalse(analyze(BAD, ROOT)["ok"])

    def test_deterministic(self):
        self.assertEqual(analyze(GOOD, ROOT), analyze(GOOD, ROOT))

    def test_cli_positive_negative(self):
        for name, code in [("clean", 0), ("flagged", 1)]:
            with self.subTest(name=name):
                p = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "aliasgraphlens",
                        str(ROOT / (name + ".json")),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(p.returncode, code, p.stderr)
                self.assertEqual(json.loads(p.stdout), analyze(GOOD if code == 0 else BAD, ROOT))

    def test_invalid_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            p.write_text('{"x":1,"x":2}', encoding="utf-8")
            r = subprocess.run(
                [sys.executable, "-m", "aliasgraphlens", str(p), "--json"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.returncode, 2)
            self.assertIn("duplicate JSON key", r.stderr)

    def test_chain(self):
        self.assertEqual(
            analyze(GOOD, ROOT)["details"]["resolution"]["stream"]["targets"], ["water"]
        )

    def test_cycle(self):
        self.assertIn("cycle", analyze(BAD, ROOT)["details"]["resolution"]["y"]["flags"])

    def test_unresolved(self):
        r = analyze({"canonical": ["a"], "edges": [{"source": "b", "target": "x"}]}, ROOT)
        self.assertEqual(r["details"]["resolution"]["b"]["dangling"], ["x"])

    def test_branch_to_same_canonical_is_valid(self):
        x = {
            "canonical": ["a"],
            "edges": [
                {"source": "x", "target": "y"},
                {"source": "x", "target": "z"},
                {"source": "y", "target": "a"},
                {"source": "z", "target": "a"},
            ],
        }
        self.assertTrue(analyze(x, ROOT)["ok"])
