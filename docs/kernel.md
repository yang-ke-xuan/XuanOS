# XuanOS 内核设计（core/ 解剖图）

> 微内核路线：可信计算基最小化，能做成服务的绝不进内核。
> 状态：草案 v1（2026-12-07），未提交 git。

## 设计哲学

- **模型可选**：内核永不依赖 LLM 才能运转。脑服务通过"语义协处理器端口"提供判决（路由/升级），脑不在时内核降级运行——断网保底的结构基础。
- **永不阻塞**：推理全在外部进程，内核只发请求不等结果。
- **崩溃可恢复**：init 看门狗重启 + journal 事件重放 = "死而复生不失忆"。
- **TCB 最小**：`gate` + `pager` + `journal` 三模块构成可信计算基，全部可审计。

## 内核准入判据（三问，2026-12-07 定稿）

新功能要进内核，三问全过才行：

1. **可移植性**：换模型、换开发板，还能跑吗？过不了 → 服务层或技能层（一切模型相关、硬件相关的功能天然出局）。
2. **必要性**：它仲裁共享资源吗（内存分级、唤醒时机、模型加载）？是别人必须信任的执行点吗（权限、审计）？都不是、且能做成普通服务 → 挂 bus，禁入内核。口诀：能做成服务的绝不进内核。
3. **生存性**：脑缺席时，内核是显式降级还是静默腐坏？要求 gate fail-closed、journal 照写、唤醒照响、Decide() 显式报"无法判决"。允许"没用"（植物人态），不允许"失信"。

**定位锚点**：LLM 不是 CPU（执行基底是 ARM 核），是**语义协处理器**——x87 数学协处理器与无头 Linux 是先例：内核消费它，不依赖它。证据在我们自己的设计里：脑可被换（model-scheduler 换脑）、被暂停（SLEEP/CONSOLIDATING）、被换页（pager 把 KV 换去 SSD）——基底没有这些状态。

**无脑降级态 = 植物人态**：皮层（认知）离线，脑干（loop/physio/gate/journal）照常运转；反射层（规则/小模型）保留脊髓反射级的反应。journal 重放使脑恢复后能读到自己离线期间的记录——这一点超越生物原型，是"死而复生不失忆"的具体含义。

## 内核模块（12 个，四类）

### 一、调度类

| 模块 | 职能 | OS 对应物 |
|---|---|---|
| `loop` | 事件循环：唯一心跳、中断分发、单写者原则 | 调度器 + 中断处理 |
| `state` | 状态机 + 转移钩子（进/出状态时加载与挂起什么） | 进程状态管理 |
| `model-scheduler` | 模型生命周期执行：加载/卸载/换脑/预算强制（消费 stack.yaml） | 进程管理器 |

状态枚举：SLEEP / IDLE / LISTENING / THINKING / SPEAKING / WORKING / CONSOLIDATING。

### 二、资源类

| 模块 | 职能 | OS 对应物 |
|---|---|---|
| `memory-pager` | 换页**机制**：cgroup reclaim 原语、swap 优先级控制、KV 驻留/唤醒执行（策略归 memory/ 服务） | VM 子系统 |
| `physio` | 生理引擎：驱力 ODE 积分、心跳 tick、昼夜振荡器、内感受事件发射 | 内核定时器 + 自主神经 |
| `timesvc` | 时间服务：时钟、定时器、相对时间渲染 | clock/timer |
| `config` | 配置加载 + 首启自校准编排（roofline → hardware.yaml） | device tree + sysctl |

### 三、信任类

| 模块 | 职能 | OS 对应物 |
|---|---|---|
| `gate` | 权限门：身份判决（消费声纹/人脸结果）、三级权限、命令白名单、确认流。纯确定性，内核唯一安全根。含 **`Decide()` 判定原语**：`Decide(question, options, context) → {choice, probability}`，双后端——本地 LLM+约束解码（离线可用，默认）/ Jev 兼容决策模型端点（即插即用） | syscall 权限检查 + System 1 决策层 |
| `journal` | 事件日志：每个事件落盘——审计 + 情景记忆原料 + 崩溃重放 | 日志文件系统 |

### 四、生存与通信类

| 模块 | 职能 | OS 对应物 |
|---|---|---|
| `init` | 启动序列（自校准→身份→感官）、关机序列（巩固→驻留→断电）、看门狗 + 日志重放 | init 系统 + 看门狗 |
| `bus` | 事件总线（内部）+ 传输适配（对引擎服务/外部的 WS/HTTP） | IPC |
| `probe` | 探针与记账：延迟/内存/成本指标采集 | accounting |

## 体量目标

内核 < 5000 行 Python；TCB 三模块（gate/pager/journal）< 1500 行且零外部依赖。

## 内核之外（服务层，禁入内核）

推理引擎、记忆宫殿存储与检索策略、感知驱动、CosyVoice、身体控制、云端 Agent、技能——全部通过 bus 挂接、受 gate 管辖、被 model-scheduler 调度。

## 待研究：KV cache 分级存储

- [ ] MiniMax M4 KV-on-SSD 方法论调研（见 papers/ 笔记）

---

## 附录：Decide() 原语后端候选（2026-12 调研）

决策模型品类 2026-09 由 TypeSafe Jev 引爆后，开源轻量选项已成军，按边缘适配度排序：

