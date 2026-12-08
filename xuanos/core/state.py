"""state —— 内核状态的单一折叠点。

契约（kernel.md「loop 模块契约 v0.1」）：
- fold 是纯函数：(state, event) -> state。禁止读取时钟、随机数、IO ——
  事件必须自带其需要的一切。这是 journal 重放与 live 逐比特一致的根本原因。
- replay(events) 与生派发共用同一个 fold —— 一致性是构造保证，不是测试侥幸。
- 未知事件 = 空操作（状态不变），重放自然一致。
- Phase 枚举与 kernel.md 状态机一致。
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable

from .event import Event


class Phase(Enum):
    SLEEP = "sleep"
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"
    WORKING = "working"
    CONSOLIDATING = "consolidating"


@dataclass(frozen=True)
class KernelState:
    phase: Phase
    tick_count: int = 0
    started_ts: float = 0.0
    last_event_id: str | None = None

    @staticmethod
    def initial(ts: float) -> "KernelState":
        return KernelState(phase=Phase.IDLE, started_ts=ts)


def fold(state: KernelState, event: Event) -> KernelState:
    """唯一的状态转移函数。新增事件语义 = 在这里加分支，别无他处。"""
    if event.type == "tick.heartbeat":
        return KernelState(phase=state.phase, tick_count=state.tick_count + 1,
                           started_ts=state.started_ts, last_event_id=event.id)
    if event.type == "system.start":
        return KernelState(phase=Phase.IDLE, tick_count=state.tick_count,
                           started_ts=event.ts, last_event_id=event.id)
    if event.type == "system.halt":
        return KernelState(phase=Phase.SLEEP, tick_count=state.tick_count,
                           started_ts=state.started_ts, last_event_id=event.id)
    # 未知事件：空操作。审计可见（事件已在 journal 中），状态不变。
    return KernelState(phase=state.phase, tick_count=state.tick_count,
                       started_ts=state.started_ts, last_event_id=state.last_event_id)


def replay(events: Iterable[Event]) -> KernelState | None:
    """从空缓存重放到最新状态 —— '死而复生'的语义核心。"""
    state: KernelState | None = None
    for e in events:
        base = state if state is not None else KernelState.initial(e.ts)
        state = fold(base, e)
    return state
