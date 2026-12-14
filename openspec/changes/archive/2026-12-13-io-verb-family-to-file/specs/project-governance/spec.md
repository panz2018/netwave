# Spec Delta

## MODIFIED Requirements

### Requirement: 铁律十二 API 名字单源，禁别名壳

公开 API 的名称（方法/函数/属性）在 core/Python/node/浏览器 MUST 是同一个名字。
统一 MUST 靠**直接命名实现**达成：core 里该函数就叫这个名字，绑定宏原样搬运同名
方法——MUST NOT 在任何层添加转发到另一名字的别名函数/属性来"凑"统一。改名 MUST
连实现带名字一起改（重命名），MUST NOT 保留旧名作兼容别名（无 deprecated 转发、
无 `free() { this.drop() }` 式垫片）。机械映射豁免沿用铁律十定义，本条不重述。

工具链生成物名字不受本铁律管辖（如 wasm-bindgen 为导出类自动生成的 `free()`），
但生成物 MUST NOT 出现在用户可见面：用户可见面只允许那个唯一的名字。

本铁律是铁律十一（绑定薄壳）在名字维度的补集：铁律十一禁壳内有逻辑，本铁律禁
壳内有第二个名字。

#### Scenario: 别名壳即打回

- **WHEN** code-review Standards 轴在任一端发现转发定义：Rust `fn free` 体内
  调 `self.drop()`，或 TS `drop()` 体内 `return this.free()`
- **THEN** 打回：要求把实现直接命名为统一名并删除转发

#### Scenario: 改名不留旧别名

- **WHEN** 公开 API 改名（如 `release`→`drop`）
- **THEN** 同一 PR 内旧名在全部端、测试、文档与生成物（`.pyi`/`.d.mts`）中
  消失，无兼容别名残留

#### Scenario: 三端动词集合相等即绿

- **WHEN** CI 运行 `scripts/check_verbs.py` 提取三端公开动词集合
- **THEN** 三端集合逐名相等（机械 camelCase 映射后比较），任一名字漂移即失败

#### Scenario: 生成物不上浮公开面

- **WHEN** 检查浏览器/node 用户可见导出面
- **THEN** 不含 wasm-bindgen 生成物名（`free`）；该名字仅存在于 worker 内部
  对生成物的调用点

#### Scenario: 统一形态为实例方法

- **WHEN** 检查三端手动释放的调用形态
- **THEN** 公开形态统一为实例方法 `obj.drop()`（浏览器主线程持 `Touchstone`/
  `Frequency` 壳实例，壳内是数字 handle）；`drop(handle)` 仅作为 worker 内部
  `postMessage` 命令形态存在，MUST NOT 上浮为公开 API

#### Scenario: 输出动词家族 to_* 机器强制

- **WHEN** CI 运行 `scripts/check_verbs.py`，用户面（实例动词与静态动词两集合）
  出现任何 `write*` 前缀的输出动词
- **THEN** 闸门红：输出动词 MUST 取 `to_*` 前缀（与读侧 `from_*` 成对），
  `write*` 家族名禁止上浮用户面；判据唯一承载在闸门脚本，本 spec 不重述名单
