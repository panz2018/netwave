# Tasks

## 1. core：输入引擎（先 red 后 green）

- [x] 1.1 red：`core/tests/` 加失败测试锁 `parse_body` 契约——脏语料（CRLF、隔行 `!` 注释、tab 分隔、科学计数）解析成功且与现状解析器逐位等；跨行数据块（一行 2 个数据块 / 一块跨 3 行）经 stride 断言回退 token 流路径且结果与现状逐位等；`line-aware-parse` 快路径对干净文件生效（以测试内计数器或 cfg 断言走快路径） 验证: `cargo test -p netwave parse`
- [x] 1.2 green：实现私有 `parse_body(&[u8])`（scan_header + memchr 数行 + `MaybeUninit` 并行 `fill_rows`），`from_text` 改 `as_bytes` 薄包装、`from_bytes` UTF-8 只校验不转码（注释按需解码，猜测链/显式指令契约逐字不变）；`ryu` 不进解析侧（std parse 已 Eisel-Lemire） 验证: `cargo test -p netwave parse`
- [x] 1.3 red：`mmap` 失败测试——`from_file` 对空文件报 `MissingOptionLine`（不 panic）、对不存在路径报 `TouchstoneError::Io`、解析后文件可立即删除（mmap 已 drop）；`available_parallelism` 断言线程数取自硬件（测试内以 `taskset`/affinity 收窄核数复跑，并行=串行逐位等） 验证: `cargo test -p netwave from_file`
- [x] 1.4 green：`from_file` 走 `mmap`（native feature 门控）直喂 `parse_body`，解析完即 drop；8k 频点阈值以下单线程；scope 现开现收无线程池 验证: `cargo test -p netwave from_file`
- [x] 1.5 red：乱序回退失败测试——随机乱序 + 含负频率/NaN/重复频率语料：`radix-sort-fallback` 结果与现状 `sort_and_check_f` 全等（序全等 + s 块 gather 逐位等），重复频率报 `DuplicateFrequency{f}` 语义不变 验证: `cargo test -p netwave sort`
- [x] 1.6 green：实现 f64→u64 全序 key 并行基数排序 + 原位循环置换替换 `sort_and_check_f` 的全量拷贝重排；升序快路径整步跳过（段内升序 + 边界对 + 合并后并行 `windows(2)` 扫描） 验证: `cargo test -p netwave sort`

## 2. core：输出引擎（先 red 后 green）

- [x] 2.1 red：`core/tests/` 加失败测试锁 `write_body` 契约——并行导出与单线程导出逐字节等（RI/MA/DB × S/Z/Y/G/H 矩阵抽样）；非有限值往返：含 `inf`/`-inf`/`NaN` 的 s 导出成功（`ryu` `format` 输出与 std `format!` 逐字符同）且回读解析回原值；`-0.0` 字面量为 `"-0.0"`（前次假勾已订正：语料 20_000 点低于 `ROW_CHUNK=32_768`，两侧都走串行、多核分支零执行；语料改 40_000 点后父进程真进并行臂，`taskset -c 0` 子进程走串行，比对成立） 验证: `cargo test -p netwave to_text`
- [x] 2.2 green：实现私有 `write_body<W: io::Write>`（AtomicUsize 窃取 + `sync_channel` 背压 + 乱序重排 + `ryu`），`to_text`/`to_bytes` 退化为 Vec sink 薄包装；改写硬编码字面量断言（`1`→`1.0`、大写 `E`、`-0`→`-0.0`，约 8 处） 验证: `cargo test -p netwave to_text`
- [x] 2.3 red：`fused-transform` 失败测试——`to_file(path, Z, RI)` 输出与 `to_file(path, S)→z()` 全量路径逐字节等（变换融合不改输出）；`handle-close-on-error` 失败测试——对只读目录/满盘模拟路径 `to_file` 报错后，同一路径立即重写与删除均成功（句柄已随错误路径 Drop 关闭） 验证: `cargo test -p netwave to_file`
- [x] 2.4 green：`to_file` = `File::create` + `BufWriter` → File sink 流式直写；parameter≠S 时域变换融进 worker（栈上逐点变换，零中间域缓冲）；编码热路径零转码、头部注释 `CharNotLatin1` 先于首字节失败 验证: `cargo test -p netwave to_file`
- [x] 2.5 green：写出驱动统一（已定裁决 `write-driver-unify`）——单核与多核共用 `render_chunk` 渲染器与 `flush_prefix` 块序落盘状态机，删串行臂的整文件物化（单核导出的额外内存由"整个输出文件大小"降到一个块）；`ROW_CHUNK` 提为模块常量供两驱动共用 验证: `cargo test -p netwave to_text`
- [x] 2.6 green：写出通道改在 `thread::scope` 体内创建（已定裁决 `channel-scope-drop`）——写失败的 `?` 早退先 drop 接收端再 join worker；实测通道建在 scope 外时并行导出遇写失败永久死锁（12 块 > `sync_channel(8)` 深度复现），加两测锁死：小语料走串行、12×`ROW_CHUNK` 点语料走并行 验证: `cargo test -p netwave failing_sink`
- [x] 2.7 green：`check_budget` 改收 `Option<u64>`、调用点无条件执行（已定裁决 `budget-guard-call-site`）——native 构建每次解析都踩守卫行，预算语义不变（`None` = 不设上限），`None` 与溢出语料各加单测 验证: `cargo test -p netwave budget`
- [x] 2.8 green：`from_file` 的映射步骤改由调用方供给（已定裁决 `mmap-refusal-injection`）——`from_file` 降为薄包装、私有 `map_file` 收 `FnOnce(&File) -> io::Result<Mmap>`，单测注入必失败映射器覆盖"系统拒绝映射"错误臂（三平台确定性触发，实测该行区段计数 1/6→6/6）；映射失败 MUST NOT 退回普通读（实测快路 1.34s/私有峰值 1142MiB，退路等于再养一套读实现） 验证: `python3 scripts/coverage_gate.py coverage/coverage-core.json 100`
- [x] 2.9 green：本轮红因闭环核对（已定裁决 `round-scope-ci-green`）——rust 四格红因（core 覆盖率缺行）收到阅卷 100%（缺行 59→0），browser×4 与 node×5 的红因（ryu 符号零断言）已在 `ca77c86` 闭环；自适应参数、pass-1 扫描并行化与 GPU 不在本轮，由后续 change 承载 验证: `python3 scripts/coverage_gate.py coverage/coverage-core.json 100`

