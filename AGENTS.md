# XuanOS 仓库工作约定（AI 协作者先读我）

XuanOS：面向边缘常驻智能体的开源 Agentic OS（v0.1 施工中）。
内核设计契约见 `docs/kernel.md`；本文件是写代码前必须遵守的硬规则。

## Python 兼容区间：[3.9, ∞)——下有底线，上无封顶（硬性，违反即打回）

- 每个 `.py` 文件（含 `tests/`）**紧跟模块 docstring 之后的第一行**必须是：
  `from __future__ import annotations`
- 每一行 Python 必须同时通过两界：
  - **下界 3.9**：在 Python 3.9 上运行通过（开发机实测 3.9.6，
    `python3 -W error::DeprecationWarning -m unittest discover -s tests -t .` 是下界验证，必须绿）；
  - **上界 ∞**：在 3.10/3.11/3.12/3.13/3.14 及未来所有新版本上同样通过。
    禁止押注任何会被后续版本移除或改义的特性：已移除的废弃模块/API
    （`distutils`、`imp`、`asyncio` 的 `loop=` 参数、`collections` 旧别名等）一律禁用；
    不得依赖"当前版本碰巧这样"的行为。
- 为保下界，**禁止**一切运行期求值的新语法（无论多优雅）：`match` 语句、
  `isinstance(x, int | str)` 这类注解之外的 `X | Y`、3.10+ 才有的标准库特性。
- 注解内部的新写法是**允许的**（`str | None`、`dict | None`、`KernelState | None`）——
  future 开关使注解不求值、只存字符串，这正是引入它的目的。
- 为什么写死：vibe 生成的代码默认滑向训练数据里的"最新主流写法"。不设此条，
  破下界 → 仓库悄悄 3.12-only，边缘老板子与旧环境全跑不了；
  破上界 → 悄悄用上将被移除的废弃 API，明年的新版本全崩。屎山双向而来。
- **活探针**：未来的废弃清单今天列不完（3.15 会废弃什么没人知道），
  故测试命令带 `-W error::DeprecationWarning`——任何 API 被官方标记废弃的**当天**，
  测试即红，而不是三年后移除时才崩。废弃警告 = 今天的失败。
- 验收：新文件缺 future 行，或破任一界 → 直接打回重生成，不评审其余部分。
