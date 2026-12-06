"""XuanOS 内核：事件循环 + 状态机。

一切刺激统一为 Event（中断向量），一切子系统通过 on/emit 挂载，
只有主循环可以修改状态（单写者原则）。推理在独立进程，主循环永不阻塞。
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Awaitable, Callable


class State(Enum):
    SLEEP = auto()          # 深度休眠：只留唤醒词
    IDLE = auto()           # 待机：常开感知在线
    LISTENING = auto()      # 在听
    THINKING = auto()       # 在推理（本地或云端）
    SPEAKING = auto()       # 在说
    WORKING = auto()        # 云端 Agent 在干活
    CONSOLIDATING = auto()  # 睡眠巩固中


@dataclass
class Event:
    type: str                     # "wake" | "speech_end" | "timer" | "battery_low" | ...
    source: str                   # 产生者："senses.wakeword" / "drives" / "ssh" / ...
    payload: dict[str, Any] = field(default_factory=dict)
    ts: float = field(default_factory=time.time)


Handler = Callable[[Event, "XuanOS"], Awaitable[None]]


class XuanOS:
    def __init__(self) -> None:
        self.queue: asyncio.Queue[Event] = asyncio.Queue()
        self.state: State = State.IDLE
        self.handlers: dict[str, list[Handler]] = {}

    def on(self, event_type: str, handler: Handler) -> None:
        self.handlers.setdefault(event_type, []).append(handler)

    async def emit(self, event: Event) -> None:
        await self.queue.put(event)

    def transition(self, new_state: State) -> None:
        # TODO: 状态进入/退出钩子（模型加载策略、传感器开关挂在这里）
        self.state = new_state

    async def run(self) -> None:
        while True:
            event = await self.queue.get()
            for handler in self.handlers.get(event.type, []):
                await handler(event, self)


async def _demo() -> None:
    """最小演示：两个子系统通过事件对话。"""
    os_ = XuanOS()

    async def on_wake(event: Event, ctx: XuanOS) -> None:
        ctx.transition(State.LISTENING)
        await ctx.emit(Event(type="speech_end", source="demo", payload={"text": "你好"}))

    async def on_speech(event: Event, ctx: XuanOS) -> None:
        ctx.transition(State.THINKING)
        print(f"[xuanos] 听到: {event.payload['text']} (state={ctx.state.name})")
        ctx.transition(State.IDLE)

    os_.on("wake", on_wake)
    os_.on("speech_end", on_speech)
    await os_.emit(Event(type="wake", source="demo"))

    task = asyncio.create_task(os_.run())
    await asyncio.sleep(0.1)
    task.cancel()


if __name__ == "__main__":
    asyncio.run(_demo())
