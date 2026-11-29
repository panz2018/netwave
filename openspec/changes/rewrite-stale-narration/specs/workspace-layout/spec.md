# workspace-layout Specification Delta

## MODIFIED Requirements

### Requirement: 平铺 monorepo 结构

仓库根 MUST 包含 `core/`、`python/`、`browser/`、`node/`、`typescript/`、`oracle/`
子项目目录与根 `[workspace]` `Cargo.toml`（members = core、python、browser、node），
以及 `pnpm-workspace.yaml`（packages = browser、node、typescript）。`oracle/` 为数值真值
参照与阅卷子项目（契约、样本、阅卷脚本；不发布、不参与 Cargo/pnpm workspace）。
`browser/` 为浏览器端自包含子项目，`node/` 为 node 端自包含子项目：二者结构对称，各自
内含本端 Rust glue crate、TS 壳、本端测试、本端测试入口脚本（`browser/scripts/test.sh`、
`node/scripts/test.sh`）与本端构建收尾脚本，依赖方向单向指向 core。`typescript/` 为纯发布
壳（npm 发布名 `netwave`）：不持 TS 源码、不编译任何 glue，仅在构建期把 `node/dist` 与
`browser/dist` 的产物合并进自身 `dist/`，经 exports 条件分发单包发布。各端 dump/测试入口
脚本 MUST 住各自 `scripts/`；门禁与测试消费某端构建产物 MUST 从该端 `dist/` 读取，MUST NOT
依赖 typescript/dist 的发布副本。目录一律短名，发布名在各清单文件独立声明。

#### Scenario: workspace 清单一致

- **WHEN** 在仓库根运行 `cargo metadata --no-deps`
- **THEN** 输出的 workspace members 恰为 core、python、browser、node 四个包
- **AND** `pnpm-workspace.yaml` 列出 browser、node 与 typescript
- **AND** 仓库根存在 `oracle/` 目录且不存在 `testdata/` 目录

#### Scenario: 发布名与目录名解耦

- **WHEN** 读取各清单文件
- **THEN** `typescript/package.json` 的 `name` 为 `netwave`（唯一 npm 发布名）；
  `node/package.json` 与 `browser/package.json` 均 `private: true`，包名分别为
  `netwave-node`、`netwave-browser`（内部标识，不发布）；node 的 Rust crate name 为
  `netwave-node`、browser 的为 `netwave-browser`

#### Scenario: 单包按环境自动分发

- **WHEN** 读取 `typescript/package.json`（npm 发布名 `netwave`）
- **THEN** 其 `exports` 条件映射：`"node"` 条件指向从 `node/dist` 合并进 typescript 产物的
  napi 产物（`.node` + ESM/CJS 双壳），`"browser"`/`"default"` 条件指向从 `browser/dist`
  合并进 typescript 产物的浏览器 ESM（发布物自包含，运行时不依赖未发布的 node/browser 包）；
  另含纯 HTML 零构建单文件入口（`./standalone` 子路径）与预置 `./worker`
- **AND** 单包不含任何数值代码，数值全在 core

#### Scenario: node 子项目自我完整

- **WHEN** 检查 `node/` 目录内容
- **THEN** napi crate、node TS 壳、node 端测试、node 端测试入口脚本
  （`node/scripts/test.sh`）、node dump 脚本（`node/scripts/dump.mjs`）与本端构建收尾
  脚本均在 `node/` 内，napi 构建产物落 `node/dist/`
- **AND** `typescript/` 不含 node TS 壳、napi crate 或 node 测试
- **AND** `node/` 仅依赖 core，不被 core 反向依赖

#### Scenario: browser 子项目自我完整

- **WHEN** 检查 `browser/` 目录内容
- **THEN** worker、主线程传输壳、worker 协议类型、浏览器端测试、浏览器端测试入口脚本
  （`browser/scripts/test.sh`）与覆盖率链辅助模块均在 `browser/` 内，wasm 构建产物落
  `browser/dist/`
- **AND** `typescript/` 不含 worker、传输壳或 wasm-bindgen crate
- **AND** `browser/` 仅依赖 core，不被 core 反向依赖

#### Scenario: typescript 退化为纯发布壳

- **WHEN** 检查 `typescript/` 目录内容
- **THEN** 不含 `src/`、`native/`、node/browser 测试与 tsdown 构建的 TS 源码
- **AND** 其 build 仅合并 `node/dist` 与 `browser/dist` 已构建产物进自身 `dist/`
  （平铺 + node/browser 文件后缀），并生成发布 dts hub 与拷入 LICENSE

#### Scenario: browser 发布产物不含测试代码

