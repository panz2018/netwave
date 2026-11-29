# Design

## 背景与目标

把 node 绑定代码从 core 剥离，使 core 对三端（browser/python/node）一律零绑定依赖。
node 是三端最后一个残留：core 仍挂 `napi`/`napi-derive` optional 依赖与 `node` feature，
`core/src/frequency.rs` 仍带 `#[cfg_attr(feature = "node", napi)]`。本变更照抄 python 端
已验证的剥离模式（`python/build.rs` 构建期生成枚举 + crate 内 wrapper 调 core 纯函数）。

## 关键决策

### 枚举生成：node/build.rs 构建期 codegen

`node/build.rs` 现在只调 `napi_build::setup()`。扩展它：读 `../core/src/frequency.rs`，
正则提取 `FrequencyUnit`/`WavelengthUnit` 的变体名（声明序 = napi 数值成员 = core
`from_ordinal`），生成带 `#[napi]` 的枚举写进 `OUT_DIR/enums.rs`，由 `node/src/enums.rs`
`include!`。生成逻辑与 `python/build.rs` 的 `read_variants`/`emit_enum` 同思路但各写一份
（输出类型不同：napi enum vs pyclass enum，强行抽公共 crate 增耦合）。

### 共用函数：逻辑留 core，node 加 wrapper

`frequency_units()`/`live_count()` 是三端共用的 core 逻辑（python `#[pyfunction]`、browser
worker 命令、node napi 都依赖）。函数体留 core（删 napi 属性变纯 `pub fn`），node crate 加
`#[napi] fn frequency_units()`/`live_count()` 一行调 core。整体迁进 node 会破坏 python/browser
复用，禁止。

### 枚举桥接：from_ordinal/FromStr

node newtype `Frequency` 的方法签名收 `Either<u8, String>`，现有 `resolve_freq_unit`/
`resolve_wl_unit` 已用 core `from_ordinal()`/`FromStr`。生成枚举迁入 node 后，wrapper 把
napi 枚举成员（数值 ordinal）经 core `from_ordinal()` 转 core enum，反向经 `as u8`。JS 公开面
（`FrequencyUnit.GHz`、`f.unit`）不变。

### 防漂移闸门：扩 check_vocab.py

`scripts/check_vocab.py` 已在 `pnpm check`→`check:meta`、纯 stdlib 源码扫描、不在覆盖率评分
清单。新增一条规则：扫 `core/src/**` 与 `core/Cargo.toml`，命中 napi/napi-derive/napi_derive/
pyo3/pyclass/wasm_bindgen/js_sys/web_sys 任一子串即红（连注释一起拦，纯子串匹配）。一次覆盖
三端绑定符号，把 workspace-layout spec 早已规定、却无脚本执行的整条禁用清单变成可执行闸门。
保留脚本现名，docstring 说明它管「绑定边界污染」两族（词汇手抄 + core 含绑定符号）。

## 备选与放弃

- 抽 build.rs 公共 codegen crate：放弃——两端输出类型不同，共享收益不抵耦合。
- 闸门挂 `check_verbs.py`：放弃——它依赖三端生成物、只在 `test_cross.sh` 跑，日常 `pnpm check`
  不拦；napi 规则是纯源码 grep，应挂 `check_vocab.py`。
- 只拦 napi：放弃——spec 早已禁 pyo3/wasm_bindgen，一次全覆盖才真正锁死三端。

## 风险

- node 覆盖率分母：napi 枚举迁入 node crate 后进入 node vitest/cargo 覆盖率分母，缺覆盖则补
  node 测试用例（逐 variant）。
- `.d.ts` 再生成：napi 枚举来源从 core 变 node crate，`pnpm -C node build:debug` 重新生成的
  `.d.ts` 成员集合须与现状一致（由 `check_verbs.py`/`check_vocab_types.py` 跨端闸门兜底）。
