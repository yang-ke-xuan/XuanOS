"""gate/ —— 身份感知服务：声纹（CAM++）与人脸特征的推理接入。

注意撞名：权限"判决"机制（白名单、确认流、Decide()）是内核，
住 core/gate.py（TCB）；本目录只放感知推理——模型相关，第一问出局，是服务。
产出（声纹分数、人脸比对结果）经 bus 上交内核 gate 消费。
"""
from __future__ import annotations
