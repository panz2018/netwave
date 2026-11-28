# ci-matrix Specification Delta

## MODIFIED Requirements

### Requirement: 五格构建矩阵

主 CI MUST 在以下五格全部通过：linux-x64、linux-arm64、windows-x64、
darwin-arm64、wasm32-unknown-unknown。macOS MUST NOT 提供 x64（Intel）
支持——Apple 已宣布停止支持 x86 程序，macOS 目标仅 Apple Silicon。
native 四格 MUST 执行 rust 测试与覆盖率合并命令：
`cargo llvm-cov -p netwave` 执行 core 测试，
加 `cargo build --workspace --all-targets` 作编译看门闸
（命令构成见「覆盖率门槛生效（铁律七）」）；MUST NOT 另跑
`cargo test --workspace`（core 测试由 llvm-cov 执行，绑定 crate 编译闸门
由 build 承担；本仓库源码无可执行 doctest——grep `core/src`、`python/src`、
`node/src`、`browser/src` 的文档注释围栏仅 `text` 标注（非 rust、不可执行）且位于
bin target（bin 不跑 doctest），将来引入可执行 doctest 须另行立项补执行者）。
该链的命令细节 MUST 由 `scripts/run/test_rs.sh` 唯一承载：本地经根
`package.json` 的 `test:rs` 薄调用、CI 经 rust job 直接调
`scripts/run/test_rs.sh`，两端调同一脚本文件，参数物理同源不可漂移；
CI MUST NOT 为 rust job 补装 pnpm/Node 环境。
wasm32 格为 `cargo check`/wasm-pack 构建 + Node 侧 vitest 跑 wasm 产物。

#### Scenario: 矩阵全绿方可合并

- **WHEN** PR 触发 `ci.yml`
- **THEN** 五格 job 全部执行且 exit 0
- **AND** 任一格失败即整个 required check 失败，PR 不可合并

#### Scenario: core 测试只执行一遍

- **WHEN** 查看 native 任一格的步骤序列
- **THEN** core 测试仅经 `cargo llvm-cov -p netwave` 执行一次，
  ci.yml 不出现第二处执行同一批 core 测试的命令

#### Scenario: 本地与 CI 同脚本

- **WHEN** 对比本地 `pnpm test:rs` 与 ci.yml rust job 的测试步骤
- **THEN** 两端都只调用 `scripts/run/test_rs.sh`，llvm-cov、覆盖率地板、
  编译看门闸、profraw 清扫、插桩目录删除的参数只在该脚本内定义一处

### Requirement: CI 接线闸门根级口径

`scripts/check_ci.py` MUST 以全部 package.json（根与 browser、node、typescript）为真相源：
每条 `test:*` 脚本（含 `test:rs:cov` 这类多段名）MUST 接进 CI——其调用命令逐字出现在
`ci.yml`，或被某个已接进 CI 的命令调用，缺失即非零退出并指名缺失项。该闸门的回归 MUST 由
`scripts/tests/` 下的治理单测兜底，经 `pnpm check:meta` 在 lint job 执行。

容差：存在性与退出码闸门，无数值阈值。

#### Scenario: 删一条调用即红

- **WHEN** 从 `ci.yml` 删除某条 `scripts/run/test_*.sh` 调用后运行
  `pnpm check:meta`
- **THEN** `check_ci.py` 以非零码退出并指名该 `test:*` 未被 CI 调用——
  CI 不跑的测试不算闸门（LL-037）

#### Scenario: 子包 test 脚本脱离 CI 即红

- **WHEN** 某子包 package.json 的 `test:*` 既不在 ci.yml 出现、也不被任何已接进 CI 的命令调用
- **THEN** `check_ci.py` 以非零退出并点名该脚本

#### Scenario: typescript 发布壳质检经包内 test 受守卫

- **WHEN** typescript/package.json 的 `test`（build+test:unit+typecheck）被 ci.yml 调用
- **THEN** check_ci.py 通过；发布壳质检的守卫面来自该包 package.json 自身的 `test` 脚本

#### Scenario: 旧 typescript 级规则退役不误报

- **WHEN** `check_ci.py` 判定某条 `test:*` 是否已接进 CI
- **THEN** 判据是该脚本能否从 ci.yml 的调用链到达（逐字出现或被已接进 CI 的命令调用），
  与 ci.yml 里是否残留任何历史命令字面无关
