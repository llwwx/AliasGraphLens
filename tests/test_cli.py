"""CLI surface tests: version, summary, JSON, exit codes, and invocation styles."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from aliasgraphlens import __version__

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "examples"
ENV = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}


def run_cli(*args, module=True):
    target = ["-m", "aliasgraphlens"] if module else [str(REPO / "aliasgraphlens.py")]
    return subprocess.run(
        [sys.executable, *target, *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=ENV,
        cwd=REPO,
    )


class CliOutputTest(unittest.TestCase):
    def test_version(self):
        p = run_cli("--version")
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout.strip(), __version__)

    def test_human_summary_clean(self):
        p = run_cli(EXAMPLES / "clean.json")
        self.assertEqual(p.returncode, 0)
        lines = p.stdout.splitlines()
        self.assertEqual(lines[0], "AliasGraphLens  |  PASS")
        self.assertIn("canonical_classes", lines[1])
        self.assertTrue(lines[1].rstrip().endswith("2"))
        self.assertTrue(lines[3].rstrip().endswith("0"))
        self.assertIn("--json", lines[-1])

    def test_human_summary_flagged(self):
        p = run_cli(EXAMPLES / "flagged.json")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout.splitlines()[0], "AliasGraphLens  |  REVIEW")

    def test_json_matches_golden_reports(self):
        for name, code in (("clean", 0), ("flagged", 1)):
            with self.subTest(name=name):
                p = run_cli(EXAMPLES / f"{name}.json", "--json")
                self.assertEqual(p.returncode, code, p.stderr)
                golden = json.loads((EXAMPLES / f"{name}.report.json").read_text(encoding="utf-8"))
                self.assertEqual(json.loads(p.stdout), golden)

    def test_direct_script_invocation(self):
        p = run_cli(EXAMPLES / "clean.json", "--json", module=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(json.loads(p.stdout)["ok"])

    def test_json_output_is_ascii_only(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "unicode.json"
            data = {"canonical": ["水"], "edges": [{"source": "河", "target": "水"}]}
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            p = run_cli(path, "--json")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(p.stdout.isascii())
            self.assertIn("河", json.loads(p.stdout)["details"]["resolution"])


class CliErrorTest(unittest.TestCase):
    def assert_input_error(self, text, needle):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "input.json"
            path.write_text(text, encoding="utf-8")
            p = run_cli(path, "--json")
        self.assertEqual(p.returncode, 2, p.stdout)
        self.assertEqual(p.stdout, "")
        self.assertIn("input error", p.stderr)
        self.assertIn(needle, p.stderr)

    def test_malformed_json(self):
        self.assert_input_error("{not json", "Expecting")

    def test_duplicate_key(self):
        self.assert_input_error('{"a":1,"a":2}', "duplicate JSON key: a")

    def test_nan_and_infinity_constants(self):
        for constant in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(constant=constant):
                self.assert_input_error(
                    f'{{"canonical":["a"],"edges":[],"x":{constant}}}', "invalid JSON constant"
                )

    def test_non_object_root(self):
        for text in ("[]", "1", '"x"', "null"):
            with self.subTest(text=text):
                self.assert_input_error(text, "input must be JSON object")

    def test_missing_keys(self):
        self.assert_input_error('{"edges":[]}', "canonical")
        self.assert_input_error('{"canonical":["a"]}', "edges")

    def test_semantic_errors(self):
        self.assert_input_error('{"canonical":[],"edges":[]}', "invalid canonical classes")
        self.assert_input_error('{"canonical":["a"],"edges":[1]}', "list of objects")
        self.assert_input_error(
            '{"canonical":["a"],"edges":[{"source":1,"target":"a"}]}', "invalid alias"
        )

    def test_nonexistent_file(self):
        p = run_cli(REPO / "does-not-exist.json")
        self.assertEqual(p.returncode, 2)
        self.assertIn("input error", p.stderr)

    def test_directory_instead_of_file(self):
        p = run_cli(EXAMPLES)
        self.assertEqual(p.returncode, 2)
        self.assertIn("input error", p.stderr)

    def test_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "latin1.json"
            path.write_bytes(b'{"canonical":["\xe9"],"edges":[]}')
            p = run_cli(path)
        self.assertEqual(p.returncode, 2)
        self.assertIn("input error", p.stderr)

    def test_missing_argument_is_argparse_error(self):
        p = run_cli()
        self.assertEqual(p.returncode, 2)
        self.assertIn("usage:", p.stderr)


if __name__ == "__main__":
    unittest.main()
