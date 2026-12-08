"""Event 边界验收：深度不可变、严格解码、损坏日志定位。"""
from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import FrozenInstanceError

from xuanos.core import (
    Event,
    EventDecodeError,
    Journal,
    JournalCorruptionError,
    emit,
)


class TestEventImmutability(unittest.TestCase):
    def test_nested_payload_is_frozen_and_detached(self):
        source = {"text": "原始", "nested": {"count": 1}, "items": [1, {"ok": True}]}
        event = emit(
            "demo.event",
            source="test",
            payload=source,
            clock=lambda: 1.0,
            wall_clock=lambda: 100.0,
        )

        source["text"] = "外部修改"
        source["nested"]["count"] = 99
        source["items"][1]["ok"] = False
        self.assertEqual(event.payload["text"], "原始")
        self.assertEqual(event.payload["nested"]["count"], 1)
        self.assertEqual(event.payload["items"][1]["ok"], True)

        with self.assertRaises(FrozenInstanceError):
            event.source = "other"
        with self.assertRaises(TypeError):
            event.payload["text"] = "内部修改"
        with self.assertRaises(TypeError):
            event.payload["nested"]["count"] = 2
        with self.assertRaises(TypeError):
            event.payload["items"][0] = 2
        with self.assertRaises(TypeError):
            event.payload["items"][1]["ok"] = False

    def test_direct_constructor_uses_same_boundary(self):
        source = {"nested": {"n": 1}}
        event = Event(
            id="event-1",
            ts=1,
            wall=100,
            source="test",
            type="demo.event",
            payload=source,
        )
        source["nested"]["n"] = 2
        self.assertEqual(event.payload["nested"]["n"], 1)
        with self.assertRaises(TypeError):
            event.payload["nested"]["n"] = 3

    def test_circular_payload_is_rejected(self):
        payload = {}
        payload["self"] = payload
        with self.assertRaisesRegex(ValueError, "循环引用"):
            emit("demo.event", source="test", payload=payload)


class TestEventDecoding(unittest.TestCase):
    def test_json_round_trip_preserves_data(self):
        payload = {"text": "你好", "nested": {"items": [1, 2]}}
        event = emit(
            "speech.recognized",
            source="senses",
            payload=payload,
            clock=lambda: 1.0,
            wall_clock=lambda: 100.0,
        )

        line = event.to_line()
        self.assertEqual(json.loads(line)["payload"], payload)
        restored = Event.from_line(line)
        self.assertEqual(restored, event)
        self.assertEqual(restored.to_line(), line)

    def test_invalid_lines_raise_event_decode_error(self):
        valid = {
            "id": "event-1",
            "ts": 1.0,
            "wall": 100.0,
            "source": "test",
            "type": "demo.event",
            "payload": {},
            "causation": None,
        }
        missing = dict(valid)
        del missing["id"]
        unknown = dict(valid, extra=1)
        non_finite = dict(valid, ts=float("nan"))
        cases = {
            "broken_json": "{",
            "not_an_object": "[]",
            "missing_field": json.dumps(missing),
            "unknown_field": json.dumps(unknown),
            "wrong_field_type": json.dumps(dict(valid, id=1)),
            "wrong_payload_type": json.dumps(dict(valid, payload=[])),
            "non_finite_time": json.dumps(non_finite),
        }
        for name, line in cases.items():
            with self.subTest(name=name):
                with self.assertRaises(EventDecodeError):
                    Event.from_line(line)


class TestJournalCorruption(unittest.TestCase):
    def test_replay_stops_at_corrupt_line_with_location(self):
        with tempfile.TemporaryDirectory() as directory:
            path = f"{directory}/journal.jsonl"
            first = emit(
                "system.start",
                source="test",
                clock=lambda: 1.0,
                wall_clock=lambda: 100.0,
            )
            with open(path, "w", encoding="utf-8") as file:
                file.write(first.to_line() + "\n")
                file.write('{"id":\n')
                file.write(first.to_line() + "\n")

            journal = Journal(path)
            try:
                events = journal.replay()
                self.assertEqual(next(events), first)
                with self.assertRaises(JournalCorruptionError) as caught:
                    next(events)
                self.assertEqual(caught.exception.path, path)
                self.assertEqual(caught.exception.line_number, 2)
                self.assertIsInstance(caught.exception.__cause__, EventDecodeError)
                self.assertIn(f"{path}:2", str(caught.exception))
            finally:
                journal.close()


if __name__ == "__main__":
    unittest.main()
