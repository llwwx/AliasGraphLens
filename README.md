# AliasGraphLens

**Resolve class aliases and witness ambiguous, cyclic, or dangling mappings.**

![Actual fixture results](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Input examples](examples/) · [Tests](tests/) · [License](LICENSE)

## Why

A dataset class dictionary often accumulates aliases across annotation systems. Traverse the declared directed graph; every alias must reach exactly one canonical class and no unresolved path.

## Quick start

Python 3.11+, no runtime dependencies, GPU, API keys, or network calls.

```bash
python -m pip install .
aliasgraphlens examples/clean.json
aliasgraphlens examples/flagged.json --json
```

Or run without installing: `python aliasgraphlens.py examples/clean.json`.

## Input contract

canonical: unique strings; edges: alias -> target list as objects with source and target strings. Chains are supported; canonical classes may not have outgoing edges. See [clean](examples/clean.json) and [flagged](examples/flagged.json).
The analysis API returns a JSON-serializable report with `schema_version`, `ok`, `summary`, and `details`.

```python
import json
from pathlib import Path
from aliasgraphlens import analyze

path = Path("examples/clean.json")
result = analyze(json.loads(path.read_text(encoding="utf-8")), path.parent)
print(result["summary"])
```

## Real outputs (synthetic inputs)

### Clean fixture

```text
canonical_classes: 2
aliases: 2
bad_aliases: 0
exit: 0
```
### Flagged fixture

```text
canonical_classes: 2
aliases: 3
bad_aliases: 3
exit: 1
```


Exit codes: **0** means policy passed, **1** means valid input flagged a policy failure, **2** means invalid input.
Use `--json` for automation; reports are also committed in `examples/`.

## Limits

Only the declared graph is checked; semantic equivalence of labels is not inferred.

## Development

```bash
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

The workflow tests Linux, Windows, and macOS after installing a built wheel. See [CONTRIBUTING](CONTRIBUTING.md).
No remote services or physical devices are required. Licensed 0BSD.
