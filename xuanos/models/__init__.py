"""models/ —— 推理引擎适配器：实现引擎抽象 API（load/unload/prefill/decode/
slot_save/slot_restore），v0.1 后端为 llama.cpp，未来增加 Triton/FlagGems 引擎。

撞名警示：模型生命周期"调度"是内核，住 core/scheduler.py；本目录是
被调度的执行器，不决定谁活谁死。
"""
from __future__ import annotations
