# Design

## Context

core 当前用 6 处 `#[cfg(...target_arch...)]` 与一个 `[target.'cfg(not(wasm32))']`
依赖目标门把平台信息写进被依赖库。动机见 proposal.md - Why。本设计只解决"怎么拆、
拆完怎么保证不回流、CI 怎么补"。

实证基线（研究阶段已跑，全部只读探针）：

- 删 4 处纯 std 门后 `cargo check --target wasm32-unknown-unknown` 通过；std::fs 在
  wasm32 编译通过、运行时返回 `Err(UNSUPPORTED_PLATFORM)` 不 panic。
- reqwest 0.13（default-features=false, features=["rustls"]）在 wasm32 `cargo check`
  通过（EXIT=0），自动切浏览器 fetch 后端。
- core 开 native-http 后覆盖率 1005/1005=100%（`fetch_text` 四分支已被
  `core/tests/touchstone_url.rs` 全覆盖）。
- `cargo tree --offline -p netwave --target wasm32-unknown-unknown` 离线可解析、
  树中无 reqwest（reqwest 为 optional 默认关）。

## Goals / Non-Goals

**Goals:**

- core 源码与清单 `target_arch`/`target_os` 出现次数恒为 0。
- 功能零变更：6 个函数全部保留，签名与行为不变。
- 拆掉的编译期硬保证（目标门）由等价门禁补回。

**Non-Goals:**

- 不引入运行时 provider 注入抽象（HTTP 后端编译期即定，feature 足够）。
- 不改三端 glue（拆门后行为不变）。

## Decisions

**D1：4 处纯 std 门直接删，2 处 HTTP 门退化为纯 feature 门。**
`s_arc`/`s_mut`/`to_file`/`from_file` 只用 std（`Arc`/`std::fs`），wasm32 编译通过，
无条件化后 wasm 产物由 wasm-opt DCE 剔除未导出符号，零体积成本。`from_url`/`fetch_text`
依赖 reqwest，门从 `all(not(wasm32), feature)` 改为纯 `feature = "native-http"`——
feature 是能力开关而非平台探测。备选：保留 `not(wasm32)`——否决，正是本次要清除的平台信息。

**D2：删 Cargo 目标门，reqwest 改无条件 optional。**
`[target.'cfg(not(wasm32))'.dependencies]` 合并进 `[dependencies]`，reqwest 仍 optional，
仅 `native-http` 触发。代价：wasm 上误开 native-http 会经 reqwest→web-sys 传递链接
wasm-bindgen。缓解：browser 零 feature + D3 门禁断言。备选：保留目标门——否决，目标门
本身即"平台信息写在 core 清单"。

**D3：拆目标门后用 `cargo tree` 门禁补回硬保证。**
落 `browser/scripts/test.sh`（wasm32 target 天然已装、语义归属正确）。命令
`cargo tree --offline -p netwave --target wasm32-unknown-unknown` 断言无 reqwest。
备选：放 lint job（build-free）——否决，lint job 未装 wasm32 target，需额外 rustup 步骤。

**D4：CI 覆盖率链合并开 native-http。**
`test_rs.sh` 的 `cargo llvm-cov -p netwave` 加 `--features native-http`。llvm-cov 本身
跑全部测试，一步同时实现"httpmock 单测真跑"与"from_url/fetch_text 进 100% 分母"。
备选：另加独立 `cargo test --features native-http` 步骤——否决，重复跑同批测试。

**D5：闸门防回流落 check_vocab.py Rule 2。**
加禁止 token `target_arch`/`target_os`（精准表达"平台"，零误报）。备选：加
`target_env`/`target_endian`/`cfg(unix)`——否决，core 用不到且 `windows` 子串误伤注释。

## Risks / Trade-offs

- [拆目标门后 wasm 误链 reqwest] → D3 门禁断言 wasm 依赖树无 reqwest；browser 零 feature。
- [CI 开 native-http 撞破 100% 地板] → 已探针实证 1005/1005=100%，四分支全覆盖。
- [std::fs 在 wasm 运行时返回 Err 而非编译期缺失] → 符合预期：browser 走 DOM blob 下载，
  从不调 core 的 to_file/from_file；函数保留是为 API 跨端一致（铁律十二），wasm 端不调即无害。
- [check_vocab 新 token 误伤] → 仅 `target_arch`/`target_os` 两精准 token，core 现状零命中。

## Migration Plan

纯源码/清单/闸门改动，无数据布局、无公开 API 变更、无 BREAKING。回滚 = git revert 本
change 全部提交。实施顺序：先 core 源码与清单 → 闸门 → CI → 注释重写，
每步跟一条可复跑验证（见 tasks.md）。
