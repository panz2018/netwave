# Proposal

## Why

测试入口的归属破了本仓惯例。四个包里 python/node/browser 各有自己的
`<包>/scripts/test.sh`，**唯独 core 没有**——它的入口孤悬在 `scripts/run/test_rs.sh`，
使 `scripts/run/` 混进了单包脚本（该目录其余两个文件都是跨包的：`test_cross.sh`
四端对拍、`clean_stray_profraw.py` 清扫）。同时 `browser` crate 的 native 测试
（`cargo test -p netwave-browser`，take-out 注册表存活测试）被塞进 core 的链里，
理由只是"那条链最便宜"——归属判据应是包边界而非成本。两处都属位置错放，
改动纯内部测试设施，不动任何产品代码与公开 API。

## What Changes

- `scripts/run/test_rs.sh` → `core/scripts/test.sh`（`git mv` 保历史），与
  python/node/browser 三包同名同位置；根 `package.json` 的脚本名 `test:rs`
  **保留不动**（CI job 就叫 rust，语义仍准确）。
- core 脚本内的 `cargo build --workspace --all-targets`（全仓编译看门狗）与
  profraw 清扫**留守不拆**——一条链顺带跑完最省，文件头注释写清职责。
- `cargo test -q -p netwave-browser` 从 core 脚本移入 `browser/scripts/test.sh`
  （SIMD 探针后、build 前，快速失败）。CI browser job 三格 OS 矩阵全跑，
  不加 step 级 `if`。
- 引用面同步：`package.json`、`.github/workflows/ci.yml`（路径与注释）、
  `CONTRIBUTING.md`、`scripts/tests/test_python_wiring.py`（路径常量）、
  `scripts/run/clean_stray_profraw.py`（docstring）、账本现行事实行
  （`ci.md` 已落闸门行、`typescript.md` LL-123 复发检测行）。带日期的历史
  叙述行不动。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无。`openspec/specs/` 下无测试入口布局 spec，本 change 不新增 spec 级
Requirement，`.openspec.yaml` 设 `skip_specs: true`。

## Impact

- 移动：`scripts/run/test_rs.sh` → `core/scripts/test.sh`（内容删一行 browser 测试）。
- 改：`browser/scripts/test.sh`（加 native 测试行）、`package.json`、
  `.github/workflows/ci.yml`、`CONTRIBUTING.md`、
  `scripts/tests/test_python_wiring.py`、`scripts/run/clean_stray_profraw.py`、
  `openspec/specs/lessons-learned/ci.md`、
  `openspec/specs/lessons-learned/typescript.md`。
- 不引入新依赖，不动产品代码、公开 API、测试用例本身。CI 步骤顺序不变，
  只改被调脚本路径与 browser 链内一行。

受影响的铁律：无公开 API 变更；闸门顺序与"命令唯一承载在测试入口脚本"的
既有不变式（`rules.tasks` 首条）不受影响——搬动后仍是一处承载。

## Non-goals

- 不改任何测试用例内容与断言，只改由谁调用。
- 不合并或拆分 CI job，不改 OS 矩阵。
- 不动 `test:rs`/`test:browser` 等根脚本名（改名属下限变更外的额外波及面）。
- 不动 `scripts/run/test_cross.sh` 与 `clean_stray_profraw.py` 的位置（跨包职责，
  本就该在 `scripts/run/`）。
- 不为 browser native 测试新增覆盖率统计（它跑 host target，不进 wasm 覆盖率链）。

## Prior art

- 本仓既有惯例实证：`python/scripts/test.sh`、`node/scripts/test.sh`、
  `browser/scripts/test.sh` 三包同名同位置，各自文件头自述"Single source of
  truth for <包> test command details — local `pnpm test:<x>` and the CI <x>
  job both call this file"；根 `package.json` 的 `test:py`/`test:node` 即按此
  委托，`test:rs` 是唯一例外。
- core 入口的既有断言载体：`scripts/tests/test_python_wiring.py` 断脚本前后块
  顺序，`scripts/check_ci.py` 机器核对 `package.json` 与 CI 步骤的委托一致性。
- `browser/scripts/test.sh` 已实证在跑 Rust（`cargo tree` wasm32 纯度探针、
  wasm 构建、wasm 覆盖率链），CI browser job 本就装钉版 Rust 工具链，
  跑 host `cargo test` 零额外装配。
- 归档先例：`openspec/changes/archive/2026-11-19-add-root-wasm-test-entry`、
  `2026-11-24-extract-browser-test-chain`——测试入口抽取/归位走独立 change 的
  既有做法。

## 专家增补

- `scripts/tests/test_python_wiring.py:15` 的 `TEST_RS` 常量与
  `test_test_rs_post_block_drains_before_clean` 断的是脚本内前后块顺序，
  搬动后 MUST 同步路径常量，否则该测试静默读不到文件而假绿——MUST 确认它
  在文件缺失时是失败而非跳过。
- `scripts/check_ci.py` 机器核对 `package.json` 脚本与 CI 步骤的委托一致性，
  搬动后 MUST 跑 `pnpm check` 而非只跑 `pnpm test:rs`，否则 CI 侧漏改不报。
- `browser/scripts/test.sh` 加 native 测试行的位置 MUST 在 wasm 覆盖率链之前：
  该链是本仓最慢段，快速失败原则下廉价测试先行。

## 已定裁决

- `入口归位`：`git mv scripts/run/test_rs.sh core/scripts/test.sh`，与三包同名
  同位置（grilling Q2）。
- `脚本名保留`：根 `package.json` 脚本名 `test:rs` 不动，CI job 名 rust 不动
  （grilling Q2）。
- `看门狗留守`：`cargo build --workspace --all-targets` 与 profraw 清扫留在
  core 脚本不拆（grilling Q3）。
- `native测试归位`：`cargo test -q -p netwave-browser` 移入
  `browser/scripts/test.sh`（探针后、build 前），core 脚本删该行（grilling Q4）。
- `三格全跑`：CI browser job 三 OS 矩阵全跑该 native 测试，不加 step 级 `if`
  （grilling Q4）。
- `账本现行行`：只改现行事实行（`ci.md` 已落闸门行、LL-123 复发检测行），
  带日期历史叙述行不动（grilling Q6）。
