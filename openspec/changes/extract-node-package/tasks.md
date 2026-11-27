# Tasks

## 1. N1 — node 包自我完整

- [ ] 1.1 `node-self-contained`：建顶层 `node/` 包，git mv `typescript/native/{Cargo.toml,build.rs,src}` → `node/`、`typescript/src/index.node.ts` → `node/src/`、`typescript/test/native/*` → `node/test/`、`typescript/{vitest.native.config.ts,tsdown.config.ts,tsconfig.json}` → `node/`。验证: `pnpm test:node` 绿
- [ ] 1.2 `netwave-node`：node/Cargo.toml crate name → `netwave-node`、lib name → `netwave_node`；新建 node/package.json（pnpm 包名 `netwave-node`、private:true）；根 Cargo.toml members `typescript/native`→`node`；pnpm-workspace.yaml 加 `node`。验证: `cargo tree -p netwave-node` 正常、`cargo metadata --no-deps` members 为 core/python/browser/node
- [ ] 1.3 `node-license-symmetric`：node/Cargo.toml 保留 `license = "MIT OR Apache-2.0"` + license-file=`../LICENSE-MIT`；`scripts/check_license.py` 的 CARGO_FILES 加 `node/Cargo.toml`、JSON_FILES 加 `node/package.json`。验证: `python3 scripts/check_license.py` 绿
- [ ] 1.4 `build-release-debug`：node/package.json 构建脚本命名 `build:release`/`build:debug`（原 build:native/build:native:debug，napi 产物名随 crate 改名同步）。验证: `pnpm -C node build:debug` 产出 node/dist
- [ ] 1.5 `postbuild-explicit`：从 typescript/scripts/publish_shell.mjs 拆出 node dist import 路径改写为 `node/scripts/postbuild.mjs`，在 build:release 与 build:debug 两条链末尾显式调用（不用 npm 自动钩子）。验证: build:debug 后 node/dist/index.node.mjs 的 `"../dist/"` 已改写为 `"./"`
- [ ] 1.6 `dump-script-name`：git mv `typescript/scripts/dump.node.mjs` → `node/scripts/dump.mjs`，内部 samples 相对路径核对。验证: `node node/scripts/dump.mjs oracle/tmp` 产出 oracle/tmp/node/*
- [ ] 1.7 `test-unit-name`：node/package.json vitest 脚本命名 `test:unit`（内置 --coverage），入口 `test` 调 node/scripts/test.sh；vitest 配置改名 vitest.config.ts、include 路径改 test/。验证: `pnpm -C node test:unit` 绿
- [ ] 1.8 新建 `node/scripts/test.sh`（自包含：cargo-llvm-cov 探测、profraw 前置清扫、show-env/clean/build:debug/test:unit/report/gate/typecheck，单进程）；`global-drain-profraw.ts` 扫描根字面量 `"typescript"`→`"node"`。验证: `pnpm test:node` 绿、注入 stray.profraw 即红
- [ ] 1.9 `typecheck-name`：node/package.json 类型检查命令命名 `typecheck`（tsc --noEmit）。验证: `pnpm -C node typecheck` 绿

## 2. N2 — typescript 退化为纯发布壳

- [ ] 2.1 `build-package-script`：新建 `typescript/scripts/merge_dist.mjs`（合并旧 merge_browser + node 拷贝，按每端产物清单平铺拷 node/dist 与 browser/dist）与 `typescript/scripts/build-package.mjs`（dts hub + 拷 LICENSE，从旧 publish_shell 拆出）；删 typescript/scripts/{merge_browser.mjs,publish_shell.mjs}。验证: `pnpm -C typescript build` 产出双端 dist
- [ ] 2.2 `dist-flat-suffix`：发布包 dist 保持平铺 + node/browser 后缀，exports 条件指向 index.node._/index.browser._。验证: typescript/dist 含 index.node.mjs/index.browser.mjs，无子文件夹
- [ ] 2.3 typescript/package.json 删 src/native/tsdown/test 相关 devDeps（typescript、tsdown、vitest、@napi-rs/cli），build=merge_dist+build-package，typecheck 调 check_dts_any。验证: `pnpm -C typescript typecheck` 绿
- [ ] 2.4 `test-package-gate`：根 package.json 新增 `test:package`（delegation 到 typescript build+typecheck）。验证: `python3 scripts/check_ci.py` 绿

## 3. N3 — 闸门/CI/spec/文档同步 + wasm install 脚本搬迁

- [ ] 3.1 `gates-read-node-dist`：check_verbs.py（src_gates→node/src、NODE_DTS→node/dist）、check_vocab.py（SCAN_DIRS→node/src）、check_vocab_types.py（NODE_DTS→node/dist）、tests/test_coverage_sink.py（node 包 test:unit）、tests/test_check_comments.py（夹具路径）同步。验证: `pnpm check:meta` 绿
- [ ] 3.2 `wasm-install-scripts-relocate`：git mv scripts/{install_wasm_pack.sh,install_binaryen.sh} → browser/scripts/，更新引用其路径的探测提示与 ci.yml。验证: `pnpm test:browser` 绿
- [ ] 3.3 删 `scripts/run/test_ts.sh`；根 package.json `test:ts`→`test:node`（delegation 到 node/scripts/test.sh）；scripts/run/test_cross.sh 的 node dump/napi 产物探测路径改 node。验证: `pnpm test:cross` 绿
- [ ] 3.4 `browser-unit-on-node-step`：ci.yml node job 加独立 step `pnpm -C browser test:unit`，去 browser build 前置。验证: CI node job 通过（本地以 `pnpm test:node` + `pnpm -C browser test:unit` 等价复现）
- [ ] 3.5 ci.yml node job 步骤命令串逐字更新为根 test:node/test:package 值。验证: `python3 scripts/check_ci.py` 绿
- [ ] 3.6 README：重写 typescript/README.md 为发布壳说明、新增 node/README.md（仿 browser，教学式标准）。验证: `pnpm check:md` 绿

## 4. 跨绑定对拍与全量验证

- [ ] 4.1 cross-binding 四端对拍：node/browser/python/core dump + compare_cross.py 阅卷。验证: `pnpm test:cross` 绿
- [ ] 4.2 全量测试。验证: `pnpm test` 绿
- [ ] 4.3 全量闸门。验证: `pnpm check` 绿

## 5. 收尾打勾（逐条覆盖 operations.apply 八锚点）

- [ ] 5.1 `Plan/`：删除 Plan/绑定放置重构.md 中本次已执行的 node 独立化章节（保留阶段 C 等未执行项），结论已在主 spec。验证: `pnpm check:md` 绿
- [ ] 5.2 `三态时效`：扫 openspec/specs/ 全目录，对照本次改动产出更新/新增/退役三态结论留痕（workspace-layout、ci-matrix 已改，无退役）
- [ ] 5.3 `旧名清零`：从 git diff 列本次改/移/删文件与消失的旧标识符（typescript/native、netwave-native、test:ts、build:native、test:native、dump.node.mjs、publish_shell.mjs、merge_browser.mjs），全仓 grep 确认活文件零残留
- [ ] 5.4 `引用归位`：对 git diff --name-status HEAD 的每个 R/D 文件，grep 全仓 spec/文档描述其位置职责的散文并更新
- [ ] 5.5 `三轴`：按 governance spec review 三轴对照本 change 工件审实现 diff，逐文件对上 tasks.md，硬伤清零
- [ ] 5.6 `体检`：对触碰文件全文只读体检（health-check apply 态），发现落 Plan/ 点名
- [ ] 5.7 `迟到追加`：复查 proposal.md 已定裁决每关键词载体任务已打勾
- [ ] 5.8 `check:outdated`：跑 pnpm check:outdated 并按 dependency-upgrade spec 消化 LAG（升级+全闸门+四端对拍），复跑至退出码 0
- [x] 5.9 `skip-archive-health-check`：归档时跳过 health-check archive 态全项目体检（人工裁决，跳过 2026-11-27）；apply 态体检（5.6）照常
