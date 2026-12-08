"""loop —— 唯一心跳：事件队列 + 定时器 + 单写者派发。

契约（kernel.md「loop 模块契约 v0.1」）：
- 全内核只有 run() 所在线程写 Journal 与 KernelState。
- post() 是外部唯一入口：入队即返回（"永不阻塞"对内核自己同样成立）。
- 信号处理函数只置标志位；halt 事件由主线程铸造，走同一 WAL 路径。
- halt 前排空队列：已 post 的事件必须先记账，不许静默丢弃。
- 定时器到期 = 铸造 tick 事件，与外部事件走完全相同的 append→fold 路径，无特权通道。
"""
from __future__ import annotations

import heapq
import itertools
import queue
import signal
import time

from .event import Event, emit
from .journal import Journal
from .state import KernelState, fold

_IDLE_POLL = 0.05  # 无定时器时 halt 标志的间隔（秒）


class Loop:
    def __init__(self, journal: Journal):
        self.journal = journal
        self.queue: "queue.Queue[Event]" = queue.Queue()
        # 堆元素：(到期 ts, seq, 事件类型, payload, source, 周期|None)
        # seq 为 itertools.count 计数器：due 相同时避免继续比较 dict 而崩堆。
        self._timers: list = []
        self._seq = itertools.count()
        self._halt = False      # 信号置位：请求停机
        self._stopped = False   # halt 事件已落盘：停机成为事实
        self.state: KernelState | None = None

    # ---------- 外部入口 ----------

    def post(self, event: Event) -> None:
        """外部事件唯一入口。任何线程可调；入队即返回。"""
        self.queue.put(event)

    def call_later(self, delay: float, type_: str, payload: dict | None = None,
                   source: str = "timer") -> None:
        self._push_timer(time.monotonic() + delay, type_, payload, source, None)

    def every(self, interval: float, type_: str, payload: dict | None = None,
              source: str = "timer") -> None:
        """周期定时器。按 due+interval 重排，不累积漂移。"""
        self._push_timer(time.monotonic() + interval, type_, payload, source, interval)

    def request_halt(self, *_sig: object) -> None:
        """信号处理函数：只置标志位，不做任何其他事。"""
        self._halt = True

    # ---------- 主循环 ----------

    def run(self) -> KernelState:
        self._install_signals()
        self._inject(emit("system.start", source="loop"))
        while not self._stopped:
            if self._halt:
                # 停机前排空队列：已 post 的事件必须先记账，不许静默丢弃
                while not self.queue.empty():
                    self._inject(self.queue.get_nowait())
                self._inject(emit("system.halt", source="loop"))
                break
            timeout = self._next_timeout()
            try:
                event = self.queue.get(timeout=timeout)
            except queue.Empty:
                self._fire_due_timers()
                continue
            self._inject(event)
        # 保险网：halt 由定时器触发时，队列里可能还有未记账事件，全部落盘
        while not self.queue.empty():
            self._inject(self.queue.get_nowait())
        self.journal.close()
        assert self.state is not None
        return self.state

    # ---------- 内部：全内核唯一写路径 ----------

    def _inject(self, event: Event) -> None:
        self.journal.append(event)  # WAL：先记账
        base = self.state if self.state is not None else KernelState.initial(event.ts)
        self.state = fold(base, event)  # 后办事
        if event.type == "system.halt":
            self._stopped = True

    def _push_timer(self, due: float, type_: str, payload: dict | None,
                    source: str, interval: float | None) -> None:
        heapq.heappush(self._timers,
                       (due, next(self._seq), type_, payload or {}, source, interval))

    def _fire_due_timers(self) -> None:
        if self._halt or self._stopped:
            return  # 停机流程中：不再产生新事件
        now = time.monotonic()
        while self._timers and self._timers[0][0] <= now:
            due, _seq, type_, payload, source, interval = heapq.heappop(self._timers)
            self._inject(emit(type_, source=source, payload=payload))
            if interval is not None:
                self._push_timer(due + interval, type_, payload, source, interval)

    def _next_timeout(self) -> float:
        if self._timers:
            return max(0.0, self._timers[0][0] - time.monotonic())
        return _IDLE_POLL

    def _install_signals(self) -> None:
        signal.signal(signal.SIGTERM, self.request_halt)
        signal.signal(signal.SIGINT, self.request_halt)
