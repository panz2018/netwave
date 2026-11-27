# Design

## 背景与目标

把 node 绑定从 `typescript/` 抽成顶层 `node/` 包，使三端（python/browser/node）结构对称、
各自自我完整；`typescript/` 退化为纯发布壳。本次不动 core 的 napi `cfg_attr`（Plan
`绑定放置重构` 阶段 C 延后）。

## 关键决策与理由

### 1. node 逐文件镜像 browser，而非机械搬迁

`browser/` 已是正确范本：自带 crate、壳、测试、`scripts/{test.sh,dump.mjs,publish_shell.mjs}`。
node 按同一职责划分归位，使两端四件套（build / dump / 收尾 / test.sh）同名同职。

### 2. typescript/scripts/publish_shell.mjs 必须拆成两半

它现在混了三件事：(a) 改写 node dist 的 import specifier（`"../dist/"`→`"./"` + CJS twin）——
这是 node 自己的收尾，与 `browser/scripts/publish_shell.mjs` 同职；(b) 生成发布包 dts hub +
拷 LICENSE——这是发布壳的活。

- (a) → `node/scripts/postbuild.mjs`（与 browser 收尾对称）。
- (b) → `typescript/scripts/build-package.mjs`。

实证：publish_shell 打印的 `dumped <path>` 行无消费者（`test_cross.sh` 直接跑 dump 脚本、
`compare_cross.py` 读 `oracle/tmp`），故 node 收尾脚本不再打印该清单。

### 3. merge_browser.mjs 与 node 合并逻辑合并为 merge_dist.mjs

两者同职（把某端 dist 产物拷进发布包）。合并为 `typescript/scripts/merge_dist.mjs`，按"每端
产物清单"同时拷 `node/dist` 与 `browser/dist`，平铺 + node/browser 后缀（vite 实证主流）。

### 4. build:native 迁出 typescript

编译 napi 是 node 的活。`build:native`/`build:native:debug` → `node/package.json` 的
`build:release`/`build:debug`。typescript 此后无 tsdown/napi/tsc，devDeps 删 typescript、
tsdown、vitest、@napi-rs/cli。

### 5. node/scripts/test.sh 自包含，不再先 build browser

旧 `test_ts.sh` 先 `pnpm -C browser build` 只因旧 `typescript/src/index.node.ts` 与 browser
壳同处一个 tsconfig、dts pass 需双 glue。node 独立后 `node/tsconfig.json` 只解析 napi glue，
typecheck 不再需要 browser 产物。CI node job 据此去掉 browser build 前置（专家增补）。

### 6. postbuild 不用 npm 自动钩子

npm `postbuild` 只在名为 `build` 的脚本后触发；node 覆盖率链走 `build:debug`，不触发
`postbuild`。故 `node/scripts/postbuild.mjs` 在 `build:release` 与 `build:debug` 两条链末尾
显式调用（与 browser 现状一致——browser 收尾也是 build 链里显式调）。

### 7. D2：node 上跑 browser unit suite 作为 CI 独立 step

旧 test_ts.sh 末尾的 `pnpm -C browser test:unit`（纯 node 跑 wasm，证明该 node 版本能加载
wasm）既非 node 私有也非 browser 私有测试，拿出为 CI node job 独立 step，不进任何 test.sh。

## 命名总表（全部业界通用词或镜像 browser，零自造黑话）

| 对象                         | 名字                                                |
| ---------------------------- | --------------------------------------------------- |
| node pnpm 包 / crate         | `netwave-node`（lib `netwave_node`）                |
| node dump 脚本               | `node/scripts/dump.mjs`                             |
| node 构建                    | `build:release` / `build:debug`                     |
| node vitest（带 --coverage） | `test:unit`                                         |
| node 收尾脚本                | `node/scripts/postbuild.mjs`（两条 build 链显式调） |
| node 测试入口                | `node/scripts/test.sh`                              |
| typescript 拼包脚本          | `typescript/scripts/build-package.mjs`              |
| typescript 两端拷贝          | `typescript/scripts/merge_dist.mjs`                 |
| 三端类型检查命令             | `typecheck`                                         |
| 根 node 入口                 | `test:node`（delegation）                           |
| 根发布壳质检入口             | `test:package`                                      |

## 波及面（同步改，漏一项即未完成）

- 根 `Cargo.toml` members、`pnpm-workspace.yaml` packages。
- 根 `package.json`：`test:ts`→`test:node`、新增 `test:package`。
- `.github/workflows/ci.yml`：node job 步骤命令串逐字更新；去 browser build 前置；加
  `pnpm -C browser test:unit` 独立 step；wasm install 脚本路径改 `browser/scripts/`。
- 闸门：`check_license.py`（CARGO_FILES/JSON_FILES）、`check_verbs.py`（src_gates +
  NODE_DTS→node/dist）、`check_vocab.py`（SCAN_DIRS）、`check_vocab_types.py`（NODE_DTS→
  node/dist）、`tests/test_coverage_sink.py`（node 包 test:unit）、`tests/test_check_comments.py`
  （夹具路径）。
- `scripts/run/test_cross.sh`：node dump 路径、napi 产物探测路径改 node。
- `global-drain-profraw.ts`：扫描根字面量 `"typescript"`→`"node"`。
- README：`typescript/README.md` 重写、新增 `node/README.md`。

## 分阶段（每段独立验证、独立回滚）

- N1：建 `node/` 包，搬 napi crate + src + test + 配置 + dump；根 Cargo/pnpm-workspace/CI
  接线；`node/scripts/test.sh` 自包含跑通。验证：`pnpm test:node` 绿、
  `cargo tree -p netwave-node` 正常。
- N2：typescript 转纯发布壳——加 `merge_dist.mjs`+`build-package.mjs`，删 src/native/tsdown/
  test；根加 `test:package`。验证：发布壳 dist 双端齐、`pnpm test:package` 绿、cross dump 绿。
- N3：闸门/CI/spec/README 全量同步 + wasm install 脚本搬迁。验证：`pnpm check`、
  `pnpm check:md`、`pnpm test` 全绿。

## 风险

- crate 改名 `netwave-native`→`netwave-node` 改变 `.node` 二进制名（`netwave_native*.node`→
  `netwave_node*.node`）：merge_dist 拷贝清单、test_cross.sh 的 `index.*.node` glob、
  check_verbs/test_coverage_sink 路径须同步。N1 即验证。
- node 入口去 browser build 前置后，若 node 壳仍间接引用 browser dts 会 typecheck 失败：N1
  跑 `pnpm test:node` 当场暴露。