- **WHEN** 构建 `browser/` 后检查发布产物 `browser/dist/netwave.worker.js`
- **THEN** 该产物不含覆盖率链/测试专用符号（grep `dumpCoverage`、`__cov`、
  `NETWAVE_WASM_DIR` 均零命中）——worker 的覆盖率 control 分支与 `coverage-dump.ts`
  经编译期常量在发布构建中整体剔除

#### Scenario: node 测试入口不依赖 browser 构建

- **WHEN** 检查 `node/scripts/test.sh`
- **THEN** 不含 `pnpm -C browser build`——node 壳的 typecheck 只解析 napi glue dts，
  不依赖 browser 产物

#### Scenario: 构建顺序 browser 先于 typescript

- **WHEN** 检查 typescript 的发布壳构建链
- **THEN** `browser/dist`（及 `node/dist`）MUST 先于 typescript 合并步骤构建（merge_dist
  读取两端已构建产物，缺任一端即失败并提示对应 build 命令）
- **AND** CI 的 browser job、node job 与 typescript 合并步骤并行独立、无 `needs` 跨 job 依赖

#### Scenario: 命名空间预留名不占用

- **WHEN** 未来新增网页端插件（如 Touchstone 格式转换器 / 显示器）
- **THEN** 其 npm 发布名 MUST 使用 `@netwave/<功能名>` 形式
  （预留：`@netwave/converter`、`@netwave/touchstone`），与本变更已定名字不冲突

### Requirement: core 零绑定依赖，browser 与 python 各持全部绑定代码

core MUST 是纯数学库：源码与 `Cargo.toml` MUST NOT 含任何绑定符号或绑定依赖/feature
（wasm-bindgen/js-sys/web-sys/wasm-bindgen-futures/pyo3/pyo3-stub-gen 及其 feature）。
browser 绑定代码 MUST 全住 `browser/` crate；python 绑定代码（pyclass/pyfunction 属性、
stub-gen 注解、构建期生成的枚举 pyclass、绑定测试）MUST 全住 `python/` crate。两端对
core 的依赖 MUST 零绑定 feature（python 可开 `native-http` 功能 feature，它是 HTTP
能力非绑定），使 core 可作为零绑定依赖库独立发布。各端 dump/测试入口脚本 MUST 住各自
`scripts/`；门禁与测试消费 browser 构建产物 MUST 从 `browser/dist/` 读取，MUST NOT 依赖
typescript/dist 的发布副本。

#### Scenario: core grep 不到 wasm 符号

- **WHEN** grep `core/src/` 全目录的 `wasm_bindgen`、`js_sys`、`web_sys`
- **THEN** 零命中

#### Scenario: core grep 不到 python 绑定符号

- **WHEN** grep `core/src/` 全目录的 `pyo3`、`pyclass`、`pyfunction`、`pymodule`
- **THEN** 零命中

#### Scenario: core 依赖树只剩数学库

- **WHEN** 在仓库根运行 `cargo tree -p netwave`（默认 feature，不开 native-http）
- **THEN** 依赖只剩 num-complex、strum、thiserror（+ 其传递依赖），无任何
  wasm-bindgen/js-sys/web-sys/pyo3

#### Scenario: browser 零 feature 依赖 core

- **WHEN** 读取 `browser/Cargo.toml`
- **THEN** `netwave` 依赖不带任何 feature

#### Scenario: python 仅以功能 feature 依赖 core

- **WHEN** 读取 `python/Cargo.toml`
- **THEN** `netwave` 依赖的 feature 集合不含 `python`/`pyo3-stub-gen`（绑定 feature），
  至多含 `native-http`（HTTP 功能）

#### Scenario: 句柄表与绑定测试住 browser

- **WHEN** 检查 `browser/src/` 与 `browser/` 测试目录
- **THEN** 句柄表、frequency/touchstone dispatch、start 钩子、coverage 驱动
  入口与句柄表测试均在 `browser/` 内，core 不含

#### Scenario: pyclass 与 python 测试入口住 python

- **WHEN** 检查 `python/src/`、`python/build.rs` 与 `python/scripts/`
- **THEN** pyclass/pyfunction 属性、stub-gen 注解、构建期生成的枚举 pyclass
  （`python/build.rs`）与 python 测试入口脚本（`python/scripts/test.sh`）、
  构建步骤（`python/scripts/build.sh`）均在 `python/` 内，core 与根 `scripts/run/`
  不含

#### Scenario: browser 产物消费读源头目录

- **WHEN** 检查 `scripts/run/test_cross.sh` 探针、`scripts/check_verbs.py`、
  `scripts/check_vocab_types.py` 引用的 browser 产物路径
- **THEN** 全部指向 `browser/dist/`，无一处读 typescript/dist 下的 browser
  产物副本；browser 端 dump 脚本位于 `browser/scripts/`