## 3. core：错误变体与守卫

- [x] 3.1 red→green：新增 `TouchstoneError::Io { context, source }`（显式 `map_err` 构造——thiserror `#[from]` 与 context 字段互斥，见已定裁决），`to_file`/`from_file` 的 IO 错误改走该变体（不再塞 `Syntax{token}`）；穷举 match 调用点与测试同步 验证: `cargo test -p netwave error`
- [x] 3.2 red→green：新增 `MemoryBudgetExceeded { points, budget_bytes }`；守卫仅 wasm 生效（已定裁决：native 无内存墙不卡预算，feature `wasm-budget` 门控）；检查点 = pass-1 行数在分配 s 前（`check_budget` 纯函数，checked_mul 防溢出）；预算常数 config 一处定义（`constants::S_BODY_BUDGET_BYTES`，wasm32 取 `budget-2.5GiB` 口径）；报错文案带精确点数与"改用 native/python/node"指引 验证: `cargo test -p netwave budget`
- [x] 3.3 依赖净增：core `Cargo.toml` 加 `ryu` + `memchr`，`memmap2` 挂 native feature；`pnpm check:outdated` 口径下三依赖为最新稳定版 验证: `cargo test -p netwave`

## 4. python 绑定

- [x] 4.1 red→green：`py.detach` 补齐——`from_text`/`to_text`/`to_bytes` 释放 GIL（测试：解析期间他线程 ticker 计数 >0）；`from_bytes` 对不可变 `bytes` 零拷贝借用（持 `Py<PyBytes>` 引用），`bytearray`/`memoryview` 维持拷贝（测试断言可变 buffer 路径结果不变） 验证: `pnpm test:py`

## 5. node 绑定

- [x] 5.1 red→green：`AsyncTask` 化——`fromText`/`fromBytes`/`toText`/`toBytes` 与 `z`/`y`/`g`/`h` getter 转 AsyncTask（**BREAKING**：JS 返回 Promise；测试改 await，断言执行期间 `setInterval` ticker 计数 >0 即事件循环不冻结）；Buffer 维持拷贝 验证: `pnpm test:node`

## 6. browser 绑定

