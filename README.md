# XuanOS

**XuanOS — an open-source agentic OS for resident agents on the edge.**

**面向边缘具身智能体的操作系统** —— 小瑄的神经系统。

> 8GB 统一内存上，一个以主模型为调度核心的智能体内核：
> 管理异构模型的生死、记忆的分层、身体的权限、内驱力的节律。
> 桌面机器人"小瑄"是它的第一个整机形态。

## 架构

```
硬件（Jetson Orin Nano 8GB）
 └─ Linux（管晶体管）
     └─ XuanOS 运行时（管模型、记忆、任务、权限）  ← 本仓库
         └─ 异构模型栈：VLM · ASR · 声纹 · TTS · 检测 · 云端 LLM
```

机制与策略分离：确定性运行时是内核（门禁、调度、事件循环），
模型是内核的语义协处理器（判断外包，控制权不外放）。

## 模块

| 模块 | 职责 |
|---|---|
| `core/` | 事件循环、状态机、调度决策（心跳） |
| `memory/` | 工作/情景/长期三层记忆，统一内存约束下的换入换出 |
| `models/` | 模型生命周期：加载、卸载、swap、云端路由 |
| `gate/` | 权限门：身份分级、命令白名单、高危确认（纯确定性） |
| `senses/` | 感知接入：唤醒词、VAD、声纹、视觉、FaceID |
| `voice/` | 语音合成（CosyVoice）与声音身份资产 |
| `body/` | 身体驱动：舵机、底盘、灯光、家居网关 |
| `drives/` | 内驱力：内感受信号 → 内生事件 |
| `api/` | 本地 API |

## 状态

v0.1 — 行走骨架：事件溯源内核（WAL journal + 纯函数 fold + 单写者 loop），
Event 深度不可变，日志严格解码并在损坏时 fail-stop。

验收（Python ≥ 3.9）：

```bash
python3 -W error::DeprecationWarning -m unittest discover -s tests -t .
```

当前 9 项测试；已在 Python 3.9.6、3.12.16、3.15.2 通过。
契约与裁决记录见 `docs/kernel.md` 末节。

## 硬件基线

Jetson Orin Nano 8GB · JetPack 7.x · MAXN_SUPER
实测基线见仓库外文档：《Omni 基准测试报告》《CosyVoice 测试报告》《语音合成链路技术文档》。

## License

- 代码：[Apache-2.0](LICENSE)
- 文档与设计：[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
- 声音资产以及“小瑄 / XuanOS”名称与标识不随上述许可证授权。
