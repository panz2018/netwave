# Tasks

任务行＝动作 + 验收判据 + `验证:`（根聚合入口，由 `pnpm check:tasks` 复跑取退出码）。
实测数字、落地形态与函数名以代码、测试和 CI 闸门为唯一真相源，本文件不复述。

## 1. core：输入引擎（red 先于 green）

- [x] 1.1 red：`core/tests/` 加失败测试锁字节引擎契约——脏语料（CRLF、隔行 `!` 注释、tab 分隔、科学计数）与跨行数据块解析成功且与既有解析器逐位等，干净文件走行感知快路径 验证: `pnpm test:rs`
- [x] 1.2 green：实现已定裁决 `line-aware-parse` 的私有字节引擎 `parse_body`（数行成块 + `MaybeUninit` 并行填充），`from_text` 降为薄包装、`from_bytes` 对 UTF-8 只校验不转码；docs 达「元规则 教学式文档」标准 验证: `pnpm test:rs`
- [x] 1.3 red：`from_file` 失败测试——空文件报 `MissingOptionLine`（不 panic）、不存在路径报 `TouchstoneError::Io`、解析后文件立即可删；并行与串行逐位等 验证: `pnpm test:rs`
- [x] 1.4 green：`from_file` 走 `mmap`（native feature 门控）直喂字节引擎、解析完即释放；小文件单线程，线程数取自 `available_parallelism`（纯硬件派生）；docs 达教学式标准 验证: `pnpm test:rs`
- [x] 1.5 red：乱序回退失败测试——随机乱序 + 负频率/NaN/重复频率语料，`radix-sort-fallback` 与既有实现全等，重复频率报 `DuplicateFrequency{f}` 语义不变 验证: `pnpm test:rs`
- [x] 1.6 green：实现已定裁决 `radix-sort-fallback`——f64 全序 key 并行基数排序 + 原位循环置换替换全量拷贝重排，升序整步跳过；docs 达教学式标准 验证: `pnpm test:rs`
- [x] 1.7 red：已定裁决 `stream-no-restart` 的失败测试——增量入口（`feed(chunk)`/`finish()`）对脏形状与整块入口逐位等，错误载荷一字不差 验证: `pnpm test:rs`
- [x] 1.8 green：实现增量驱动 `core/src/touchstone/stream.rs`，违例字节直接交给它续接，不回退、不重读源头；docs 达教学式标准 验证: `pnpm test:rs`

## 2. core：输出引擎（red 先于 green）

- [x] 2.1 red：`core/tests/` 锁写出契约——并行与单线程导出逐字节等（RI/MA/DB × S/Z/Y/G/H 抽样）；`inf`/`-inf`/`NaN`/`-0.0` 往返成功且字面量断言同步 验证: `pnpm test:rs`
- [x] 2.2 green：实现私有写出引擎 `write_body`（窃取并行 + 通道背压 + 乱序重排 + `ryu`），`to_text`/`to_bytes` 降为 Vec sink 薄包装；docs 达教学式标准 验证: `pnpm test:rs`
- [x] 2.3 red：`fused-transform` 失败测试——`to_file(path, Z, RI)` 与 `to_file(path, S)→z()` 逐字节等；`handle-close-on-error` 失败测试——写失败后同路径立即可重写与删除 验证: `pnpm test:rs`
- [x] 2.4 green：`to_file` = File sink 流式直写；parameter≠S 时域变换融进格式化 worker（零中间域缓冲），编码热路径零转码；docs 达教学式标准 验证: `pnpm test:rs`
- [x] 2.5 green：实现已定裁决 `write-driver-unify`——单核与多核共用同一渲染器与块序落盘状态机，删串行臂的整文件物化 验证: `pnpm test:rs`
- [x] 2.6 green：实现已定裁决 `channel-scope-drop`——写出通道在 scope 体内创建，写失败早退先 drop 接收端再 join；两测锁死原死锁形状 验证: `pnpm test:rs`
- [x] 2.7 green：实现已定裁决 `budget-guard-call-site`——预算守卫收 `Option<u64>` 且调用点无条件执行，`None` 与溢出语料各加单测 验证: `pnpm test:rs`
- [x] 2.8 green：实现已定裁决 `mmap-refusal-injection`——映射步骤改由调用方供给，单测注入必失败映射器覆盖"系统拒绝映射"错误臂 验证: `pnpm test:rs`
- [x] 2.9 green：实现已定裁决 `round-scope-ci-green`——本轮红因闭环核对，core 阅卷收到 100%；自适应参数与 GPU 不在本轮 验证: `pnpm test:rs`

## 3. core：错误变体与守卫

