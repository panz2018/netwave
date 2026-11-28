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

## MODIFIED Requirements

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
- **THEN** check_ci.py 通过；根 package.json 不再为发布壳质检单设 `test:package`

#### Scenario: 旧 typescript 级规则退役不误报

- **WHEN** node job 改调 `node/scripts/test.sh` 后 ci.yml 不再出现
  `typescript test:native` 字面
- **THEN** `check_ci.py` 不再因该字面缺失而报错——typescript 级旧规则已退役，
  改由全包 package.json 映射判定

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

### Requirement: 全项目浏览器测试根聚合入口

根 `package.json` MUST 提供 `test:browser` 入口，薄调用浏览器端测试脚本
`browser/scripts/test.sh`（随浏览器端测试资产归位迁入 `browser/`），使本地单命令
复现全项目浏览器端测试面（browser 产物构建、node 驱动单元套件、真浏览器 e2e 套件、
browser rust 覆盖率链），且 MUST `set -euo pipefail` 并纳入 `pnpm test` 聚合链。
根入口 MUST 以 `pnpm -C browser test` 委托形式调用（`browser/package.json` 的
`test` 指向 `bash scripts/test.sh`），使本地与 CI 走同一命令、参数物理同源。脚本
对工具与浏览器 MUST 只探测存在性、缺失即非零退出并打印安装命令，MUST NOT 发起
网络安装。`ci.yml` 的 browser job 测试步骤 MUST 缩成一行调该委托命令，前置安装步
保留。

容差：存在性与退出码闸门，无数值阈值；browser 壳覆盖率阈值数值以对应 vitest
配置的 `thresholds` 为唯一定义处，本条不复制数值。

#### Scenario: wasm 入口本地全链绿

- **WHEN** 开发者在仓库根运行 `pnpm test:browser` 且工具与 chromium 齐备
- **THEN** 脚本依次执行工具链探测（含 llvm-tools/wasi-sdk/wasm-bindgen）、
  browser 产物构建、node 驱动单元套件、插桩构建 + wasm-bindgen 胶水 + env 驱动
  真浏览器 e2e（关 v8）倒 profraw + merge/llc/export + rust lcov 地板阅卷、
  生产真浏览器套件，两套件均按各自 vitest 配置阈值阅卷通过、rust lcov 经地板
  阅卷，脚本 exit 0

#### Scenario: wasm 入口缺覆盖率工具报错可行动

- **WHEN** 本地缺 llvm-tools 三件套（`llc`/`llvm-profdata`/`llvm-cov`）、
  wasi-sdk clang 或 `wasm-bindgen` 之一时运行 `pnpm test:browser`
- **THEN** 脚本在插桩构建前以非零码退出，stderr 打印对应安装指引
  （`rustup component add llvm-tools` / `browser/scripts/install_wasi_sdk.sh` /
  `browser/scripts/install_wasm_bindgen_cli.sh`），不发起自动安装

#### Scenario: wasm 入口缺工具或缺浏览器报错可行动

- **WHEN** 本地缺 `wasm-pack`、`wasm-opt`、`wasm32-unknown-unknown` 目标或 chromium
  之一时运行 `pnpm test:browser`
- **THEN** 脚本在任何 build/测试执行前以非零码退出，stderr 打印对应安装命令
  （`browser/scripts/install_wasm_pack.sh`、`browser/scripts/install_binaryen.sh`、
  `rustup target add wasm32-unknown-unknown`、playwright chromium 安装命令），
  不发起网络安装

#### Scenario: ci.yml browser job 不再内联测试命令

- **WHEN** 检查 `ci.yml` 的 browser job 测试步骤
- **THEN** 测试步骤为单行 `pnpm -C browser test`，无内联的产物构建 /
  `test:unit` / `test:e2e` 命令；前置工具安装步仍在调该命令之前

#### Scenario: 根 test:browser 纳入本地聚合

- **WHEN** 检查根 `package.json` 的 `test` 聚合脚本
- **THEN** 聚合链含 `pnpm test:browser`，本地 `pnpm test` 覆盖到真浏览器套件

#### Scenario: node 版本轴 wasm 验证保留

- **WHEN** 检查 `ci.yml` 的 node job
- **THEN** 仍含 browser 产物构建步骤与独立的 `pnpm -C browser test:unit` step，
  node 矩阵继续验浏览器产物跨 node 版本可加载；browser 产物构建在 browser job
  与 node job 各自幂等执行、互不依赖（无跨 job `needs` 依赖）

### Requirement: cross-binding 测试根聚合入口

