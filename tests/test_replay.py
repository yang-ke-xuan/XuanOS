# -*- coding: utf-8 -*-
"""loop 模块唯一验收：kill -9 语义 = 重放结果与 live 终态逐比特一致。"""
from __future__ import annotations

import tempfile
import unittest

from xuanos.core import Event, Journal, KernelState, Loop, Phase, replay


class TestReplayConsistency(unittest.TestCase):
    def _run_kernel(self, path: str) -> KernelState:
        loop = Loop(Journal(path))
        loop.every(0.02, "tick.heartbeat")                     # 周期心跳
        loop.call_later(0.07, "demo.poke", {"n": 1}, source="test")
        loop.call_later(0.11, "demo.poke", {"n": 2}, source="test")
        loop.call_later(0.09, "unknown.garbage", source="test")  # 未知事件
        loop.call_later(0.15, "system.halt", source="test")     # 定时停机
        return loop.run()

    def test_kill_and_replay(self):
        with tempfile.TemporaryDirectory() as d:
            path = f"{d}/journal.jsonl"

            final = self._run_kernel(path)                 # 1. 活着跑完
            with open(path, encoding="utf-8") as f:
                events = [Event.from_line(l) for l in f if l.strip()]
            revived = replay(events)                        # 2. 死而复活

            self.assertEqual(revived, final)                # 逐比特一致
            self.assertEqual(final.phase, Phase.SLEEP)
            self.assertEqual(events[0].type, "system.start")
            self.assertEqual(events[-1].type, "system.halt")
            self.assertGreaterEqual(final.tick_count, 5)    # 心跳确实在跳
            # 未知事件记账了但没有副作用
            self.assertIn("unknown.garbage", [e.type for e in events])

    def test_sigterm_graceful_halt(self):
        """kill -15 语义：信号 → 标志位 → 排空队列 → halt 事件落盘。"""
        with tempfile.TemporaryDirectory() as d:
            path = f"{d}/journal.jsonl"
            loop = Loop(Journal(path))
            loop.every(0.02, "tick.heartbeat")
            import threading
            threading.Timer(0.12, loop.request_halt).start()
            final = loop.run()
            with open(path, encoding="utf-8") as f:
                events = [Event.from_line(l) for l in f if l.strip()]
            self.assertEqual(replay(events), final)
            self.assertEqual(events[-1].type, "system.halt")


if __name__ == "__main__":
    unittest.main()