- [ ] 6.1 red→green：`stream-chunk-load`——`fromFile`/`fromUrl` 改 `File.stream()`/fetch 逐块喂 `parse_body`（行边界切块、消费即释放）；测试：与整块 `fromBytes` 结果逐位等，峰值断言（块窗口上限入测试常量） 验证: `pnpm test:browser`
- [ ] 6.2 red→green：`transfer-pool`——主 worker 按行边界切区间派生临时解析 worker（数量 `navigator.hardwareConcurrency` 派生），字节段/数值段全经 transfer，任务毕即终止；测试：并行解析与单 worker 结果逐位等、无常驻 worker 泄漏（存活常驻数仍为 1） 验证: `pnpm test:browser`
- [ ] 6.3 red→green：`toWritable`——TS 泵循环调 core 块函数出口逐块 `writer.write()`（core 侧把 `write_body` 窃取循环体以 wasm export 出口，不新增引擎）；测试：`toWritable` 输出与 `toFile` 逐字节等（WritableStream 桩收集）；`onProgress` 回调只住 TS glue 验证: `pnpm test:browser`
- [ ] 6.4 守卫：浏览器逐块累计行数超 `budget-2.5GiB` 预算即中止报 `MemoryBudgetExceeded`（测试：小预算注入触发，报错含精确点数） 验证: `pnpm test:browser`

## 7. 闸门与跨端

- [ ] 7.1 `check_verbs.py`：动词集加 `toWritable` 并建浏览器独有清单豁免（铁律十二 MODIFIED 口径：core/python/node 三端相等 + 浏览器 = 三端 ∪ 登记清单）；三端动词集其余成员零漂移 验证: `pnpm check`
- [ ] 7.2 cross-binding 对拍：四端对同一脏语料（CRLF/隔行注释/tab/MA/DB/乱序）`from_*`→`to_*` 输出逐字节等；node 全 Promise 化后对拍脚本同步 await 验证: `pnpm test:cross`
- [ ] 7.3 spec delta 核对：`openspec validate io-engines-parallel-streaming --strict` 通过（铁律八/十二 MODIFIED 全量 scenario 复制无遗漏） 验证: `openspec validate io-engines-parallel-streaming --strict`
- [x] 7.4 green：浏览器覆盖率链的静默退出改造成"失败即报"（已定裁决 `chain-failure-must-speak`）——`.ll` 取值命令零命中时**赋值语句自身失败**，`set -e` 在守卫之前静默中止（CI run #274 browser windows-latest：139 测试全绿、零输出、退出码 1，守卫成死代码），现加 `|| true` 使既有守卫的人话提示可达，并置 `set -Eeuo pipefail` + ERR trap 打印失败行号与命令；Windows 真因 MUST 待该报出后再定，禁硬猜（LL-099）；证据：`bash -n browser/scripts/test.sh` 通过，受控样例双向复现（零命中→打印守卫句；命令替换失败→打印行号与命令） 验证: `pnpm test:browser`
- [x] 7.5 green：任务闸门同型缺陷一并修掉（已定裁决 `gate-failure-must-speak`）——`scripts/check_tasks.py` 的 `run_command` 原把 `capture_output=True` 的输出丢弃、只回传退出码，验证命令红了只剩 `exit 101`；现非零退出打印命令原文与该命令输出尾部（末 40 行、每行截 300 字），成功零输出，判定口径不变。证据：4 条新单测先红（3 failed）后绿（36 passed），真实红场景受控复现报出 `line 7: LLVM_BIN: unbound variable` 与未完成任务号，演示目录已清 验证: `pnpm check:py`

## 8. 收尾闸门（apply guidance 全集）

- [ ] 8.1 Plan/ 同步（锚点 `Plan/`）：本 change 完成结论在 `Plan/性能研究十三轮交接.md` 与 `Plan/性能修复与并行架构.md` 的对应章节当场删除，未完成任务行保留或迁入待办段；缓办清单（Ctrl-C 取消、内存自适应、native 进度回调、wasm64 观察）落 `Plan/` 验证: `pnpm check:md`
- [ ] 8.2 全量测试（review 之前）：四端 + 跨端对拍全绿 验证: `pnpm test`
- [ ] 8.3 旧名清零（锚点 `旧名清零`）：改名/删除符号（`sort_and_check_f` 全量拷贝路径、`decode_bytes` 全文转 String、`to_file` 的 `to_bytes→to_text→fs::write` 三连）退役残留由门禁从 diff 机器推导自判卷 验证: `pnpm check`
- [ ] 8.4 引用归位（锚点 `引用归位`）：对每个改名/删除条目 grep 全仓 spec 与文档散文逐条确认已随改动更新（死引用即改） 验证: `pnpm check`
- [ ] 8.5 三轴 review（锚点 `三轴`）：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，diff 文件集逐文件对上 tasks.md，硬伤清零才准入 check:outdated 验证: `pnpm check`
- [ ] 8.6 迟到追加（锚点 `迟到追加`）：收尾复查 proposal.md「已定裁决」每个关键词的载体任务已打勾，apply 中途新拍板已追加并补任务行 验证: `python3 scripts/check_proposal.py`
- [ ] 8.7 跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化所报 LAG 至 SUMMARY 归零，复跑至退出码 0 验证: `pnpm check:outdated`
