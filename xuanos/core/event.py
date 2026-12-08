"""XuanOS 事件 schema —— 内核唯一通货。

契约（kernel.md「loop 模块契约 v0.1」）：
- Event 是深度不可变值对象；payload 构造时递归冻结，journal 中每行一个 JSON 对象。
- ts 取自单调钟（time.monotonic）：排序、超时、重放的唯一时间依据；
  wall 取自墙钟（time.time）：仅供展示与审计。重放时两者都取自事件本身。
- causation 指向导致本事件的父事件 id，构成审计因果链。
- from_line 不假设输入可信；格式、字段或类型错误统一抛出 EventDecodeError。
"""
from __future__ import annotations

import json
import math
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


class EventDecodeError(ValueError):
    """一行文本无法解析为合法 Event。"""


def _finite_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} 必须是数值")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} 超出浮点数范围") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} 必须是有限数值")
    return result


def _freeze_json(value: object, path: str, active: set[int] | None = None) -> object:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{path} 含非有限浮点数")
        return value

    if active is None:
        active = set()
    if isinstance(value, Mapping):
        identity = id(value)
        if identity in active:
            raise ValueError(f"{path} 存在循环引用")
        active.add(identity)
        try:
            result = {}
            for key, item in value.items():
                if not isinstance(key, str):
                    raise TypeError(f"{path} 的键必须是 str")
                result[key] = _freeze_json(item, f"{path}.{key}", active)
        finally:
            active.remove(identity)
        return MappingProxyType(result)
    if isinstance(value, (list, tuple)):
        identity = id(value)
        if identity in active:
            raise ValueError(f"{path} 存在循环引用")
        active.add(identity)
        try:
            return tuple(
                _freeze_json(item, f"{path}[{index}]", active)
                for index, item in enumerate(value)
            )
        finally:
            active.remove(identity)
    raise TypeError(f"{path} 含非 JSON 值: {type(value).__name__}")


def _thaw_json(value: object) -> object:
    if isinstance(value, Mapping):
        return {key: _thaw_json(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_json(item) for item in value]
    return value


@dataclass(frozen=True)
class Event:
    id: str
    ts: float            # 单调钟秒
    wall: float          # 墙钟秒
    source: str          # 发射者："loop" / "timer" / "system" / 服务名
    type: str            # 点分型："tick.heartbeat" / "system.halt" / ...
    payload: Mapping[str, object] = field(default_factory=dict)
    causation: str | None = None

    def __post_init__(self) -> None:
        for name in ("id", "source", "type"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise TypeError(f"{name} 必须是 str")
            if not value:
                raise ValueError(f"{name} 不能为空")
        object.__setattr__(self, "ts", _finite_float(self.ts, "ts"))
        object.__setattr__(self, "wall", _finite_float(self.wall, "wall"))
        if self.causation is not None and not isinstance(self.causation, str):
            raise TypeError("causation 必须是 str 或 None")
        if not isinstance(self.payload, Mapping):
            raise TypeError("payload 必须是 JSON 对象")
        object.__setattr__(self, "payload", _freeze_json(self.payload, "payload"))

    def to_line(self) -> str:
        data = {
            "id": self.id,
            "ts": self.ts,
            "wall": self.wall,
            "source": self.source,
            "type": self.type,
            "payload": _thaw_json(self.payload),
            "causation": self.causation,
        }
        return json.dumps(
            data, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )

    @staticmethod
    def from_line(line: str) -> "Event":
        try:
            data = json.loads(line)
        except (json.JSONDecodeError, RecursionError) as exc:
            raise EventDecodeError(f"不是可解析的 JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise EventDecodeError("JSON 顶层必须是对象")

        expected = {"id", "ts", "wall", "source", "type", "payload", "causation"}
        missing = sorted(expected - data.keys())
        unknown = sorted(data.keys() - expected)
        if missing or unknown:
            details = []
            if missing:
                details.append("缺少字段: " + ", ".join(missing))
            if unknown:
                details.append("未知字段: " + ", ".join(unknown))
            raise EventDecodeError("; ".join(details))
        try:
            return Event(**data)
        except (TypeError, ValueError, RecursionError) as exc:
            raise EventDecodeError(f"字段校验失败: {exc}") from exc


def emit(
    type_: str,
    source: str,
    payload: Mapping[str, object] | None = None,
    causation: str | None = None,
    *,
    clock=time.monotonic,
    wall_clock=time.time,
) -> Event:
    """铸造事件：全内核唯一的 stamping 入口。"""
    return Event(
        id=uuid.uuid4().hex,
        ts=clock(),
        wall=wall_clock(),
        source=source,
        type=type_,
        payload=payload if payload is not None else {},
        causation=causation,
    )
