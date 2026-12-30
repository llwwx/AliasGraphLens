<div align="center">

<img src="assets/banner.svg" alt="AliasGraphLens · Two routes from bank, through riverside to water and through verge to road" width="100%">

**Trace an ambiguous class alias through every edge to the canonical labels it can reach.**

English · [简体中文](README.zh-CN.md)

[Why](#why-aliasgraphlens) · [Quick Start](#quick-start) · [How It Works](#how-it-works) · [Integration Recipes](#integration-recipes) · [Input Contract](#input-contract) · [CLI Reference](#cli-reference) · [Scope and Limits](#scope-and-limits) · [Development](#development-and-verification)

</div>

A label merge can silently turn a river bank into a road. Start with the ambiguous name, follow both paths, then change the mapping where the meanings split.

## One minute · Find the edge that splits a label

The alias `bank` reaches both water and road. Set `"trace_alias": "bank"` to locate the two branches before editing your label map.

Run from the checkout with Python 3.11+. No install needed.

```bash
python aliasgraphlens.py examples/ambiguous_path.json --json
```

[Input](examples/ambiguous_path.json) · [Full report](examples/ambiguous_path.report.json) · Exit `1` · `details.resolution.bank.witnesses`

```json
[
  {
    "kind": "target",
    "path": [
      "bank",
      "riverside",
      "water"
    ]
  },
  {
    "kind": "target",
    "path": [
      "bank",
      "verge",
      "road"
    ]
  }
]
```

Choose one declared source. Under `details.resolution`, only that source gains `witnesses`. Sorted depth-first traversal retains one path per target, dangling endpoint or repeated cycle node. The paths can be longer than the shortest route. Canonical names stop traversal, so a canonical source also exposes its ignored `outgoing` edges. Tracing leaves validation and exit codes unchanged.

<img src="assets/demo.svg" alt="ambiguous_path.json · AliasGraphLens terminal output and exit 1" width="100%">

## Why AliasGraphLens?

Label dictionaries grow aliases over time: one annotation tool says `river`, another says `stream`, a third merges both into `water`. A flat `alias -> class` table cannot tell you when that growth went wrong. Typical failures:

- **Ambiguous alias.** `x` maps to both `water` and `road`; whichever one a loader picks first silently relabels data.
- **Cycles.** `y -> z -> y` never reaches a canonical class, so naive resolvers loop forever or return garbage.
- **Dangling targets.** An alias points at a name that is neither canonical nor itself an alias, usually after a rename.
- **Canonical classes that are also aliases.** A "final" label that still has an outgoing edge means two files disagree about what is canonical.

AliasGraphLens walks the declared directed graph once per alias and reports, for each one, the canonical classes it reaches plus the exact witnesses (cycle members, dangling names) behind any failure.

<img src="assets/concept.svg" alt="Two routes from bank, through riverside to water and through verge to road" width="100%">

Only `bank` has two destinations. Keep the unambiguous links from `riverside` and `verge` when you correct the source alias.

### A single change that triggers review

Modify the passing example in memory. The original file stays intact.

```python
import json
from pathlib import Path
from aliasgraphlens import analyze

path = Path("examples/clean.json")
payload = json.loads(path.read_text(encoding="utf-8"))
assert analyze(payload, path.parent)["ok"]
payload["edges"][0]["target"] = "lake"
report = analyze(payload, path.parent)
assert not report["ok"]
print(report["summary"])
```

Expected summary

```json
{
  "canonical_classes": 2,
  "aliases": 2,
  "bad_aliases": 2
}
```

## Quick Start

Python 3.11+, no runtime dependencies, no network, no GPU, no API keys.

```bash
python -m pip install .
aliasgraphlens examples/clean.json
aliasgraphlens examples/flagged.json --json
```

Or run it straight from a checkout without installing:

```bash
python aliasgraphlens.py examples/clean.json
python -m aliasgraphlens examples/flagged.json
```

## How It Works

Every alias is a node and every `{source, target}` row is a directed edge. Canonical classes are the only legal sinks.

1. Start a depth-first walk at each alias (in sorted order, so output is deterministic).
2. Stop at a canonical class and record it; stop at a name with no outgoing edges that is not canonical and record it as *dangling*; stop when the walk re-enters a node already on the current path and record it as a *cycle* member.
3. Flag the alias when any of the rules below fires.

| Flag | Fires when |
| --- | --- |
| `ambiguous_or_unresolved` | the walk reached **zero** or **more than one** distinct canonical class |
| `cycle` | the walk re-entered a node on its own path |
| `dangling` | the walk hit a name that is neither canonical nor an alias source |
| `canonical_has_edges` | the alias is itself a canonical class that also has outgoing edges |

Several paths that end at the **same** canonical class (a diamond) are valid: only distinct end points count as ambiguity. A cycle is flagged even when another branch escapes to a canonical class, because the mapping is still malformed.

## Integration Recipes

### Python library

`analyze(data, base_dir)` takes the parsed JSON object and returns a JSON-serializable report. It raises `ValueError` (or `KeyError` for missing keys) on invalid input.

```python
import json
from pathlib import Path

from aliasgraphlens import analyze

path = Path("examples/flagged.json")
report = analyze(json.loads(path.read_text(encoding="utf-8")), path.parent)

print(report["ok"], report["summary"])
for alias in report["details"]["bad_aliases"]:
    info = report["details"]["resolution"][alias]
    print(alias, info["flags"], "targets:", info["targets"])
```

### CI gate

The exit code is the contract: `0` passes, `1` means the taxonomy needs review, `2` means the input file itself is broken.

```yaml
- name: Check label aliases
  run: |
    python -m pip install "git+https://github.com/llwwx/AliasGraphLens.git"
    aliasgraphlens labels/aliases.json --json > alias-report.json
```

In a shell script the same gate is simply `aliasgraphlens labels/aliases.json || exit 1`.

## Input Contract

A single UTF-8 JSON object. Duplicate keys, `NaN`, `Infinity`, and a non-object root are rejected.

| Field | Type | Constraints |
| --- | --- | --- |
| `canonical` | list of strings | non-empty, every entry a non-empty string, no duplicates |
| `edges` | list of objects | each row has `source` and `target`, both non-empty strings |
| distinct `source` values | count | at most 1000 aliases |

```json
{
  "canonical": ["water", "road"],
  "edges": [
    {"source": "river", "target": "water"},
    {"source": "stream", "target": "river"}
  ]
}
```

## Output Contract

Reports are deterministic and ASCII-safe (`ensure_ascii=True`). Committed golden files live next to the inputs: [clean.report.json](examples/clean.report.json) and [flagged.report.json](examples/flagged.report.json).

| Field | Meaning |
| --- | --- |
| `schema_version` | integer, currently `1` |
| `ok` | `true` only when no alias is flagged |
| `summary` | `canonical_classes`, `aliases`, `bad_aliases` counts |
| `details.resolution` | per alias: `targets`, `dangling`, `cycles`, `flags` (all sorted lists) |
| `details.bad_aliases` | sorted names of flagged aliases |

Excerpt from `examples/flagged.report.json`:

```json
{
  "schema_version": 1,
  "ok": false,
  "summary": {"canonical_classes": 2, "aliases": 3, "bad_aliases": 3},
  "details": {
    "resolution": {
      "x": {"targets": ["road", "water"], "dangling": [], "cycles": [], "flags": ["ambiguous_or_unresolved"]}
    }
  }
}
```

## CLI Reference

```text
aliasgraphlens [-h] [--version] [--json] input
```

| Argument | Description |
| --- | --- |
| `input` | path to the UTF-8 JSON input file |
| `--json` | print the full JSON report instead of the human summary |
| `--version` | print the version and exit |

| Exit code | Meaning |
| --- | --- |
| `0` | every alias resolves to exactly one canonical class |
| `1` | input is valid but at least one alias is flagged |
| `2` | invalid input, unreadable file, or argument error (message on stderr) |

## Scope and Limits

- Only the **declared** graph is checked. Labels are compared as exact, case-sensitive strings; the tool never infers that `Car` and `car` mean the same thing.
- At most 1000 distinct alias sources per file. Resolution is recursive, so a single chain deeper than roughly 990 aliases fails with `alias chain too deep` (exit `2`) instead of a crash.
- No auto-fixing, merging, or rewriting of the input. It reports; you decide.
- Not a schema validator for your wider dataset format: it only understands the `canonical` / `edges` contract above.
- Reports carry no timestamps or machine-specific data, so they are safe to diff and commit.

## Development and Verification

<img src="assets/badges.svg" alt="python 3.11+, dependencies 0, version 0.1.0, ruff 0.17.8, license 0BSD" height="22">

The CI workflow ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs on Linux, Windows, and macOS with Python 3.11 and 3.12:

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

`tools/check_release.py` runs the *installed* CLI from outside the checkout and compares the output with the committed golden reports. See [CONTRIBUTING](CONTRIBUTING.md) and the [CHANGELOG](CHANGELOG.md).

## License

[0BSD](LICENSE): do whatever you want, no attribution required.
