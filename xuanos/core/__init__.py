"""XuanOS 内核（core/）：事件循环、状态折叠、日志。

契约见 docs/kernel.md「loop 模块契约 v0.1」。
"""
from __future__ import annotations

from .event import Event, EventDecodeError, emit
from .journal import Journal, JournalCorruptionError
from .loop import Loop
from .state import KernelState, Phase, fold, replay

__all__ = [
    "Event",
    "EventDecodeError",
    "emit",
    "Journal",
    "JournalCorruptionError",
    "Loop",
    "KernelState",
    "Phase",
    "fold",
    "replay",
]
