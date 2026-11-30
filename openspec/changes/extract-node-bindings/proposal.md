# Proposal

## Why

core 现为纯数学库（wasm/python 侧已清零），但 node 绑定仍往 core 塞代码：`core/Cargo.toml`
挂 `napi`/`napi-derive` optional 依赖与 `node` feature，`core/src/frequency.rs` 的枚举与
模块函数仍带 `#[cfg_attr(feature = "node", napi)]` 属性。这违背「core 是纯计算库、未来独立
发布」的目标，且与已完成的 browser/python 自我完整形态不一致——node 是三端里最后一个还把
绑定代码住进上游的。本变更把 node 绑定代码从 core 彻底剥离，使 core 对 node 也零绑定依赖。

## What Changes

- core `frequency.rs`：删除所有 `#[cfg_attr(feature = "node", napi)]` 属性与
  `#[cfg(feature = "node")] use napi_derive::napi` 导入；`FrequencyUnit`/`WavelengthUnit`
  变纯 Rust enum，`frequency_units()`/`live_count()` 变纯函数（逻辑留 core，三端共用）。
  **BREAKING**（仅内部 crate 边界，node 公开 API 不变）。
- core `Cargo.toml`：删除 `napi`、`napi-derive` optional 依赖与 `node` feature；保留
  `native-http`（HTTP 功能能力，非绑定）。
- node crate：扩 `node/build.rs`，构建期读 `../core/src/frequency.rs` 正则提取枚举变体，
  生成带 `#[napi]` 的 `FrequencyUnit`/`WavelengthUnit`（复用 python `build.rs` 模式）；
  `frequency_units()`/`live_count()` 改由 node crate 的 `#[napi] fn` wrapper 调用 core 纯函数。
- node↔core 枚举桥接：newtype `Frequency`/方法签名处用 core 已有的 `from_ordinal()`/
  `FromStr` 转换（JS 用户不可见，公开面 `FrequencyUnit.GHz` 不变）。
- node `Cargo.toml`：删对 core 的 `features=["node"]`（保留 `native-http`）。
- 防漂移闸门：`scripts/check_vocab.py` 新增「core 源码与 `Cargo.toml` 禁绑定符号」规则，
  扫描范围含 `core/src/` 与 `core/Cargo.toml`，禁用符号覆盖三端（napi/napi-derive、
  pyo3/pyclass、wasm_bindgen/js_sys/web_sys），把 workspace-layout spec 早已规定但无脚本
  执行的不变式变成 `pnpm check` 当场拦的可执行闸门。
- workspace-layout spec：把「core 零绑定依赖」不变式从 browser/python 扩到 node——core
  源码与 `Cargo.toml` MUST NOT 含 napi/napi-derive 符号或依赖；node crate MUST 自持全部
  napi 代码（含构建期生成的枚举）与测试入口。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `workspace-layout`: 「core 零绑定依赖」requirement 从「browser 与 python」扩到含 node——
  core 源码与 `Cargo.toml` MUST NOT 含 napi/napi-derive 符号或依赖/feature；node crate MUST
  自持全部 napi 代码（含构建期生成的枚举）与测试入口脚本。
- `frequency-unit`: 「跨端零手抄暴露」requirement 的 Node 侧机制从「napi 反射 core enum
  成员」改为「node crate build.rs 构建期从 core 源码生成带 `#[napi]` 的枚举」——仍是零手抄、
  core 单一定义源，成员集合相等契约不变。

## Impact

- 代码：`core/src/frequency.rs`、`core/Cargo.toml`、`node/build.rs`、新增 `node/src/enums.rs`、
  `node/src/lib.rs`、`node/Cargo.toml`。
- 脚本/闸门：`scripts/check_vocab.py`（新增 core 绑定符号禁用规则与扫描目录）。
- 文档波及：`core/src/frequency.rs`/`core/src/touchstone.rs` 提 napi 的注释改写为当前契约；
  `Plan/绑定放置重构.md` §1 问题与 §6 待拍板项完成后删除、收窄为只留阶段 F。
- 铁律波及：铁律十一「修复位置 MUST 是 core 绑定宏段」对 node 变陈旧（node 绑定宏不再在
  core），apply 期按「引用归位」核对更新该散文。
