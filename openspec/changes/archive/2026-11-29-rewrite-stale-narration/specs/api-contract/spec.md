# api-contract Specification Delta

## MODIFIED Requirements

### Requirement: 显式数据入口与显式内存回收

wasm 端数据进入 worker 线性内存 MUST 经显式命名工厂
`Touchstone.fromData(frequency, data, z0, parameter)`——`frequency` 收 `Frequency`
对象（壳内部读其 handle 发 worker，用户不手写 handle），`data` 经 transfer 移入
worker（调用后原 buffer 声明失效，破坏性语义由 transfer 表达），返回主线程
`Touchstone` 壳实例（壳内数字 handle，真数据与句柄表在 worker 内 core）。
`fromData` 是四端统一的数据入口（node/Python 同名工厂，浏览器经 transfer 移入
worker）；公开面无 `upload` 概念（浏览器、node、Python 均无）。内存回收
MUST 提供显式实例方法 `drop()` 立即归还 arena，GC/Drop 仅作兜底；公开面 MUST NOT
存在 `drop(handle)` 函数形态（数字 handle 是 `@internal` 协议细节）。`drop()` 的
跨 realm 语义（浏览器 registry 驱动 worker 释放、node napi finalizer、共享不误删）
见 memory-lifecycle spec。

#### Scenario: fromData 后原视图失效

- **WHEN** 浏览器端对某 `Float64Array` 数据调用
  `Touchstone.fromData(frequency, data, z0, parameter)`（`data` 进 transfer list）
- **THEN** 原 buffer 处于 detached 状态（`byteLength === 0`）
- **AND** 后续读取经壳实例属性 `ts.s` 获取（数字 handle 是 `@internal` 协议细节，
  不经公开面传入）

#### Scenario: drop 立即回收不依赖 GC

- **WHEN** 任一端调用实例 `drop()` 且不强制 GC
- **THEN** 对应 arena 内存立即归还（确定性，不等 GC）

#### Scenario: 全端无 upload

- **WHEN** 检查四端公开导出面
- **THEN** 无 `upload`；数据入口是 `fromData`/`from_data` 工厂，实例上亦无 `upload`