根 `package.json` MUST 提供 `test:cross` 入口，薄调用 `scripts/run/test_cross.sh`，
使本地单命令复现 CI node job 的跨绑定对拍面，且 MUST `set -euo pipefail`。
该脚本 MUST 承载原 ci.yml node job 内联的全部前置，CI MUST NOT 再保留这段内联前置
（缩成一行 `bash scripts/run/test_cross.sh`）。本地跑绿 MUST 等价于 CI node job
同口径通过。脚本 MUST 在 dump 前探测 napi/browser 产物存在性，缺则行动化报错而非
自行构建（这两端由 `node/scripts/test.sh` 与 `pnpm -C browser build` 构建）：napi
缺失提示 `pnpm test:node`；browser 端产物的探测对象 MUST 是 `browser/dist/`（源头
构建产物），缺失时提示 `pnpm -C browser build`，MUST NOT 以 typescript/dist 的发布
副本作为探测或消费对象。python 胶水在本 job 无构建者，脚本 MUST 在 dump 前调用
`bash python/scripts/build.sh` 自行构建（uv sync、maturin develop、stub_gen 的命令
细节只在 build.sh 一处定义，test_cross.sh MUST NOT 复制）；CI node job MUST NOT
为 python 构建保留独立步骤。dump MUST 按端拆为两条命令：node 端
`node/scripts/dump.mjs`、browser 端 `browser/scripts/dump.mjs`（真浏览器 harness，
见 zero-copy-roundtrip spec）。

容差：存在性与退出码闸门，无数值阈值；四端数值容差沿用 `oracle/manifest.json`
现有定义，本条不新增数值。

#### Scenario: cross 入口本地全链绿

- **WHEN** 开发者在仓库根运行 `pnpm test:cross` 且 napi/browser 产物齐备
- **THEN** 脚本先经 `python/scripts/build.sh` 构建 python 胶水，再依次执行四端
  dump、`compare_cross.py` 阅卷、词汇类型与动词集合闸门，全部通过则 exit 0

#### Scenario: cross 入口缺 napi/browser 产物报错可行动

- **WHEN** napi 原生产物或 browser 端 wasm 产物缺失时运行 `pnpm test:cross`
- **THEN** 脚本在 dump 执行前以非零码退出，napi 缺失打印 `pnpm test:node`、
  browser 产物缺失打印 `pnpm -C browser build`，不发起构建或网络安装

#### Scenario: cross 本地与 CI 同脚本

- **WHEN** 对比本地 `pnpm test:cross` 与 ci.yml node job 的 cross 步骤
- **THEN** 两端都只调用 `scripts/run/test_cross.sh`，dump/阅卷的参数与 python
  构建的调用只在该脚本内定义一处；python 构建参数（uv sync/maturin/stub_gen/
  LD_LIBRARY_PATH）只在 `python/scripts/build.sh` 内定义一处；CI node job 无
  独立的 python 构建步骤

### Requirement: 根 test 总聚合入口

根 `package.json` MUST 提供 `test` 入口，按 `test:rs` → `test:py` → `test:node` →
`test:browser` → `test:cross` 顺序串联五个单端入口，使开发者一条命令跑全量本地
测试。该入口 MUST 为本地专用，CI MUST NOT 新增 `pnpm test` 步骤（CI 各测试入口
分布在不同 job 无法同场聚合，逐 job 调用保持不变）。

容差：存在性与退出码闸门，无数值阈值；各单端入口的阈值沿用各自 Requirement
与 `coverage_gate.py` 现有定义，本条不新增数值。

#### Scenario: 一条命令跑全量

- **WHEN** 开发者在仓库根运行 `pnpm test` 且工具与产物齐备
- **THEN** 依次执行 `test:rs`、`test:py`、`test:node`、`test:browser`、`test:cross`，
  任一失败即非零退出，全通过则 exit 0

#### Scenario: CI 不聚合 pnpm test

- **WHEN** 查看 ci.yml 任一 job 的步骤序列
- **THEN** 不出现 `pnpm test` 调用，各测试入口仍按 job 分别调用

### Requirement: 覆盖率门槛生效（铁律七）

CI MUST 启用覆盖率采集并使 100% 行覆盖门槛生效，且 MUST 按 crate/包归属
独立度量、独立地板：core 用
`cargo llvm-cov -p netwave --codecov --output-path coverage/coverage-core.json`

