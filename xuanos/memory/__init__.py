"""memory/ —— 记忆宫殿服务：工作/情景/长期记忆的存储格式与检索策略。

撞名警示：换页"机制"（KV 驻留/唤醒、RAM/zram/SSD 分级执行）是内核，
住 core/pager.py（TCB）；本目录管记忆"内容"怎么存怎么取。
"""
from __future__ import annotations