- [x] 3.1 red→green：新增 `TouchstoneError::Io { context, source }`，`to_file`/`from_file` 的 IO 错误改走该变体（不再塞 `Syntax{token}`），穷举 match 与测试同步 验证: `pnpm test:rs`
- [x] 3.2 red→green：新增 `MemoryBudgetExceeded { points, budget_bytes }`；守卫仅 wasm 生效（feature 门控），检查点在分配 s 之前，预算常数一处定义 验证: `pnpm test:rs`
- [x] 3.3 依赖净增：core 加 `ryu` + `memchr`，`memmap2` 挂 native feature；三者按 `pnpm check:outdated` 口径为最新稳定版 验证: `pnpm test:rs`

## 4. python 绑定

- [x] 4.1 red→green：`from_text`/`to_text`/`to_bytes` 释放 GIL（`py.detach`，测试断言解析期间他线程 ticker 计数 >0）；`from_bytes` 对不可变 `bytes` 零拷贝借用，可变 buffer 维持拷贝 验证: `pnpm test:py`

## 5. node 绑定

- [x] 5.1 red→green：四个动词与 z/y/g/h getter 改 `AsyncTask`（**BREAKING**：返回 Promise，测试改 await 并断言事件循环不冻结）；Buffer 维持拷贝 验证: `pnpm test:node`

## 6. browser 绑定

- [x] 6.1 red→green：`stream-chunk-load`——`fromFile`/`fromUrl` 改逐块喂增量入口（行边界切块、消费即释放，已定裁决 `stream-no-restart`）；与整块 `fromBytes` 逐位等，窗口上限断言 验证: `pnpm test:browser`
- [x] 6.2 red→green：已定裁决 `transfer-pool`/`transfer-pool-landing`/`pool-fanout-shape-directive`——主 worker 按行边界切区间派生临时解析 worker（数量由 `navigator.hardwareConcurrency` 派生），字节段与数值段全经 transfer、任务毕即终止；并行与单 worker 逐位等，常驻 worker 存活数仍为 1 验证: `pnpm test:browser`
      · 阻塞待拍板：实测成本模型与 `transfer-pool` 冲突，阈值取值与测试接缝两事见
      `Plan/浏览器解析池的阈值与测试接缝.md`
- [x] 6.3 red→green：`toWritable`——core 把写出分块循环以 wasm export 出口（不新增第二套写引擎），TS 泵循环逐块 `writer.write()`；输出与 `toFile` 逐字节等，`onProgress` 只住 TS glue 验证: `pnpm test:browser`
- [x] 6.4 守卫：浏览器逐块累计超 `budget-2.5GiB` 即中止报 `MemoryBudgetExceeded` 含精确点数（已定裁决 `budget-seam-mock-patch`：小预算用 mock 与 patch 模拟，不新增用户可见 API、不造第二套构建） 验证: `pnpm test:browser`

## 7. 闸门与跨端

- [x] 7.1 `check_verbs.py`：动词集加 `toWritable` 并建浏览器独有清单豁免（铁律十二 MODIFIED 口径：三端集合相等 + 浏览器 = 三端 ∪ 登记清单；已定裁决 `core-pub-is-binding-plumbing` 的载体任务即本项），其余成员零漂移；闸门读的构建产物比源码旧时 MUST 自身报红（否则新增动词绕过闸门） 验证: `pnpm test:cross`
      · 新增登记清单 `BROWSER_ONLY_TOUCHSTONE_VERBS = {"toWritable"}`：python/node 仍须与
      规范集逐元素等，浏览器 = 规范集 ∪ 该清单，多一个少一个都算漂移（不是放开浏览器）
      · 已验该清单承重：把它清空闸门即报 `VERBS: browser.Touchstone … != …` 并非零退出
      · 本地实测：`python3 scripts/check_verbs.py` 0；`ruff check` 与 `ruff format --check` 0；
      `pnpm check` 0（本轮附带修掉两处新写的注释违规：注释内不得引铁律编号，见
      `check_comments` 的 STALE REF）
- [x] 7.2 cross-binding 对拍：`oracle/samples/` 干净语料的 `from_*`→`to_*` 渲染，core/python/node 三端逐字节等、浏览器按 manifest `core_tol` 数值化比较（该口径由已定裁决 `browser-export-compared-by-tol` 改自"四端逐字节等"，载体任务 10.1），node Promise 化后脚本同步 await；脏形状（CRLF、隔行注释、tab、MA/DB、乱序）按已定裁决 `oracle-corpus-clean-only` 归各端单测 inline fixture 验证: `pnpm test:cross`
- [x] 7.3 spec delta 核对：`openspec validate io-engines-parallel-streaming --strict` 通过且零警告（该判据由 openspec CLI 承载，本仓无根聚合入口） 验证: `openspec validate io-engines-parallel-streaming --strict`
- [x] 7.4 green：实现已定裁决 `chain-failure-must-speak`——浏览器覆盖率链的静默退出改"失败即报"，取值命令零命中即自身失败，ERR trap 打印行号与命令使守卫可达 验证: `pnpm test:browser`
- [x] 7.5 green：实现已定裁决 `gate-failure-must-speak`——任务闸门非零退出打印命令原文与输出尾部，只回传退出码即红 验证: `pnpm check:py`