- 受影响铁律：铁律十一（绑定薄壳）、铁律十二（API 名字单源）。

## Non-goals

- 不处理 `native-http` feature（它是 HTTP 功能能力，python/node 共用，非绑定代码）。
- 不改 Python/Node/浏览器任何公开 API 形态（`FrequencyUnit.GHz`、`frequencyUnits()`、
  `liveCount()` 等用户可见面不变）。
- 不改 core 数学实现、数据布局或数值契约。
- 不动阶段 F（vitest 三配置阈值补齐）——布局定形后另做，见 `Plan/绑定放置重构.md` §4。

## Prior art

- `python/build.rs`——本仓已验证的「构建期读 core 源码正则提取枚举变体、生成绑定端 enum」
  模式，node build.rs 直接复用同思路（输出 napi 枚举而非 pyclass）。
- `openspec/changes/archive/2026-11-26-extract-python-bindings/`——python 绑定剥离的先例
  change，本变更是其 node 对称件。
- `openspec/specs/workspace-layout/spec.md`「core 零绑定依赖，browser 与 python 各持全部
  绑定代码」requirement——已落地的自我完整不变式，本变更把同一模式扩到 node。

## 专家增补

- 顶尖专家会把闸门一次覆盖三端绑定符号而非只补 napi：`scripts/check_vocab.py` 新增规则同时
  拦 `core/src/` 与 `core/Cargo.toml` 里的 napi/pyo3/wasm_bindgen 系符号，把 spec 早已规定、
  却无任何脚本执行的整条禁用清单一次变成可执行闸门，防三端各自再漂移。
- 顶尖专家会把生成物写进 `OUT_DIR` 并 `include!`，使漏跑 codegen 直接编译失败，而非依赖脚本
  调用顺序（对齐 `python/build.rs` 现有模式）。
- 顶尖专家会确认新规则不触发覆盖率地板：`scripts/check_vocab.py` 不在 `pyproject.toml`
  `[tool.coverage.run].source` 评分清单内，加规则无需补单测（与同脚本其余规则一致）。

## 已定裁决

- `node build.rs 生成 napi enum`：node 枚举单一真相源 = node crate 的 build.rs 构建期从
  `core/src/frequency.rs` 正则生成带 `#[napi]` 的枚举（复用 python build.rs 模式），非手抄镜像。
- `frequency_units/live_count 留 core`：两函数逻辑三端共用，函数体留 core（删 napi 属性变纯
  函数），node crate 加 `#[napi] fn` wrapper 调用，不整体迁进 node。
- `native-http 保留`：core 的 `native-http` feature（from_url）不动，它是 HTTP 功能非绑定。
- `不变式写 workspace-layout`：node 一致性扩进 workspace-layout 现有「core 零绑定依赖」
  requirement，不另立 spec。
- `闸门挂 check_vocab`：napi/绑定符号 grep 闸门挂 `scripts/check_vocab.py`（在 `pnpm check`
  内、纯源码扫描），不挂 `check_verbs.py`（后者依赖生成物、只在 test_cross.sh 跑）。
- `闸门覆盖三端`：新规则一次拦 napi/pyo3/wasm_bindgen 全部绑定符号，不只 napi。
- `闸门扫 Cargo.toml`：扫描范围含 `core/Cargo.toml`，拦绑定依赖行与绑定 feature。
- `闸门连注释拦`：纯子串匹配，core 源码注释里出现绑定符号名也红（强制注释改当前契约）。
- `闸门不配单测`：check_vocab.py 不在覆盖率评分清单，新规则靠 tripwire 自证，不补单测。
- `check_vocab 保留现名`：脚本职责扩为「绑定边界污染」（词汇手抄 + core 含绑定符号）两族，
  docstring 说明，不改名不动接线。
- `单 change 不拆`：迁移 + spec 扩写 + 闸门 = 同一个 change，避免先迁后补闸的裸奔窗口。
- `build.rs 各写一份`：node/build.rs 自实现生成逻辑，不与 python 抽公共 crate 共享（输出
  类型不同，强行共享增耦合）。
- `跳过归档体检`：本 change 跳过 health-check spec archive 态体检（归档后全项目存量扫描），
  apply 态体检（任务 5.7）照常执行不受影响。
