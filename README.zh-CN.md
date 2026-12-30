<div align="center">

<img src="assets/banner.zh-CN.svg" alt="AliasGraphLens · bank 经 riverside 指向 water，经 verge 指向 road" width="100%">

**沿映射边追踪有歧义的类别别名，查明它会落到哪些规范类别。**

[English](README.md) · 简体中文

[为什么需要](#为什么需要-aliasgraphlens) · [快速开始](#快速开始) · [工作原理](#工作原理) · [集成示例](#集成示例) · [输入契约](#输入契约) · [CLI 参考](#cli-参考) · [范围与限制](#范围与限制) · [开发与验证](#开发与验证)

</div>

合并标签时，河岸可能被错误归到道路。先找出有歧义的名称，再顺着两条路径找到词义分开的那一处映射。

## 一分钟上手 · 找到标签分叉的那条边

别名 `bank` 同时指向水体和道路。设置 `"trace_alias": "bank"`，在修改标签字典前先看清两条分支。

在仓库根目录使用 Python 3.11+，无需安装。

```bash
python aliasgraphlens.py examples/ambiguous_path.json --json
```

[完整输入](examples/ambiguous_path.json) · [完整报告](examples/ambiguous_path.report.json) · 退出码 `1` · `details.resolution.bank.witnesses`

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

选择一个已声明的源节点。只有它在 `details.resolution` 中增加 `witnesses`。按名称排序后深度优先遍历，每个终点、悬空名和循环回到的节点各保留一条路径，路径不保证最短。遇到规范名即停止，其作为源节点时另列出被忽略的 `outgoing` 边。追踪不改变校验和退出码。

<img src="assets/demo.zh-CN.svg" alt="ambiguous_path.json 的终端结果及退出码 1" width="100%">

## 为什么需要 AliasGraphLens

标签字典会随时间不断长出别名：一个标注工具写 `river`，另一个写 `stream`，第三个又把两者合并成 `water`。扁平的 `别名 -> 类别` 表无法告诉你这种增长何时出了问题。常见故障：

- **歧义别名。** `x` 同时映射到 `water` 和 `road`，加载器先取哪个，数据就会被悄悄改成哪个标签。
- **循环。** `y -> z -> y` 永远到不了规范类别，朴素的解析器会死循环或返回垃圾结果。
- **悬空目标。** 别名指向一个既不是规范类别、也不是别名的名字，多见于重命名之后。
- **规范类别同时又是别名。** 一个“最终”标签还带着出边，说明两份文件对什么才是规范类别意见不一。

AliasGraphLens 对每个别名各做一次有向图遍历，报告它到达了哪些规范类别，并给出失败背后的确切证据（循环成员、悬空名称）。

<img src="assets/concept.zh-CN.svg" alt="bank 经 riverside 指向 water，经 verge 指向 road" width="100%">

只有 `bank` 通向两个目标。修正源别名时可以保留 `riverside` 与 `verge` 各自明确的下游映射。

### 只改一处，验证判定边界

在内存中修改通过检查的样例，观察判定如何改变。原文件保持不变。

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

预期摘要

```json
{
  "canonical_classes": 2,
  "aliases": 2,
  "bad_aliases": 2
}
```

## 快速开始

Python 3.11+，纯标准库，无需网络、GPU 或 API 密钥。

```bash
python -m pip install .
aliasgraphlens examples/clean.json
aliasgraphlens examples/flagged.json --json
```

也可以不安装，直接在仓库中运行：

```bash
python aliasgraphlens.py examples/clean.json
python -m aliasgraphlens examples/flagged.json
```

## 工作原理

每个别名是一个节点，每条 `{source, target}` 记录是一条有向边。规范类别是唯一合法的终点。

1. 从每个别名出发做深度优先遍历（按排序顺序，保证输出确定）。
2. 到达规范类别就记录；遇到既不是规范类别、也没有出边的名字，记为*悬空*；遇到当前路径上已有的节点，记为*循环*成员。
3. 触发下表任一规则，该别名即被标记。

| 标记 | 触发条件 |
| --- | --- |
| `ambiguous_or_unresolved` | 到达的不同规范类别数为 **0** 或 **大于 1** |
| `cycle` | 遍历重新进入了自己路径上的节点 |
| `dangling` | 遍历遇到既非规范类别、也非别名来源的名字 |
| `canonical_has_edges` | 该别名本身是规范类别，却还有出边 |

多条路径最终落在**同一个**规范类别（菱形）是合法的，只有不同终点才算歧义。即使另有分支能到达规范类别，只要存在循环仍会被标记，因为映射本身是有问题的。

## 集成示例

### Python 库

`analyze(data, base_dir)` 接收已解析的 JSON 对象，返回可 JSON 序列化的报告。输入非法时抛出 `ValueError`（缺少键时为 `KeyError`）。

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

### CI 门禁

退出码就是契约：`0` 通过，`1` 表示标签体系需要人工复核，`2` 表示输入文件本身有问题。

```yaml
- name: Check label aliases
  run: |
    python -m pip install "git+https://github.com/llwwx/AliasGraphLens.git"
    aliasgraphlens labels/aliases.json --json > alias-report.json
```

在 shell 脚本中，同样的门禁就是 `aliasgraphlens labels/aliases.json || exit 1`。

## 输入契约

单个 UTF-8 JSON 对象。重复键、`NaN`、`Infinity` 以及非对象根节点都会被拒绝。

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| `canonical` | 字符串列表 | 非空，每项为非空字符串，不可重复 |
| `edges` | 对象列表 | 每行含 `source` 和 `target`，均为非空字符串 |
| 不同的 `source` 数量 | 计数 | 最多 1000 个别名 |

```json
{
  "canonical": ["water", "road"],
  "edges": [
    {"source": "river", "target": "water"},
    {"source": "stream", "target": "river"}
  ]
}
```

## 输出契约

报告是确定性的，且仅含 ASCII（`ensure_ascii=True`）。黄金文件与输入放在一起：[clean.report.json](examples/clean.report.json) 和 [flagged.report.json](examples/flagged.report.json)。

| 字段 | 含义 |
| --- | --- |
| `schema_version` | 整数，当前为 `1` |
| `ok` | 仅当没有别名被标记时为 `true` |
| `summary` | `canonical_classes`、`aliases`、`bad_aliases` 计数 |
| `details.resolution` | 每个别名的 `targets`、`dangling`、`cycles`、`flags`（均为已排序列表） |
| `details.bad_aliases` | 被标记别名的排序列表 |

`examples/flagged.report.json` 节选：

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

## CLI 参考

```text
aliasgraphlens [-h] [--version] [--json] input
```

| 参数 | 说明 |
| --- | --- |
| `input` | UTF-8 JSON 输入文件路径 |
| `--json` | 输出完整 JSON 报告，而非人类可读摘要 |
| `--version` | 打印版本号并退出 |

| 退出码 | 含义 |
| --- | --- |
| `0` | 每个别名都恰好解析到一个规范类别 |
| `1` | 输入合法，但至少有一个别名被标记 |
| `2` | 输入非法、文件无法读取或参数错误（错误信息输出到 stderr） |

## 范围与限制

- 只检查**已声明**的图。标签按区分大小写的精确字符串比较，不会推断 `Car` 与 `car` 是同一个意思。
- 每个文件最多 1000 个不同的别名来源。解析使用递归，因此单条链深度超过约 990 个别名时，会以 `alias chain too deep`（退出码 `2`）报错，而不是崩溃。
- 不自动修复、合并或改写输入：只报告，由你决定。
- 不是整个数据集格式的校验器，只理解上述 `canonical` / `edges` 契约。
- 报告不含时间戳或机器相关数据，可放心做 diff 并提交。

## 开发与验证

<img src="assets/badges.zh-CN.svg" alt="python 3.11+, dependencies 0, version 0.1.0, ruff 0.17.8, license 0BSD" height="22">

CI 工作流（[.github/workflows/ci.yml](.github/workflows/ci.yml)）在 Linux、Windows、macOS 上以 Python 3.11 和 3.12 运行：

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

`tools/check_release.py` 会在仓库目录之外运行*已安装*的 CLI，并与提交的黄金报告比对。参见 [CONTRIBUTING](CONTRIBUTING.md) 与 [CHANGELOG](CHANGELOG.md)。

## 许可证

[0BSD](LICENSE)：随意使用，无需署名。
