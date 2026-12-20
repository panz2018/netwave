# Design

## Context

`Touchstone` 的频率轴是私有 `Frequency` 字段，`f()` 返回复制；绑定层通过 `f().len()` 取得频点数。`Frequency::npoints()` 已是 O(1)，但 `Touchstone` 没有对应出口。`Touchstone` 在 core 没有 dropped 状态，释放检查由绑定层现有 guard 承担。

## Goals / Non-Goals

**Goals:**

- 四端提供一致的只读频点数语义，并消除频率轴复制。
- 整数边界 checked，跨端行为一致。
- 用测试证明零分配和跨端一致性。

**Non-Goals:**

- 不迁移其他接口形态。
- 不处理 `from_data` 的 dropped 输入 panic。
- 不新增 spec delta 或治理文字。

## Decisions

### D1：core 直接读取轴长度

core 新增 `Touchstone::npoints() -> Result<u32>`，转发内部 `Frequency::npoints()`。不新增字段，避免第二个真相源。备选：从 `s` 反推形状，会重复校验逻辑并有零端口风险。

### D2：各端只读属性

Python/Node 使用 getter，browser 使用异步 getter；Rust 保留方法形式。备选：统一方法会破坏 Python/Node 现有读访问器风格，统一属性会迁移 `Frequency.npoints()`，超出范围。

### D3：core 统一 `u32` 和溢出错误

`Frequency::npoints` 和 `Touchstone::npoints` 都返回 `Result<u32>`，超限返回 core 的频点数溢出错误，与 `Dropped` 分开。私有转换 helper 用合成值测试，不分配超大轴。同步修复 `Frequency.npoints()` 的 `as u32`。

### D4：测试-only 分配计数

在 core integration test 中使用测试-only global allocator，隔离测试运行时分配后断言 `npoints()` 零分配。`live_count()` 不能证明 `Vec` 没有复制，不作为性能证据。

### D5：cross-binding 精确比较

四端 dump 写 `npoints.txt` 十进制字符串，compare 逐字比较并参加负向验证。不使用 f64 容差。

## Risks / Trade-offs

- [测试分配计数器受测试运行时干扰] → 隔离测量区间并串行测试。
- [超 `u32` 轴无法真实构造] → 私有 helper + 合成值测试。
- [browser wasm32 天然受内存限制] → 仍统一边界语义，避免各端漂移。