## 追加实测：z() 提速与解析单路径（任务号沿用 9.x）

- [x] 9.1 red：量出浏览器一次 `ts.z` 的耗时与内存构成（core 计算 / wasm→JS 拷贝 / worker 传输三段分开计时），指明瓶颈段 验证: `pnpm test:browser`
- [x] 9.2 green：按 9.1 的根因同时降低 z() 的计算时间与峰值内存——域变换语义与输出逐位不变，位型钉桩测试先行；docs 达教学式标准 验证: `pnpm test:browser`
- [x] 9.3 green：按 9.2 的实测新基线下调 e2e z() 墙钟阈值，统计量换成同批多次调用的最小值（已定裁决 `bench-ceiling-only-tightens`：上限只降不升） 验证: `pnpm test:browser`
- [x] 9.4 green：按已定裁决 `bench-ceiling-only-tightens`「先量根因、时间与内存一起降、阈值只降不升」降低流式解析的计算时间与峰值内存，公开 API 一字不变；上限由 CI bench job 与 `scripts/bench_gate.py` 承载（本仓无 bench 的根聚合入口）；docs 达教学式标准 验证: `pnpm test:rs`
- [x] 9.5 green：按已定裁决 `compress-keeps-every-behavior` 保留三块守门代码（残窗留存、编码猜测延迟、增量本体），只允许行为等价的复用与去重 验证: `pnpm test:rs`
- [x] 9.6 red→green：按已定裁决 `one-parser-every-shape` 删掉慢路，整篇与流式共用同一套扫描 + 填充，慢路独占形状全部吸收进快路，行为含报错文本逐条与已发布版本相同（形状闸门先行）；docs 达教学式标准 验证: `pnpm test:rs`
- [x] 9.7 green：按已定裁决 `doc-budget-one-for-one` 偿还 delta 归档对主 spec 的净增——新增规则须等量删除过时/重复文字 验证: `pnpm check:meta`

## 收尾闸门：apply guidance 全集（任务号沿用 8.x，本 change 的最后一项是 `pnpm check:outdated`）

- [x] 8.1 Plan/ 同步（锚点 `Plan/`）：本 change 的完成结论在两份 Plan 性能文档的对应章节当场删除，未完成行保留或迁入待办段，缓办清单落 `Plan/` 新 md 验证: `pnpm check:md`
- [x] 8.2 全量测试（review 之前）：四端 + 跨端对拍全绿 验证: `pnpm test`
- [x] 8.3 旧名清零（锚点 `旧名清零`）：改名/删除符号的退役残留由门禁从 diff 机器推导、自判卷；`parse_path_counters` 随慢路退役的去向记在 commit message（已定裁决 `slow-path-counters-retired`） 验证: `pnpm check`
- [x] 8.4 引用归位（锚点 `引用归位`）：对每个改名/删除条目 grep 全仓 spec 与文档散文逐条确认已随改动更新，死引用即改；`.vscode/settings.json` 与 `.vscode/extensions.json` 的去向：整个 `.vscode/` 删除（本机已不用 VS Code，注入还写死机器专属路径），三件套 export 行随之从 `python/README.md` 删除；`scripts/check_pyo3_env.py` 与 `scripts/tests/test_check_pyo3_env.py` 的去向：构建形状修正后无坑可拦，随裁决 `pyo3-link-shape` 删除，判据本体是 `core/scripts/test.sh` 里看门狗的构建参数 验证: `pnpm check`
- [x] 8.5 三轴 review（锚点 `三轴`）：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，diff 文件集逐文件对上本文件，docs 教学式与注释规范同轴核查，硬伤清零才准入 `pnpm check:outdated` 验证: `pnpm check`
- [x] 8.6 迟到追加（锚点 `迟到追加`）：收尾复查「已定裁决」每个关键词的载体任务已打勾，apply 中途新拍板已追加并补任务行（2026-12-30 拷问轮追加裁决，本项随之重开；本轮复查：两节 41 个关键词逐一对上已打勾载体（`npm-global-deferred` 的载体 8.7 随该裁决 2026-12-31 复批打勾）） 验证: `pnpm check:meta`
- [x] 8.7 跑 `pnpm check:outdated`（锚点 `check:outdated`）并按 dependency-upgrade spec 消化所报 LAG 至 SUMMARY 归零，复跑至退出码 0；机器级全局 npm 那一项按已定裁决 `npm-global-deferred` 当轮不处理（该裁决 2026-12-31 复批为当轮限定，见 proposal） 验证: `pnpm check:outdated`
      · 收尾实测：体检报 14 LAG（cargo 13、tarball 1）全部消化——cargo lockfile 升到最高兼容版，
      `wasm-bindgen-cli` 按 crate 版本配套重装；复跑体检 `SUMMARY: 0 LAG` 退出码 0。npm 实测已是
      最新（缓办对象消失），验收按触及面跑 `pnpm check` + `pnpm test`（四端覆盖率全 100%、对拍绿）

