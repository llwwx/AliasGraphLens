"""Resolve class aliases and witness ambiguous, cyclic, or dangling mappings."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

__version__ = "0.1.0"


def num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("expected finite number")
    return float(value)


def integer(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ValueError(f"expected integer between {lo} and {hi}")
    return value


def rows(data, key):
    value = data[key]
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{key} must be a list of objects")
    return value


def report(ok, summary, details):
    return {"schema_version": 1, "ok": bool(ok), "summary": summary, "details": details}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


PROJECT = "AliasGraphLens"
TAGLINE = "Resolve class aliases and witness ambiguous, cyclic, or dangling mappings."


def analyze(data, base_dir):
    canonical = data["canonical"]
    if (
        not isinstance(canonical, list)
        or not canonical
        or any(not isinstance(x, str) or not x for x in canonical)
        or len(set(canonical)) != len(canonical)
    ):
        raise ValueError("invalid canonical classes")
    canon = set(canonical)
    graph = {}
    for e in rows(data, "edges"):
        a = e["source"]
        b = e["target"]
        if not isinstance(a, str) or not a or not isinstance(b, str) or not b:
            raise ValueError("invalid alias")
        graph.setdefault(a, set()).add(b)
    if len(graph) > 1000:
        raise ValueError("max 1000 aliases")
    trace = data.get("trace_alias")
    if "trace_alias" in data and (not isinstance(trace, str) or trace not in graph):
        raise ValueError("trace_alias must be a declared source")
    details = {}
    bad = []

    def resolve(start):
        reached = set()
        dangling = set()
        cycles = set()
        active = set()
        done = set()
        path = []
        witnesses = {}

        def witness(kind, node):
            # Keep one reproducible path per finding, even on a diamond graph.
            if start == trace and (kind, node) not in witnesses:
                witnesses[kind, node] = {"kind": kind, "path": [*path, node]}

        def walk(k):
            if k in active:
                cycles.add(k)
                witness("cycle", k)
                return
            if k in done:
                return
            if k in canon:
                reached.add(k)
                witness("target", k)
                return
            if k not in graph:
                dangling.add(k)
                witness("dangling", k)
                return
            active.add(k)
            path.append(k)
            for nxt in sorted(graph[k]):
                walk(nxt)
            path.pop()
            active.remove(k)
            done.add(k)

        try:
            walk(start)
        except RecursionError:
            raise ValueError("alias chain too deep") from None
        flags = []
        if len(reached) != 1:
            flags.append("ambiguous_or_unresolved")
        if cycles:
            flags.append("cycle")
        if dangling:
            flags.append("dangling")
        if start in canon:
            flags.append("canonical_has_edges")
        result = {
            "targets": sorted(reached),
            "dangling": sorted(dangling),
            "cycles": sorted(cycles),
            "flags": flags,
        }

        if start == trace:
            result["witnesses"] = list(witnesses.values())
            if start in canon:
                result["outgoing"] = sorted(graph[start])
        return result

    for start in sorted(graph):
        details[start] = resolve(start)
        if details[start]["flags"]:
            bad.append(start)
    return report(
        not bad,
        {"canonical_classes": len(canon), "aliases": len(graph), "bad_aliases": len(bad)},
        {"resolution": details, "bad_aliases": bad},
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=TAGLINE)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON input")
    parser.add_argument("--json", action="store_true", help="machine-readable JSON")
    ns = parser.parse_args(argv)
    try:
        data = json.loads(
            ns.input.read_text(encoding="utf-8"),
            object_pairs_hook=_object,
            parse_constant=_constant,
        )
        if not isinstance(data, dict):
            raise ValueError("input must be JSON object")
        result = analyze(data, ns.input.parent)
        rendered = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
    except (ValueError, KeyError, TypeError, OverflowError, OSError, RecursionError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    if ns.json:
        print(rendered)
    else:
        print(f"{PROJECT}  |  {'PASS' if result['ok'] else 'REVIEW'}")
        for key, val in result["summary"].items():
            print(f"  {key:<26} {val}")
        print("  use --json for diagnostic details")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