| 模型 | 规模 | 协议 | 边缘适配 |
|---|---|---|---|
| **kev**（jaredpalmer） | **0.5B**（Qwen2.5-0.5B 底座 + 并联判断头） | Apache-2.0 | ✅ 首选：fp16 ~1GB / int4 ~0.4GB，单次前向 18ms 判 6 问，Apple Silicon+CUDA，可 LoRA 自训 |
| StartLux-Decision | 0.8B/2B/4B/9B/27B 全档 | Apache-2.0 | ✅ 0.8B 档可用，公开榜单曾登顶 |
| Intern-Decision（上海 AI Lab） | 0.8B/2B/4B，多模态 | 开源 | ✅ 0.8B 档可用，比 Jev 快 2-3× |
| Strands Decider（Amazon） | 2B | 开源 | 🟡 边缘优化定位，稍大 |
| Cloudflare Clef | 27B | Apache-2.0 | ❌ 6GB，塞不进 8GB |

**默认后端路线**：kev（int4）——决策层器官落地成本约 0.4-1GB 内存 + 毫秒级延迟，完全进得去 XuanOS 预算表。接口层保持 Jev 兼容，可随时换马。

---

## 附录：loop 模块契约 v0.1（2026-12-07；事件边界加固于 2026-12-08）

状态：已实现，验收通过（重放、Event 边界与源码兼容性共 9 项）。**裁决状态：R1–R7、D1 已全部通过——v0.0 系测试探针代码，v0.1 为重新开发的唯一事实。**代码：`xuanos/core/{event,journal,state,loop}.py`，零依赖纯标准库。

### 事件 schema（内核第一行）

| 字段 | 类型 | 语义 |
|---|---|---|
| id | str(hex uuid) | 全局唯一 |
| ts | float | 单调钟秒（time.monotonic）——排序、超时、重放唯一依据 |
| wall | float | 墙钟秒（time.time）——仅展示与审计 |
| source | str | 发射者：loop / timer / system / 服务名 |
| type | str | 点分型：tick.heartbeat / system.halt / … |
| payload | 构造后只读 Mapping | JSON 对象；构造时递归冻结，序列化时还原为对象/数组 |
| causation | str\|null | 父事件 id，审计因果链 |

- Event 为 frozen dataclass；payload 的输入容器与内部状态隔离，嵌套对象只读、数组转为 tuple，禁止外部事后修改与循环引用。
- `Event(...)`、`emit()`、`from_line()` 共用构造校验：文本字段非空、时间为有限数值、payload 仅含 JSON 值。journal 每行一个七字段齐全的 JSON 对象。
- `from_line()` 的格式/字段/类型错误统一抛出 `EventDecodeError`；`Journal.replay()` 转为带路径和行号的 `JournalCorruptionError` 并 fail-stop，绝不静默跳过损坏记录。修复走独立流程。
- 重放时 ts/wall 取自事件本身；**fold 内禁止读取时钟/随机数/IO**（纯函数）——live 与重放逐比特一致是构造保证，不是测试侥幸。

### 铁律（实现中强制）

1. WAL：append 成功才派发；append 失败 = fail-stop。
2. 单写者：全内核只有 `loop.run()` 线程写 Journal 与 KernelState；`post()` 入队即返回，任何线程可调。
3. 信号处理函数只置标志位；halt 事件由主线程铸造，走同一 WAL 路径。
4. 停机时队列已 post 事件全部落盘，不许静默丢弃。
5. 定时器到期 = 铸造 tick 事件，与外部事件同路径（append→fold），无特权通道。
6. 未知事件 = 空操作 fold；记账但不产生效果。

### 裁决记录

- **R1**：bring-up 计划第 3 步的"状态转移空表"未建——死代码违反行数预算；fold 暂用显式分支，第一个真实转移需求出现时再以表驱动重写。
- **R2**：phase 语义内联于 fold（start→IDLE、halt→SLEEP），heartbeat 只计 tick_count 不变相位。
- **R3**：定时器堆元素为 (due, seq, type, payload, source, interval)，seq 为 itertools.count 计数器——防止 due 相同时堆比较继续到 dict 而崩溃。
- **R4**：fsync 策略 v0.1 逐事件（正确性优先）；上 Jetson 后按安全文档分档（gate 逐条 / 感知批量 1s）。
- **R5（首跑抓出的契约漏洞）**：契约原文未规定"定时器触发的 halt 由谁停机"。初版只在队列分支检查 halt → 定时器 halt 后循环空转挂死。裁决：**停机由"halt 事件已落盘"这一事实驱动**（`_inject` 识别 halt 置 `_stopped`，主循环条件统一），信号、定时器、外部 post 三条停机路汇聚到同一语义。
- **D1（与 v0.0 骨架的合并裁决，2026-12-07）**：仓库 v0.0 已有 asyncio 版事件循环（handler 注册表 + 处理器直接改状态 + 墙钟）。本次以事件溯源 reactor 整体替换，理由：① handler 直接改状态 = 多写者，重放无法保证收敛；② 异步 handler 可塞任意 await，心跳可被拖慢，违反"永不阻塞"；③ time.time 墙钟跨重启/重放不可靠。v0.0 原文件保留于 git `e1c8901`。其订阅模式的合理内核——服务层观测事件——留待 core 增加**只读 tap**（sync、非变异）时回归；内核状态永远只由 fold 写。**已裁决通过（2026-12-07）：用户确认 v0.0 为测试探针代码，非其设计；v0.1 是唯一事实。**
- **R6（Event 深度不可变，2026-12-08 裁决通过）**：`frozen=True` 只冻字段赋值，不足以兑现"不可变值对象"。构造时隔离输入容器并递归冻结 JSON payload；`to_line()` 显式还原普通 JSON 数据，不能依赖 `asdict()` 处理只读 Mapping。
- **R7（反序列化与日志损坏，2026-12-08 裁决通过）**：`from_line()` 不再假设输入永远正确；解析与字段错误统一为 `EventDecodeError`，重放补充路径/行号并默认 fail-stop。禁止 `except: continue` 静默丢历史；断电半行等修复属于独立、可审计的恢复流程。
