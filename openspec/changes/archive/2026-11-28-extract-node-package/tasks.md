# Tasks

## 1. N1 — node 包自我完整

- [x] 1.1 `node-self-contained`：建顶层 `node/` 包，git mv `typescript/native/{Cargo.toml,build.rs,src}` → `node/`、`typescript/src/index.node.ts` → `node/src/`、`typescript/test/native/*` → `node/test/`、`typescript/{vitest.native.config.ts,tsdown.config.ts,tsconfig.json}` → `node/`。验证: `pnpm test:node` 绿
- [x] 1.2 `netwave-node`：node/Cargo.toml crate name → `netwave-node`、lib name → `netwave_node`；新建 node/package.json（pnpm 包名 `netwave-node`、private:true）；根 Cargo.toml members `typescript/native`→`node`；pnpm-workspace.yaml 加 `node`。验证: `cargo tree -p netwave-node` 正常、`cargo metadata --no-deps` members 为 core/python/browser/node
- [x] 1.3 `node-license-symmetric`：node/Cargo.toml 保留 `license = "MIT OR Apache-2.0"` + license-file=`../LICENSE-MIT`；`scripts/check_license.py` 的 CARGO_FILES 加 `node/Cargo.toml`、JSON_FILES 加 `node/package.json`。验证: `python3 scripts/check_license.py` 绿
- [x] 1.4 `build-release-debug`：node/package.json 构建脚本命名 `build:release`/`build:debug`（原 build:native/build:native:debug，napi 产物名随 crate 改名同步）。验证: `pnpm -C node build:debug` 产出 node/dist
- [x] 1.5 `postbuild-explicit`：从 typescript/scripts/publish_shell.mjs 拆出 node dist import 路径改写为 `node/scripts/postbuild.mjs`，在 build:release 与 build:debug 两条链末尾显式调用（不用 npm 自动钩子）。验证: build:debug 后 node/dist/index.node.mjs 的 `"../dist/"` 已改写为 `"./"`
- [x] 1.6 `dump-script-name`：git mv `typescript/scripts/dump.node.mjs` → `node/scripts/dump.mjs`，内部 samples 相对路径核对。验证: `node node/scripts/dump.mjs oracle/tmp` 产出 oracle/tmp/node/*
- [x] 1.7 `test-unit-name`：node/package.json vitest 脚本命名 `test:unit`（内置 --coverage），入口 `test` 调 node/scripts/test.sh；vitest 配置改名 vitest.config.ts、include 路径改 test/。验证: `pnpm -C node test:unit` 绿
- [x] 1.8 新建 `node/scripts/test.sh`（自包含：cargo-llvm-cov 探测、profraw 前置清扫、show-env/clean/build:debug/test:unit/report/gate/typecheck，单进程）；`global-drain-profraw.ts` 扫描根字面量 `"typescript"`→`"node"`。验证: `pnpm test:node` 绿、注入 stray.profraw 即红
- [x] 1.9 `typecheck-name`：node/package.json 类型检查命令命名 `typecheck`（tsc --noEmit）。验证: `pnpm -C node typecheck` 绿
- [x] 1.10 `public-api-test`：从 exports.test.ts 拆出读 src/index.node.ts 的两条源码卫生断言（无 `export *`、导出公开名字）为 `node/test/public-api.test.ts`。验证: `pnpm -C node test:unit` 绿

## 2. N2 — typescript 退化为纯发布壳

- [x] 2.1 `build-package-script`：新建 `typescript/scripts/merge_dist.mjs`（合并旧 merge_browser + node 拷贝，按每端产物清单平铺拷 node/dist 与 browser/dist）与 `typescript/scripts/build-package.mjs`（dts hub + 拷 LICENSE，从旧 publish_shell 拆出）；删 typescript/scripts/{merge_browser.mjs,publish_shell.mjs}。验证: `pnpm -C typescript build` 产出双端 dist
- [x] 2.2 `dist-flat-suffix`：发布包 dist 保持平铺 + node/browser 后缀，exports 条件指向 index.node._/index.browser._。验证: typescript/dist 含 index.node.mjs/index.browser.mjs，无子文件夹
- [x] 2.3 typescript/package.json 删 src/native/tsdown 相关 devDeps（typescript、tsdown、@napi-rs/cli），保留 vitest；build=merge_dist+build-package，typecheck 调 check_dts_any。验证: `pnpm -C typescript typecheck` 绿
- [x] 2.4 `typescript-vitest`：typescript 加无 coverage 的 vitest.config.ts + `test:unit`（测产物不测源码，不带 --coverage、不进 coverage-sink 闸门）。验证: `pnpm -C typescript test:unit` 绿
- [x] 2.5 `exports-test-home`：包结构契约测试归 `typescript/test/exports.test.ts`（exports 条件、standalone/worker 子路径、合并产物存在性、engines/no-UMD）。验证: `pnpm -C typescript test:unit` 绿
- [x] 2.6 `check-ci-all-packages`：扩大 check_ci.py 口径为「每个 package.json 的 test:* MUST 在 CI 出现或被已接进 CI 的命令调用」，同步其单测；typescript `test` = build+test:unit+typecheck。验证: `python3 scripts/check_ci.py` 绿

## 3. N3 — 闸门/CI/spec/文档同步 + wasm install 脚本搬迁

- [x] 3.1 `gates-read-node-dist`：check_verbs.py（src_gates→node/src、NODE_DTS→node/dist）、check_vocab.py（SCAN_DIRS→node/src）、check_vocab_types.py（NODE_DTS→node/dist）、tests/test_coverage_sink.py（node 包 test:unit）、tests/test_check_comments.py（夹具路径）同步。验证: `pnpm check:meta` 绿
- [x] 3.2 `wasm-install-scripts-relocate`：git mv scripts/{install_wasm_pack.sh,install_binaryen.sh} → browser/scripts/，更新引用其路径的探测提示与 ci.yml。验证: `pnpm test:browser` 绿
- [x] 3.3 删 `scripts/run/test_ts.sh`；根 package.json `test:ts`→`test:node`（delegation 到 node/scripts/test.sh）；scripts/run/test_cross.sh 的 node dump/napi 产物探测路径改 node。验证: `pnpm test:cross` 绿
- [x] 3.4 `browser-unit-on-node-step`：ci.yml node job 加独立 step `pnpm -C browser test:unit`，去 browser build 前置。验证: CI node job 通过（本地以 `pnpm test:node` + `pnpm -C browser test:unit` 等价复现）
- [x] 3.5 ci.yml node job 步骤命令串逐字更新为根 test:node 值 + typescript `pnpm -C typescript test`。验证: `python3 scripts/check_ci.py` 绿
- [x] 3.6 README：重写 typescript/README.md 为发布壳说明、新增 node/README.md（仿 browser，教学式标准）。验证: `pnpm check:md` 绿

## 4. 跨绑定对拍与全量验证

- [x] 4.1 cross-binding 四端对拍：node/browser/python/core dump + compare_cross.py 阅卷。验证: `pnpm test:cross` 绿
- [x] 4.2 全量测试。验证: `pnpm test` 绿
- [x] 4.3 全量闸门。验证: `pnpm check` 绿

## 5. 收尾打勾（逐条覆盖 operations.apply 八锚点）

- [x] 5.1 `Plan/`：删除 Plan/绑定放置重构.md 中本次已执行的 node 独立化章节（保留阶段 C 等未执行项），结论已在主 spec。验证: `pnpm check:md` 绿
- [x] 5.2 `三态时效`：扫 openspec/specs/ 全目录，对照本次改动产出更新/新增/退役三态结论留痕（workspace-layout、ci-matrix 已改，无退役）
- [x] 5.3 `旧名清零`：从 git diff 列本次改/移/删文件与消失的旧标识符（typescript/native、netwave-native、test:ts、build:native、test:native、dump.node.mjs、publish_shell.mjs、merge_browser.mjs），全仓 grep 确认活文件零残留
- [x] 5.4 `引用归位`：对 git diff --name-status HEAD 的每个 R/D 文件，grep 全仓 spec/文档描述其位置职责的散文并更新。逐文件去向（旧路径 → 新路径，散文引用已同步）：
  - wasm 安装脚本搬迁：`scripts/install_binaryen.sh` → `browser/scripts/install_binaryen.sh`、`scripts/install_wasm_pack.sh` → `browser/scripts/install_wasm_pack.sh`（scripts/README.md 删行、ci.yml 两处调用、browser/scripts/test.sh 探测提示同步）。
  - napi crate：`typescript/native/Cargo.toml` → `node/Cargo.toml`、`typescript/native/build.rs` → `node/build.rs`、`typescript/native/src/lib.rs` → `node/src/lib.rs`（根 Cargo.toml members、check_license/check_verbs 路径同步）。
  - node 壳与配置：`typescript/src/index.node.ts` → `node/src/index.node.ts`、`typescript/tsconfig.json` → `node/tsconfig.json`、`typescript/tsdown.config.ts` → `node/tsdown.config.ts`、`typescript/vitest.native.config.ts` → `node/vitest.config.ts`。
  - node 测试：`typescript/test/native/constants.test.ts` → `node/test/constants.test.ts`、`typescript/test/native/frequency-class.test.ts` → `node/test/frequency-class.test.ts`、`typescript/test/native/frequency-unit.test.ts` → `node/test/frequency-unit.test.ts`、`typescript/test/native/memory-lifecycle.test.ts` → `node/test/memory-lifecycle.test.ts`、`typescript/test/native/native.roundtrip.test.ts` → `node/test/native.roundtrip.test.ts`、`typescript/test/native/touchstone.test.ts` → `node/test/touchstone.test.ts`、`typescript/test/global-drain-profraw.ts` → `node/test/global-drain-profraw.ts`（扫描根字面量 typescript→node）。
  - node dump/测试入口：`typescript/scripts/dump.node.mjs` → `node/scripts/dump.mjs`、`scripts/run/test_ts.sh` → `node/scripts/test.sh`（test_cross.sh 探测/dump 路径、CONTRIBUTING.md、scripts/README.md 同步）。
  - typescript 发布壳：`typescript/test/native/exports.test.ts` → `typescript/test/exports.test.ts`（相对路径 ../../→../）、删除 `typescript/scripts/merge_browser.mjs`、删除 `typescript/scripts/publish_shell.mjs`（拆为 merge_dist.mjs + build-package.mjs）。
- [x] 5.5 `三轴`：按 governance spec review 三轴对照本 change 工件审实现 diff，逐文件对上 tasks.md，硬伤清零
- [x] 5.6 `体检`：对触碰文件全文只读体检（health-check apply 态），发现落 Plan/ 点名
- [x] 5.7 `迟到追加`：复查 proposal.md 已定裁决每关键词载体任务已打勾
- [x] 5.8 `check:outdated`：跑 pnpm check:outdated 并按 dependency-upgrade spec 消化 LAG（升级+全闸门+四端对拍），复跑至退出码 0
- [x] 5.9 `skip-archive-health-check`：归档时跳过 health-check archive 态全项目体检（人工裁决，跳过 2026-11-27）；apply 态体检（5.6）照常
