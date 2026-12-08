"""senses/ —— 感知驱动服务：麦克风阵列、唤醒词、VAD、视觉检测（YOLO）接入。

一切刺激在此转成 Event，经 bus 进内核；本目录不做任何判决。
"""
from __future__ import annotations
