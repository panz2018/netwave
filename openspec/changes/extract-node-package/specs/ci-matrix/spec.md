# ci-matrix Delta

## REMOVED Requirements

### Requirement: typescript 测试根聚合入口

**Reason**: node 绑定从 `typescript/` 抽成独立 `node/` 包后，node 端测试入口不再是
typescript 的职责；旧 `scripts/run/test_ts.sh` 把 browser build、native 覆盖率链、dts 防
any、node 驱动浏览器单元套件混在一个脚本里，node 独立后这些关注点分属不同包。

**Migration**: 根 `test:ts` → `test:node`（delegation 到 `node/scripts/test.sh`，自包含 node
覆盖率链 + typecheck）；dts 防 any 检查归 typescript 的 `typecheck`，由新增根 `test:package`
承载；node 驱动浏览器单元套件改为 CI node job 的独立 step（`pnpm -C browser test:unit`）。

## ADDED Requirements

### Requirement: node 测试根聚合入口

根 `package.json` MUST 提供 `test:node` 入口，薄调用 `node/scripts/test.sh`，使本地单命令
复现 CI node job 的 node 端测试面（napi debug 构建、native rust 覆盖率链、node vitest、
node typecheck），且 MUST `set -euo pipefail`。`node/scripts/test.sh` MUST NOT 含 browser
产物构建或 wasm 覆盖率工具探测——node 壳独立后其 typecheck 只解析 napi glue。本地跑绿 MUST
等价于 CI node job 同口径通过。

容差：存在性与退出码闸门，无数值阈值；native 胶水覆盖率地板数值沿用铁律七与
`coverage_gate.py` 现有定义，本条不新增数值。

#### Scenario: node 入口本地全链绿

- **WHEN** 开发者在仓库根运行 `pnpm test:node` 且工具齐备
- **THEN** 脚本依次执行工具链探测、profraw 前置清扫、`cargo llvm-cov clean --workspace`、
  native 覆盖率链（show-env、`NODE_OPTIONS=--expose-gc`、`build:debug`、`test:unit`、report
  带 host triple、`coverage_gate.py` 地板阅卷，且 show-env/clean/build/test/report 共享脚本
  单进程）、node typecheck、再次 `clean --workspace`，native 报告产出并经地板阅卷，脚本 exit 0

#### Scenario: node 入口缺工具报错可行动

- **WHEN** 本地缺 `cargo-llvm-cov` 时运行 `pnpm test:node`
- **THEN** 脚本在任何 build/测试执行前以非零码退出，stderr 打印
  `bash scripts/install_cargo_llvm_cov.sh`，不发起网络安装

#### Scenario: node 入口不含 browser 构建与 wasm 工具探测

- **WHEN** 检查 `node/scripts/test.sh`
- **THEN** 不含 `pnpm -C browser build`，亦不含 llvm-tools 三件套、wasi-sdk clang、
  `wasm-bindgen`、`wasm-pack`、`wasm-opt` 的探测——插桩 wasm 只由 `browser/scripts/test.sh`
  编译，node 入口既不编 browser 也不编插桩 wasm

#### Scenario: node 入口注入残留即红

- **WHEN** `node/` 下存在人为放置的 `stray.profraw` 时运行 `pnpm test:node`
- **THEN** 脚本以非零码失败并列出该文件名，且该文件已从磁盘删除

### Requirement: 发布壳质检根聚合入口

根 `package.json` MUST 提供 `test:package` 入口，薄调用 typescript 的发布壳构建与类型质检
（合并两端产物 + dts 防 `any`），使发布壳质检成为被 `check_ci.py` 盯住的根级闸门，防止哪天
CI 漏跑而不红。

容差：存在性与退出码闸门，无数值阈值；dts 防 any 判据沿用现有 `check_dts_any` 逻辑，本条不新增数值。

#### Scenario: 发布壳质检进 CI 闸门

- **WHEN** 运行 `python3 scripts/check_ci.py`
- **THEN** 根 `test:package` 的命令值逐字出现在 `.github/workflows/ci.yml`，缺失即非零退出

## MODIFIED Requirements

### Requirement: typescript 覆盖率 flag 下沉至包级脚本

`node/package.json` 的 `test:unit` 与 `browser/package.json` 的 `test:unit`、`test:e2e`
三条脚本 MUST 各自内置 `--coverage`，使任一调用方（本地裸跑、tasks.md、CI、根聚合入口）
单独执行时默认带覆盖率采集；`ci.yml` 与 `node/scripts/test.sh` MUST NOT 再对这三条脚本追加
`--coverage` flag（重复追加即口径冗余）。覆盖率阈值数值仍由 `vitest.*.config.ts` 的
`thresholds` 唯一定义，本条不新增数值。native 插桩链专属的池参数（`--pool=threads`、
`--execArgv=""`、`--no-file-parallelism`）MUST 留在 `node/scripts/test.sh` 调用处，MUST NOT
烤入包级脚本（裸跑无 llvm-cov 环境时烤入会使 `gc()` 缺失而失败）。

容差：脚本字符串存在性闸门，无数值阈值；阈值数值以 vitest 配置为唯一定义处。

#### Scenario: 单独执行也带覆盖率

- **WHEN** 开发者直接运行 `pnpm -C node test:unit`（不带任何 flag）
- **THEN** vitest 以覆盖率模式执行并按对应 vitest 配置阈值阅卷，分支缺口即非零退出——裸跑
  假绿不可复现

#### Scenario: ci.yml 不再手抄 coverage flag

- **WHEN** 检查 `ci.yml` 的 node job 与 browser job 测试步骤
- **THEN** 无 `test:unit --coverage` / `test:e2e --coverage` 之类内联 `--coverage` 追加——
  覆盖率开关只在各包 `package.json`（node 的 test:unit、browser 的 test:unit/test:e2e）定义一处