## 收尾拍板批次（2026-12-30）

- [x] 10.0 拍板入账与 Plan 归并：`plan-notes-single-file`（Plan 收尾笔记归并为单一文件，过期交接笔记删除）、`live-view-is-goal`（delta 铁律八的 SAB 禁令已撤销，措辞与真冲突点记入 Plan）、`core-tests-split`、`ask-after-research`、`subagent-task-execution-study`、`perf-memory-ratchet`、`dep-hygiene-stale-pkgs` 的判据与后续任务一律记入 `Plan/待拍板与缓办清单.md`，`api-surface-audit` 审查表同处待人圈定（本行的 `验证:` 与 10.4 同因：任务闸门只读条目首个物理行，原换行写法被误报"验证: none"，纯格式修正、判据与命令未变） 验证: `pnpm check:md`
- [x] 10.1 修本 change 自己没做好的六处（不是新功能）：`dead-type-and-false-comments`、`browser-export-compared-by-tol`、`local-bench-gate-advisory`、`test-lock-race-fix`、`gate-exemption-self-test`、`pyo3-link-shape`（钩子里那次 `cannot find -lpython3.13` 的真因与构建形状见该裁决）（`thin-shell-sink-to-core` 与 `gate-exemption-self-test` 的「壳内非数字参数报错」那半是池的附属项，随 `pool-decision-deferred` 留后处理） 验证: `pnpm check`
- [x] 10.2 `pool-threshold-1m` + `pool-decision-deferred`：真 Chromium 尺寸扫描已量出盈亏点（≈45 万行 w4 / ≈80 万行 w18，触发区间 −12%～−35%，峰值内存 +30%，spawn 86× 于 Node），两条已写死判据互斥，删/留本轮不判、池代码原样留在工作树，数据与取舍表见 `Plan/待拍板与缓办清单.md`「解析池的真 Chromium 尺寸扫描」一节 验证: `pnpm test:browser`
- [x] 10.3 `comment-gate-widening`：注释闸门加中文考古叙述词与反引号连字符代号并补自测 验证: `pnpm check`
- [x] 10.4 `code-slim-no-perf-cost`：按 Plan 待圈定表执行的非池部分——`TouchstoneChunks::npoints` 降私有、worker 臂名补闸门登记、命名歧义四处改名（`onProgress(chunksDone, chunksTotal)`、`total()`→`nchunks()`、臂 `exportStart`→`toChunks`、`Scan::data`→`rows_buffer`）、`fromFile` 注释纠错、动词豁免理由纠错、冷路径合并（按编码渲染 / 注释拼接 / 几何与轴收尾收成 `resolve_layout`+`resolve_axis`）；「`fromBytes` 低于阈值时 pass-1 双跑」与错误优先级阶梯、`POOL_MIN_ROWS` 改名随 `pool-decision-deferred` 留后处理，取舍与未合并理由记在 `Plan/待拍板与缓办清单.md`「解析池的真 Chromium 尺寸扫描」附属项段 验证: `pnpm test`
- [x] 10.5 `ma-pin-host-libm` + LL-096 复发（修 CI 两格）：`browser/scripts/test.sh` 取 checkout root 的第二处 `.ll` 匹配改 `[\\/]+` 并补 roots 空值守卫（Windows 连红五轮的真因）；MA pin 移入 `pins::LIBM_SHAPES` 按 15 位有效数字评，两个驱动测试改走 `pins::TABLES`；账本补 LL-096 复发一条与 LL-042「超越函数结果是计算值」补充一条 验证: `pnpm test:rs`
- [x] 10.6 `pyo3-link-shape` 的平台尾差（修 CI 第三格）：macOS 上 extension-module 的 cdylib 不链 libpython，裸 `cargo build` 缺 `-undefined dynamic_lookup` → `rust (darwin-arm64)` Undefined symbols（maturin 自己补该参数故 maturin 格一直绿）；`python/build.rs` 改调上游 `pyo3_build_config::add_extension_module_link_args()`，账本 LL-014 补复发一条并等量压缩抵账 验证: `pnpm test:rs`
