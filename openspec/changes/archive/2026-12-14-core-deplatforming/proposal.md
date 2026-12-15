# Proposal

## Why

core 是被三端（browser/node/python）依赖的纯数学库，源码与清单里却散落着 6 处
平台 cfg（`#[cfg(target_arch = "wasm32")]` 族）与一个 `[target.'cfg(not(wasm32))']`
依赖目标门——把"哪个平台"的信息写进了被依赖库，违反铁律十一（绑定薄壳：平台差异
归消费方）与元规则「代码只写使用信息」。同时 core 清单挂着两个死重：主依赖
`tokio`（`core/src` 零引用，运行时由调用方提供）与 `test-http` feature（全仓无人
开启、现役 spec 零引用）。此外 core 自己的 `from_url`/`fetch_text` 真实 HTTP 单测
在 CI 里从不执行（覆盖率链默认关 native-http），是测试缺口。

## What Changes

- 删 `core/src/touchstone.rs` 中 4 处纯 std 函数（`s_arc`/`s_mut`/`to_file`/`from_file`）
  的 `#[cfg(not(target_arch = "wasm32"))]` 门，函数变无条件（功能不变）。
- `from_url`/`fetch_text` 的门从 `all(not(target_arch = "wasm32"), feature = "native-http")`
  退化为纯 `#[cfg(feature = "native-http")]`（能力开关，非平台探测）。
- 删 `core/Cargo.toml` 的 `[target.'cfg(not(target_arch = "wasm32"))'.dependencies]`
  目标门，reqwest 改为无条件 optional 依赖，仅由 `native-http` feature 开关。
- 清死重：删主依赖 `tokio`、删 `test-http` feature，`native-http = ["dep:reqwest"]`。
- 重写上述改动涉及的过时注释（"Native-only / coverage denominator / CI asserts
  the wasm32 dependency tree" 等已失真叙述）为当前契约。
- CI 补口：`scripts/run/test_rs.sh` 的 core 覆盖率链开 `--features native-http`，
  使 `from_url`/`fetch_text` 进 core 的 100% 分母并真跑 httpmock 单测。
- 闸门防复发：`scripts/check_vocab.py` Rule 2 增禁止 token `target_arch`/`target_os`，
  拦"平台信息回流 core"。
- 门禁补回硬保证：browser 链增 wasm 依赖树断言（cargo tree，见 design）——wasm 树无 reqwest，替代被拆的编译期目标门。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `workspace-layout`: 「core 零绑定依赖，三端各持全部绑定代码」requirement 增补
  "core 源码与清单 MUST NOT 含平台 cfg（`target_arch`/`target_os`）"约束与对应场景，
  把"平台信息归消费方"从口头原则升为可门禁化的 spec 条款。

## Impact

- 代码：`core/src/touchstone.rs`（6 处门 + 注释）、`core/Cargo.toml`（目标门/依赖/feature/注释）。
- 闸门与 CI：`scripts/check_vocab.py`、`scripts/run/test_rs.sh`、browser 覆盖率链脚本。
- 行为：node/python 开 native-http，拆门后行为不变（feature 仍开）；browser 零 feature，
  wasm 产物零 reqwest（由新门禁保证）。无公开 API 变更、无 BREAKING。
- 受影响铁律：铁律十一（绑定薄壳）、铁律七（覆盖率 100%）、元规则「代码只写使用信息」。

## Non-goals

- 不删/不移出 core 任何函数——所有功能保留，只移除平台标记。
- 不改 node/python/browser 三端源码（拆门后它们行为不变，无需调整）。
- 不动 `browser/scripts/test.sh` 把整个 core 排除出 wasm 分母的 `--ignore-filename-regex`
  （那是 core/glue 阅卷分工，与本改动无关）。
- 不清理 dev-dependencies（tokio dev-dep 被 `#[tokio::test]` 真实使用，保留）。
- 不引入运行时平台注入/provider 抽象（reqwest 自身已平台自适应，无需再造）。

## Prior art

- **reqwest**：`lib.rs` 用 `if_wasm!`/`if_hyper!` 两个宏把平台 cfg 集中在入口处，
  库本身平台自适应、自动切后端——证明"能力开关 + 依赖自适应"是 HTTP 库的官方设计，
  core 退化为纯 feature 门与之对齐。
- **getrandom**：target-blind API + 后端选择表 + 默认关 feature + 消费方注入自定义后端，
  平台信息不在被依赖库源码里散落。
- **rustls**：`CryptoProvider` 运行时注入，"Rustls itself is platform independent"。
- 三者共同点：被依赖库不含平台判定，平台选择归消费方（feature/provider/glue）。本改动
  采用同一模式，偏离处仅在于 netwave 用 Cargo feature 而非运行时 provider（HTTP 后端
  编译期即定，无需运行时开销）。

## 专家增补

- **拆编译期目标门必须换等价门禁顶上**：`[target.'cfg(not(wasm32))']` 是硬保证 reqwest
  进不了 wasm；拆后只剩"browser 不开 native-http"的口头约定。补 wasm 依赖树断言
  （落 `browser/scripts/test.sh`），把保证从编译期迁到门禁。
- **闸门防回流**：`check_vocab.py` 现故意放过 `target_arch`（注释明写"spare the
  legitimate wasm32 target cfg"）。拆门后 core 应恒零平台 cfg，加禁止 token 防将来
  有人随手加回——落 `scripts/check_vocab.py` Rule 2。
- **覆盖率地板先证后改**：CI 开 native-http 前已用探针实证 core 仍 1005/1005=100%
  （`fetch_text` 四分支——成功/404/连接失败/截断 body——现有 `core/tests/touchstone_url.rs`
  全覆盖），避免撞破铁律七地板。

## 已定裁决

- `去平台化`：删 core 源码 6 处平台 cfg，功能全保留，只移平台标记（4 纯 std 门直接删，
  2 HTTP 门退化为纯 `feature = "native-http"`）。
- `拆目标门`：删 `core/Cargo.toml` 的 `cfg(not(wasm32))` 依赖目标门，reqwest 改无条件
  optional，仅 feature 开关。
- `清死重`：删主依赖 `tokio`（core/src 零引用）与 `test-http` feature（无人开、spec 零引用），
  `native-http = ["dep:reqwest"]`。
- `CI缺口`：`test_rs.sh` core 覆盖率链开 `--features native-http`，合并为一步
  （httpmock 单测真跑 + from_url/fetch_text 进 100% 分母），不另加独立 cargo test 步骤。
- `覆盖率纳入`：from_url/fetch_text 属 core，须进 core 单元测试覆盖率分母（选合并方案，
  探针已证 100% 不破）。
- `闸门`：`check_vocab.py` Rule 2 加禁止 token `target_arch`/`target_os`，改放过性注释。
- `门禁补回`：browser 链加 `cargo tree --offline --target wasm32-unknown-unknown` 断言无 reqwest。
- `注释改写`：过时叙述（Native-only/coverage denominator/CI asserts wasm32 tree）全重写为
  当前契约，不带 LL/spec 指针。
- `change落点`：新建 `core-deplatforming`，spec 走 MODIFIED workspace-layout 现有
  requirement + 增平台无关场景，不新开 requirement。
