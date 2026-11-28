# Proposal

## Why

node 绑定目前仍寄生在 `typescript/` 里（napi crate 住 `typescript/native/`、node 壳与测试住
`typescript/src|test/`、编译 napi 的 `build:native` 挂在 typescript 的 package.json），导致
发布壳包 `typescript/` 既当 npm 发布物又当 node 构建器，职责混杂。wasm 侧（change
`extract-browser-package`）与 python 侧已各自自我完整，node 是最后一个未独立的一端。把 node
抽成顶层 `node/` 包、让 `typescript/` 退化为纯发布壳，三端结构才对称、复杂度才下降。

## What Changes

- 新建顶层 `node/` 包（pnpm 包名与 Rust crate 名均为 `netwave-node`），自我完整：napi crate、
  node TS 壳、node 测试、node 构建/测试/dump 脚本全部迁入，逐文件镜像 `browser/`。
- **BREAKING**（仅仓库内路径，不影响 npm 发布名）：`typescript/native/` → `node/`；
  `typescript/src/index.node.ts` → `node/src/index.node.ts`；`typescript/test/native/*` →
  `node/test/*`；node 专属配置（vitest/tsdown/tsconfig）迁至 `node/`。
- `typescript/` 退化为纯发布壳：删 src/native/tsdown/test，build = 拼两端产物 + 出 dts hub +
  拷 LICENSE；不再编译 napi、不再持有 TS 源码。
- 根 Cargo workspace members：`typescript/native` → `node`；pnpm-workspace packages 加 `node`。
- node 测试入口自包含化：新建 `node/scripts/test.sh`（镜像 `browser/scripts/test.sh`），删除根
  `scripts/run/test_ts.sh`；根 `test:ts` → `test:node`（delegation 形式）。
- wasm 专属安装脚本 `install_wasm_pack.sh`、`install_binaryen.sh` 从根 `scripts/` 迁至
  `browser/scripts/`（按 change `relocate-browser-install-scripts` 先例），根只留全项目共享的
  `install_cargo_llvm_cov.sh`。
- 闸门/CI/spec/README 全量同步（见 Impact）。

## Capabilities

### New Capabilities

<!-- 无新增能力：node 独立化是对既有 workspace 布局契约的重排，不引入新的系统行为。 -->

### Modified Capabilities

- `workspace-layout`: monorepo 成员清单、node 绑定归属（从 typescript 改为独立 `node/`）、
  "TypeScript 侧承载 node"条款、构建顺序场景（node 独立后不再依赖 browser build）等 REQUIREMENT
  改写。
- `ci-matrix`: node 测试入口命令（`test:ts`→`test:node`、入口脚本从根 `scripts/run/test_ts.sh`
  改为 `node/scripts/test.sh`）、wasm 安装脚本路径（根 → `browser/scripts/`）、发布壳质检步骤等
  REQUIREMENT 改写。

## Impact

- 代码：`typescript/native/`、`typescript/src/`、`typescript/test/`、`typescript/{vitest,tsdown,tsconfig}`
  配置迁至 `node/`；新建 `node/{package.json,Cargo.toml,scripts/test.sh,README.md,.gitignore}`。
- 脚本：删 `scripts/run/test_ts.sh`；新建 `node/scripts/test.sh`、`node/scripts/postbuild.mjs`、
  `typescript/scripts/build-package.mjs`；`merge_browser.mjs`+node 合并逻辑合并为
  `typescript/scripts/merge_dist.mjs`；`publish_shell.mjs` 拆分（node 路径改写归
  `node/scripts/postbuild.mjs`，hub+license 归 `typescript/scripts/build-package.mjs`）。
- 闸门：`scripts/check_license.py`、`check_verbs.py`、`check_vocab.py`、`check_vocab_types.py`、
  `tests/test_coverage_sink.py`、`tests/test_check_comments.py` 的硬编码路径同步。
- CI：`.github/workflows/ci.yml` node job 步骤命令串逐字更新（`check_ci.py` 强制 verbatim）。
- 文档：`typescript/README.md` 重写为发布壳说明；新增 `node/README.md`；
  `openspec/specs/workspace-layout/spec.md`、`ci-matrix/spec.md` 主 spec 随归档 sync。
- 不动 core：core 的 napi `cfg_attr`/napi 依赖保留（Plan `绑定放置重构` 阶段 C 仍延后）。

## Non-goals

- 不清理 core 里的 napi `cfg_attr` 与 napi 依赖（Plan 阶段 C，独立 change）。
- 不实现平台二进制 `optionalDependencies` 拆分（既有缺口，不在本次范围）。
- 不改 npm 发布名 `netwave`、python PyPI 名 `netwave`（产品名，非本次对象）。
- 不改 dist 布局为子文件夹（保持平铺 + node/browser 后缀，见已定裁决）。

## Prior art

- `browser/`（change `extract-browser-package`、`extract-browser-bindings`）——node 直接镜像其
  自我完整结构与 `browser/scripts/test.sh`、`browser/scripts/publish_shell.mjs` 形态。
- change `relocate-browser-install-scripts`（`openspec/changes/archive/2026-11-24-relocate-browser-install-scripts/`）——
  wasm 安装脚本从根迁至 `browser/scripts/` 的既有先例，本次对 wasm-pack/binaryen 复用同套路。
