"""journal —— 先记账，后办事（WAL）。

契约（kernel.md「loop 模块契约 v0.1」）：
- append 成功才允许派发；append 失败 = fail-stop（调用方负责停机）。
- v0.1 逐事件 flush+fsync（正确性优先）；上 Jetson 后按安全文档分档
  （gate 权限事件逐条刷，感知事件批量 1s 刷）。
- 本类故意不加锁：单写者原则下任何"线程安全"都是自我实现的预言。
- 重放遇到损坏事件即 fail-stop，异常携带路径与行号；绝不静默跳过。
"""
from __future__ import annotations

import os
from typing import Iterator, TextIO

from .event import Event, EventDecodeError


class JournalCorruptionError(ValueError):
    """日志中的某一行不是合法 Event。"""

    def __init__(self, path: str, line_number: int, reason: str):
        self.path = path
        self.line_number = line_number
        self.reason = reason
        super().__init__(f"日志损坏 {path}:{line_number}: {reason}")


class Journal:
    def __init__(self, path: str, flush_policy: str = "always"):
        if flush_policy not in ("always", "never"):
            raise ValueError(f"未知 flush 策略: {flush_policy}")
        self.path = path
        self.flush_policy = flush_policy
        self._f: TextIO = open(path, "a", encoding="utf-8")

    def append(self, event: Event) -> None:
        self._f.write(event.to_line() + "\n")
        if self.flush_policy == "always":
            self._f.flush()
            os.fsync(self._f.fileno())

    def close(self) -> None:
        self._f.close()

    def replay(self) -> Iterator[Event]:
        with open(self.path, encoding="utf-8") as f:
            for line_number, line in enumerate(f, start=1):
                if line.strip():
                    try:
                        yield Event.from_line(line)
                    except EventDecodeError as exc:
                        raise JournalCorruptionError(
                            self.path, line_number, str(exc)
                        ) from exc
