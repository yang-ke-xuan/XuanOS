# 手术日志：Event 深度不可变与日志反序列化加固

- **日期**：2026-12-08
- **关联裁决**：`docs/kernel.md` R6、R7
- **状态**：已完成，本机验收通过
- **Git**：未提交
- **验收环境**：macOS 本机，Python 3.9.6；本轮未在 Jetson 上重跑

## 一、术前问题

### 1. Event 只有浅层不可变

原实现使用 `@dataclass(frozen=True)`，只能阻止给 Event 字段重新赋值，不能阻止修改 `payload` 内部：

```python
event.payload["text"] = "被修改"
```

`emit()` 原先直接保存调用方传入的字典，`Loop.post()` 也只保存 Event 引用。因此存在两类风险：

1. Event 尚未写入日志时，调用方继续修改原字典，改变最终落盘内容。
2. Event 已写入日志后，内存中的 payload 仍可修改，造成日志、内存对象及后续读者看到的事实不一致。

当时的 `fold()` 尚未把 payload 保存进 `KernelState`，旧重放测试也没有覆盖 payload 修改，因此测试全绿不能证明该边界安全。

### 2. `from_line()` 假设输入永远正确

原实现只有：

```python
return Event(**json.loads(line))
```

它依赖输入始终满足正确 JSON、顶层为对象、字段齐全且没有未知字段。实际问题包括：

- 坏 JSON 抛出原始 `JSONDecodeError`。
- 非对象、缺字段或未知字段抛出原始 `TypeError`。
- 字段类型错误可能因 dataclass 不做运行期类型检查而被接受。
- `Journal.replay()` 没有补充日志路径和实际行号。
- 没有明确损坏后的策略；若简单跳过异常，会静默丢失历史并产生错误的重放状态。

## 二、手术目标

1. Event 在语义上成为深度不可变值对象，而不只是字段不可重新赋值。
2. `Event(...)`、`emit()`、`Event.from_line()` 共用同一套构造校验。
3. JSON 日志能够无损往返，写日志时仍输出普通 JSON 对象和数组。
4. 坏输入产生明确异常；重放默认 fail-stop，并提供路径与行号。
5. 保持零第三方依赖及 Python 兼容区间 `[3.9, ∞)`。

## 三、具体改动

### `xuanos/core/event.py`

- 新增 `EventDecodeError`，统一表示一行文本无法解析为合法 Event。
- 新增 `Event.__post_init__()`，让所有构造入口共用校验。
- 对 `id`、`source`、`type` 检查非空字符串；对 `causation` 检查 `str | None`。
- `ts`、`wall` 接受有限数值并统一保存为 `float`，拒绝布尔值、NaN、无穷大及溢出数值。
- payload 顶层必须是 JSON 对象；内部仅接受 JSON 值，字典键必须是字符串。
- 构造时递归冻结 payload：对象转为 `MappingProxyType`，数组转为 `tuple`，标量原样保留。
- 冻结过程隔离外部输入容器，并检测循环引用。
- `to_line()` 不再依赖 `asdict()`，显式将只读结构还原为普通字典和列表，再使用 `json.dumps()`；同时启用 `allow_nan=False`。
- `from_line()` 检查 JSON 语法、顶层对象、七字段齐全性及未知字段；构造错误统一包装为 `EventDecodeError`，并保留原始异常作为 `__cause__`。
- `emit()` 对 `None` 使用新空字典，其余输入交给统一的 Event 构造边界处理。

### `xuanos/core/journal.py`

- 新增 `JournalCorruptionError`，保存 `path`、`line_number`、`reason`。
- `Journal.replay()` 从 1 开始记录实际文件行号。
- 捕获 `EventDecodeError` 后抛出带路径和行号的 `JournalCorruptionError`，并保留异常链。
- 默认遇错停止，不静默跳过损坏事件；自动修复不属于正常重放路径。

### `xuanos/core/__init__.py`

导出 `EventDecodeError` 和 `JournalCorruptionError`，供调用方明确捕获。

### `tests/test_event.py`

新增六项边界验收：

1. 外部原字典事后修改不影响 Event，字段、嵌套对象及数组均不可修改。
2. 直接调用 `Event(...)` 同样经过冻结与隔离。
3. 循环引用 payload 被拒绝。
4. JSON 往返保持数据与 Event 相等，中文正常保留。
5. 坏 JSON、非对象、缺字段、未知字段、错误类型、错误 payload、非有限时间统一抛出 `EventDecodeError`。
6. 重放在损坏行停止，并报告正确路径、行号及底层原因。

### `docs/kernel.md`

- 事件契约改为深度不可变及严格反序列化。
- 增加 R6、R7 裁决记录。
- 验收数量由 2 项更新为 8 项。

## 四、术后行为变化

- 读取方式仍为 `event.payload["key"]`。
- 修改字段会继续抛出 `FrozenInstanceError`；修改 payload 或其嵌套内容会抛出 `TypeError`。
- JSON 数组在 Event 内部表示为 `tuple`，调用 `to_line()` 时恢复为 JSON 数组。
- 不应直接对只读 payload 使用 `json.dumps()`；序列化统一走 `event.to_line()`。
- 损坏日志不再以缺少位置的底层异常直接透出，也不能被当作完整重放结果。

## 五、验收

执行标准验收命令：

```bash
cd XuanOS
python3 -W error::DeprecationWarning -m unittest discover -s tests -t . -v
```

结果：

```text
Ran 8 tests in 0.301s
OK
```

其中原有的启动、周期心跳、定时停机、SIGTERM 优雅停机和重放等价测试仍全部通过。`git diff --check` 通过，未发现空白错误。

## 六、明确边界

- 本次实现的是 Event 创建后的不可变性与日志解析安全，不实现损坏日志的自动跳过或自动修复。
- 断电半行等恢复动作应进入独立、可审计的修复流程，不得伪装成正常重放。
- 图像、音频等大块数据仍不应直接放入 payload，只保存文件或对象引用。
- 本轮验收仅在本机 Python 3.9.6 完成；Jetson 复验留待下一次上机测试。