- `scripts/coverage_gate.py coverage/coverage-core.json 100`
  （单 crate + codecov 行合并：同一行任一二进制执行过即计覆盖，绕开默认
  report 按实例计缺的重复计数，LL-057），Python 用
  `pytest-cov --cov-fail-under=100`（python 侧仅胶水时豁免项逐条标注），
  Node/wasm 用 vitest coverage `lines: 100` 阈值写进配置。结构性不可达代码
  MUST 逐条标注豁免（stable 通道 `#[cfg(not(coverage))]` / `# pragma: no cover` /
  `/* v8 ignore start/stop */`，vitest v8 provider；`#[coverage(off)]`
  nightly-only 禁用，LL-020）并附理由。impl 块宏属性行（`#[pymethods]` /
  `#[napi ...]`）MUST 由阅卷脚本按模式豁免（该行缺命中、源码行匹配该宏属性、
  下方首个代码行以 `impl` 开头）——llvm-cov 把宏属性行计作一个 region，宏
  展开 wrapper 的实例计数不并回该行（rustc#79651），该行结构性不可命中，且
  llvm-cov 不认 lcov-perl 的 `LCOV_EXCL_*` 行级标记、无稳定行级排除参数；
  源码读不到的缺行 MUST NOT 豁免（照常报红）；豁免 MUST NOT 硬编码行号。

绑定 crate（python、node）的 rust 胶水行 MUST 在各自语言 job
内以 `cargo llvm-cov show-env --sh --no-cfg-coverage` + 构建 + 外部测试驱动
（pytest / vitest）+ `cargo llvm-cov report --codecov` 采集
（show-env、clean、构建、外部测试、report MUST 同一 step——环境变量不跨 step；
`--no-cfg-coverage` 防 show-env 默认 `cfg(coverage)` 剥掉源码胶水；
node 的 report MUST 带 `--target <triple>`——napi `--platform` 把对象
建进 `target/<triple>/debug/`，不带则 report 只搜 host `target/debug` 报 not found；
python 的 maturin 不带 `--target`，对象落 host `target/debug`，report 无需 `--target`），
报告以 `--ignore-filename-regex` 剔除 core 路径后独立阅卷——core 行归
core 报告、胶水行归胶水报告，互不重复计分；绑定 crate 由 show-env/report
外部驱动采集度量。browser crate（netwave-browser）的 rust 行覆盖率 MUST 以 minicov runtime +
`RUSTC_BOOTSTRAP=1` 解锁 `-Zno-profiler-runtime` 在钉死 stable 上编插桩 wasm，
由真浏览器 job（chromium Worker）采集——browser crate 的 fetch 后端把 global
scope 做成参数注入，生产传真实 global、测试传无 fetch 能力的假 scope，故
「无 fetch 能力 scope」臂 MUST 由单元测试驱动命中（不再真不可达）：minicov 的
wasm32 C runtime MUST 由能编 wasm32 的 clang（wasi-sdk 自带，`CC` 指向
`browser/scripts/install_wasi_sdk.sh` 装到 `~/.local` 的 clang）编译（gcc 无 wasm32
后端），插桩构建走独立 target dir（不覆盖生产 `build` 产物），dump 导出
MUST 以 `#[cfg(feature = "coverage")]` 门控（生产产物零污染），profraw MUST
由浏览器测试末尾经 worker 控制消息调 dump 倒出、以 base64 经 vitest browser
command 回传 node 落盘（Uint8Array 直传经序列化降级成 Object，故须 base64），
profraw 文件名 MUST 带 minicov module_signature 防多 worker 覆盖，合并 profraw
MUST 用 `llvm-profdata merge` 加 `-sparse`，合并后以 `llc` 把 `.ll`（由
`--emit=llvm-ir` 产出）编成宿主对象文件，再调 `llvm-cov export --format=lcov`
（llvm-cov 读不了 wasm 符号，故须先 `llc` 编宿主 `.o`；llvm-cov 无 `--codecov`
flag，那是 cargo-llvm-cov 的，散装 `.o` 无独立 codecov 入口）。报告 MUST 度量
browser crate 的绑定代码（句柄表、dispatch、fetch），以 `--ignore-filename-regex`
剔除 `.cargo/registry` 第三方后独立阅卷，落 `coverage/coverage-browser.lcov` 并以
`scripts/coverage_gate.py ... 100` 阅卷（该脚本 MUST 支持 lcov tracefile 输入，
把每条 `DA:<行>,<命中>` 视作 OR 合并后的行级命中；浏览器端 rust 地板为 100，
与其他链同地板——fetch「无 fetch-capable scope」臂经 global 参数注入消解后
可被单元测试命中，不再是地板降到 99 的理由）。
浏览器端 rust 覆盖率链前后 MUST 各执行 `clean_stray_profraw.py`。浏览器端 rust
覆盖率 MUST 仅在真浏览器 job 单采（node matrix 格的浏览器套件维持 TS-only v8，不产
浏览器 lcov）。浏览器端 TS 层 vitest 100% 门槛不变。