- vite 双目标包实证（`https://github.com/vitejs/vite`，测试夹具 `index.browser.js` 与
  `"browser": "./dist/.../*-browser/*.js"` exports 条件）——平铺 dist + 平台后缀是业界主流，
  故本次不改子文件夹布局。

## 专家增补

- 顶尖专家会确认 `node/scripts/test.sh` 自包含后**不再先 build browser**：旧 `test_ts.sh` 先
  `pnpm -C browser build` 只因旧 `typescript/src` 同时 re-export browser 壳 dts；node 壳独立后
  `node/tsconfig.json` 只解析 napi glue，typecheck 不再需要 browser 产物——CI node job 可去掉
  browser build 前置，缩短关键路径。落点：`node/scripts/test.sh`、`.github/workflows/ci.yml`。
- 顶尖专家会核对 `global-drain-profraw.ts` 的扫描根字面量 `"typescript"`（
  `typescript/test/global-drain-profraw.ts:22`）随迁移改为 `"node"`，否则 node 覆盖率链的
  stray-profraw 守卫静默漏扫。落点：`node/test/global-drain-profraw.ts`。
- 顶尖专家会确认 `check_verbs.py` 的 rule-15 源扫描目录（`typescript/native/src`、
  `typescript/src`）与 `check_vocab.py` SCAN_DIRS（`typescript/src`）全部指向 `node/src`，
  否则构造入口/词汇闸门对 node 端静默失效。落点：`scripts/check_verbs.py`、`scripts/check_vocab.py`。

## 已定裁决

- `node-self-contained`：node 抽成顶层 `node/` 包，napi crate + TS 壳 + 测试 + 构建/测试/dump
  脚本全部迁入，逐文件镜像 `browser/`；core 的 napi 部分本次不动。
- `netwave-node`：node 的 Rust crate 名与 pnpm 包名统一改为 `netwave-node`（lib name
  `netwave_node`），与目录/包对称；node/browser 为 private 不发布，名字仅内部标识。
- `node-license-symmetric`：node/Cargo.toml 保留 `license` 字段并纳入 `check_license.py`，与
  browser 对称（"不发布即不要 license"在本仓不成立，browser 为反例）。
- `wasm-install-scripts-relocate`：`install_wasm_pack.sh`、`install_binaryen.sh` 本次一并迁至
  `browser/scripts/`，根 scripts 只留 `install_cargo_llvm_cov.sh` 等全项目共享件。
- `dump-script-name`：node dump 脚本命名 `node/scripts/dump.mjs`（镜像 `browser/scripts/dump.mjs`，
  包内不再带 node 后缀）。
- `build-release-debug`：node 构建脚本命名 `build:release` / `build:debug`（原 `build:native`/
  `build:native:debug`）。
- `test-unit-name`：node 包内带 --coverage 的 vitest 脚本命名 `test:unit`（对齐 browser，原
  `test:native`）；入口 `test` 调 `node/scripts/test.sh`。
- `gates-read-node-dist`：词汇/动词闸门的 node dts 读取路径改为 `node/dist`（与 browser 读
  `browser/dist` 对称），不读发布副本。
- `dist-flat-suffix`：发布包 dist 保持平铺 + node/browser 文件后缀（vite 实证主流），不改子文件夹。
- `typecheck-name`：三端类型检查命令统一命名 `typecheck`；typescript 的 any-扫描亦叫 `typecheck`
  （每包内唯一，无就地混淆）。
- `check-ci-all-packages`：扩大 `check_ci.py` 闸门口径——每个 package.json（根 +
  browser/node/typescript）里的 `test:*` 脚本 MUST 在 CI 直接出现或被某个已接进 CI 的命令调用，
  取代原"只盯根 test:*"。typescript 的发布壳质检因此放自己包内（`pnpm -C typescript test`），
  根不再为它单开 `test:package`（该名只覆盖 npm 发布壳、不含 python/rust 包，名不副实）。
- `typescript-vitest`：typescript 加 vitest（devDep + 无 coverage 的 vitest.config.ts），
  `test:unit` 跑发布包结构契约测试；因测产物不测源码，不带 --coverage、不进 coverage-sink 闸门。
- `exports-test-home`：包结构契约测试（exports 条件映射、standalone/worker 子路径、合并产物
  存在性、engines/no-UMD）归 `typescript/test/exports.test.ts`（测真实发布产物）。
- `public-api-test`：node 源码卫生断言（`index.node.ts` 无 `export *`、导出公开名字）单独成
  `node/test/public-api.test.ts`（原 exports.test.ts 中读 src/index.node.ts 的两条）。
- `browser-unit-on-node-step`：「node 上跑 browser unit suite」从 test_ts.sh 拿出，作为 CI node
  job 的独立 step（`pnpm -C browser test:unit`），不进任何 test.sh。
- `postbuild-explicit`：node 路径改写脚本命名 `node/scripts/postbuild.mjs`，在 `build:release`
  与 `build:debug` 两条链末尾显式调用，不用 npm 自动 postbuild 钩子（debug 链不触发 `postbuild`）。
- `build-package-script`：typescript 拼发布包脚本命名 `typescript/scripts/build-package.mjs`
  （合并旧 merge_browser + publish_shell 的 hub+license 部分）；两端产物拷贝逻辑收进
  `typescript/scripts/merge_dist.mjs`。
- `skip-archive-health-check`：本 change 归档时跳过 health-check spec 的 archive 态全项目
  体检（人工裁决 2026-11-27）；apply 态被触碰文件体检照常执行，不受本裁决影响。