#### Scenario: 空 crate 即 100%

- **WHEN** 各 crate/包只有最小 hello/往返代码且全部被测试执行
- **THEN** 覆盖率 job 通过（lines = 100%）

#### Scenario: 未测代码即红

- **WHEN** 新增一行未被任何测试执行的产码
- **THEN** 覆盖率 job 失败（exit ≠ 0），PR 不可合并

#### Scenario: 胶水行未测即红

- **WHEN** `python/src/` 或 `node/src/` 新增一行未被
  pytest / vitest 任何用例执行的 rust 胶水产码
- **THEN** 对应 job 的胶水阅卷（`coverage_gate.py` 对
  `coverage/coverage-python.json` / `coverage/coverage-native.json`）
  失败（exit ≠ 0），PR 不可合并

#### Scenario: 宏属性行按模式豁免不误红

- **WHEN** 胶水报告缺行是 `impl` 块上的 `#[pymethods]` / `#[napi ...]`
  宏属性行（宏展开 wrapper 实例计数不并回该行，rustc#79651）
- **THEN** 阅卷脚本按三重条件豁免该行并打印理由，阅卷不因此判红；
  缺行源码读不到时不豁免、照常报红

#### Scenario: wasm browser-gated 代码未测即红

- **WHEN** `browser/src/` 的句柄表/dispatch/fetch 代码新增一行未被真浏览器
  wasm 套件或单元测试任何用例执行
- **THEN** `coverage_gate.py` 对 `coverage/coverage-browser.lcov` 阅卷失败
  （exit ≠ 0），PR 不可合并

#### Scenario: wasm 覆盖率报告须含 core browser 路径且命中大于零

- **WHEN** 生成 `coverage/coverage-browser.lcov`
- **THEN** 报告 MUST 含 `browser/src/` 路径行且命中数 > 0（仅命令 exit 0
  不算通，LL-093）；缺目标路径行或全零命中即判链未生效、阅卷失败

#### Scenario: wasm 豁免须先经人工确认清单

- **WHEN** `coverage/coverage-browser.lcov` 出现未达 100% 地板的行
- **THEN** MUST NOT 直接豁免；先列「真不可达」候选清单（逐条附文件+行号+
  不可达理由）交人工确认，确认后方可按 stable 通道标注豁免；未确认者 MUST
  补单元测试至达标（fetch「无 fetch-capable scope」臂经 global 参数注入后
  MUST 由单元测试命中，不再计入地板容差）

#### Scenario: 生产 wasm 产物不含覆盖率导出

- **WHEN** 运行 `pnpm -C browser build`（不带 coverage feature）
- **THEN** 产出的 wasm 不含 `__cov_dump`/`__cov_ptr`/`__cov_len` 导出
  （feature 门控），发布产物零污染

### Requirement: wasm 覆盖率链的编译与阅卷工具均无需 sudo

wasm rust 覆盖率链分两段取工具，均 MUST NOT 依赖 sudo：编译期 minicov 的
wasm32 C runtime MUST 由 wasi-sdk 自带的标准 clang 编译（`browser/scripts/install_wasi_sdk.sh`
下 tarball 解压到 `~/.local/opt/wasi-sdk`，仿 browser/scripts/install_binaryen.sh）；阅卷期
`llc`/`llvm-profdata`/`llvm-cov` MUST 取自钉版 rust 工具链自带的 `llvm-tools`
组件（写进 `rust-toolchain.toml` 的 `components`，rustup 激活工具链时自动装）。
`browser/scripts/test.sh` MUST 从 `$(rustc --print sysroot)` 下的 llvm-tools bin
目录取阅卷三件套，MUST 探测 wasi-sdk clang、缺失时提示跑
`browser/scripts/install_wasi_sdk.sh` 并以非零退出。

#### Scenario: 缺 wasi-sdk clang 时本地测试入口可行动报错

- **WHEN** 本机未装 wasi-sdk clang 时运行 `pnpm test:browser`
- **THEN** `browser/scripts/test.sh` 探测段打印跑 `browser/scripts/install_wasi_sdk.sh` 的指引并以非零退出，
  不发起自动安装

#### Scenario: llvm-tools 组件随工具链自动就位

- **WHEN** rustup 激活 `rust-toolchain.toml` 钉定的工具链（本地或 CI）
- **THEN** `llvm-tools` 组件随之安装，`$(rustc --print sysroot)` 下 llvm-tools
  bin 目录含 `llc`/`llvm-profdata`/`llvm-cov`，`browser/scripts/test.sh` 无需外部安装步即可阅卷
