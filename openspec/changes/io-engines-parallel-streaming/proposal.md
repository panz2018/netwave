# Proposal

## Why

现状 IO 链在每个入口/出口都物化一整个全文副本：`from_bytes` 先把字节解码成
String（1.29GB 输入即 +1.3GB），`to_file` 先经 `to_bytes`→`to_text` 拼出完整
字符串再落盘（再 +1.3GB），解析与格式化全程单线程。十三轮实测（
`Plan/性能研究十三轮交接.md`）证明：把两条链各塌缩为一个私有引擎后，整链
9.70s→0.49s（19.8×）、私有内存 4.1×，且全部改造逐位等可证。公开六动词
（`from_text`/`from_bytes`/`from_file`/`to_text`/`to_bytes`/`to_file`）名字与
语义全部保留，用户无需学习新接口。

## What Changes

- core 输入链塌缩为私有字节引擎 `parse_body(&[u8])`：`from_file` 用 `mmap`
  直喂（不再经 `from_bytes`→`from_text` 的全文解码副本）；`from_bytes` 对
  UTF-8 只校验不转码；`from_text` 变 `as_bytes` 薄包装。引擎 = 行感知两遍法
  （SIMD 数行 + `MaybeUninit` 并行填充）+ stride 断言违例回退 token 流解析器
  （"行≠数据块"契约不破）。
- 乱序文件回退不再全量拷贝重排：f64 全序 key 并行基数排序 + 原位循环置换
  （实测 589ms/40MB，现状 815ms/1.17GB）；升序快路径整步跳过。
- core 输出链塌缩为私有引擎 `write_body<W: io::Write>`：窃取并行 + `ryu`
  格式化（MUST 用 `format`，非 `format_finite`）+ 背压 + 乱序重排；
  `to_file` = File sink 流式直写（导出峰值 1.36GB→90MB 窗口），
  `to_text`/`to_bytes` = Vec sink 薄包装。导出 `parameter`≠S 时域变换融进
  worker（栈上变换，文件→文件换域零中间缓冲，实测链 4.8s/4.8GB→~0.9s）。
- 线程数一律 `std::thread::available_parallelism()`（min(affinity, cgroup)），
  8k 频点阈值以下走单线程；`std::thread::scope` 现开现收，无线程池。
- 错误语义：新增 `TouchstoneError::Io`（修正 IO 错误塞 `Syntax` 的语义错位）
  与 `MemoryBudgetExceeded`（浏览器内存守卫）；流式写失败经 RAII 关闭句柄
  （失败后可立即重写/删除同路径）。
- python：`from_text`/`to_text`/`to_bytes` 补 `py.detach`；`from_bytes` 对
  不可变 `bytes` 零拷贝借用（`bytearray`/`memoryview` 维持拷贝，防释放 GIL
  期间他线程写 buffer 静默错数）。
- node：`fromText`/`fromBytes`/`toText`/`toBytes` 与 `z`/`y`/`g`/`h` getter
  全部转 AsyncTask（**BREAKING**：JS 侧同步返回变 Promise；用户已授权
  "允许同步改异步，不需要考虑兼容"）。
- browser：`fromFile`/`fromUrl` 改流式喂块（`File.stream()`/fetch 逐块
  count+fill，消费即释放，峰值 = s 本体 + 窗口）；内存守卫精确制（native
  pass-1 分配前查、浏览器逐块累计查），wasm32 s 预算 2.5GiB config 常数，
  超限报 `MemoryBudgetExceeded`；解析 worker 池按行区间 transfer 传段并行
  （弃 SharedArrayBuffer，旧稿改判——SAB 绑死 COOP/COEP 部署门槛）；新增
  浏览器独有动词 `toWritable`（TS 泵 + core 既有块函数出口，真流式导出到
  WritableStream）；进度回调只住 TS glue。
- 依赖净增：`ryu` + `memmap2` + `memchr`（core，native feature 门控 mmap）。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `project-governance`：铁律八 MODIFIED——worker 池并行解析下"常驻 worker
  唯一 wasm 宿主"改为"常驻主 worker + 解析期临时 worker，数据仅经显式
  transfer 移动"；铁律十二 MODIFIED——动词集合允许浏览器独有成员
  （`toWritable`，平台能力所致，非别名）。

## Impact

- **代码**：`core/src/touchstone.rs` 及同族模块（双私有引擎、错误变体、
  radix 回退）、`python/src/lib.rs`、`node/src/lib.rs`、
  `browser/src/touchstone_glue.rs`、`browser/src/index.browser.ts`、
  `browser/src/netwave.worker.ts`。
- **闸门**：`scripts/check_verbs.py` 动词集加 `toWritable` 并允许浏览器独有
  成员；`scripts/check_comments.py` 等不动。
- **测试**：core 新增并行=串行逐字节等、脏语料（CRLF/隔行注释/tab）、乱序
  radix 回退、非有限值往返、写失败句柄可重用测试；四端各补对应回归；
  `pnpm test:cross` 四端对拍。
- **生成物**：`.pyi`/`.d.mts` 构建重生成，不手改。
- **受影响铁律**：铁律二（red 先于 green）、铁律六（native 底线只会更松，
  浏览器定标回写不在本 change）、铁律八（MODIFIED）、铁律十一（绑定薄壳——
  泵与池调度属 worker 协议层非业务逻辑，见 design）、铁律十二（MODIFIED）、
  铁律十四（覆盖率不牺牲性能路径）。

## Non-goals

- 不改六个公开动词的名字与 Rust/Python 签名（node 转 async 除外，已授权）。
- 不做 wasm64/memory64（工具链未熟：rust Tier 3、wasm-bindgen 无支持；
  预算常数留升级口）。
- 不做浏览器真浏览器性能定标与铁律六 wasm 段回写（归性能定标批）。
- 不做 python Ctrl-C 中断 Rust 计算、内存上限自适应、native 进度回调
  （写 Plan 缓办清单）。
- 不改 oracle 答卷布局与容差 manifest。

## Prior art

- scikit-rf `network.py` 的 `Network(file=...)` 单入口鸭子类型（本 change
  不采纳改名，维持 from__/to__ 家族——见已定裁决）；numpy/pyarrow 的
  "调用期间不得改动 buffer" 零拷贝契约（python `bytes` 借用采用其惯例）。
- ryu（`https://github.com/dtolnay/ryu`）最短往返格式化；memchr SIMD 数行；
  radix sort + cycle-leader 置换为排序置换标准做法（本仓实测
  `/tmp/nw-sort` 与 std 序全等）。
- Memory64 支持面实证：MDN `webassembly/memory64.json`（Chrome 133/
  Firefox 134/Safari 27.3）；rust `wasm64-unknown-unknown` Tier 3
  （`src/doc/rustc/src/platform-support/wasm64-unknown-unknown.md`）。

## 专家增补

- 非有限值往返：`ryu::Buffer::format` 对 `inf`/`-inf`/`NaN` 输出与 std
  `format!` 逐字符同（实测），`format_finite` 遇非有限值 panic——生产 MUST
  用 `format`；`-0.0` 字面量变更（`"-0"`→`"-0.0"`）入断言改写清单。
- "行≠数据块"是 `core/src/touchstone.rs` 明文契约：行感知快路径 MUST 带
  stride 断言，违例整文件回退 token 流解析器（永久保留，罕见路径保正确不
  保速度）。
- mmap 边界：空文件 `Mmap::map` 报错→0 字节走空切片路径；解析完立即 drop
  mmap；SIGBUS（解析中被截断）与 NFS 卡顿记已知限制入 lessons-learned。
- MA/DB 语料 `from_polar`（sincos）实测非瓶颈（70M 对串行 41ms/并行 7ms），
  留在 `fill_rows` 内逐行做，行间独立天然确定。
- python 零拷贝借用 MUST 持 `Py<PyBytes>` 引用保生命周期、释放 GIL 后只读
  不可变对象指针——`bytearray`/`memoryview` 一律先拷，杜绝数据竞争窗口。

## 已定裁决

- `parse_body`：输入链塌缩为私有字节引擎，`from_file` mmap 直喂、
  `from_bytes` UTF-8 只校验不转码、`from_text` 薄包装。
- `write_body`：输出链塌缩为私有泛型 sink 引擎，`to_file` 流式直写、
  `to_text`/`to_bytes` Vec sink 薄包装；曾拟公开的 `write_to` 即此私有引擎，
  不公开。
- `mmap`：native `from_file` 用 memmap2；解析完即 drop；空文件走空切片。
- `ryu`：格式化全面替换 std，MUST 用 `format` 非 `format_finite`；接受字面量
  变更并改写硬编码断言。
- `line-aware-parse`：行感知两遍法 + stride 断言，违例回退 token 流解析器。
- `radix-sort-fallback`：乱序回退 = f64 全序 key 并行基数排序 + 原位循环置换。
- `fused-transform`：导出 parameter≠S 时域变换融进格式化 worker，零中间域缓冲。
- `available_parallelism`：线程数纯硬件派生，四平台口径统一，禁固定值；
  8k 频点阈值以下单线程；scope 现开现收无池。
- `TouchstoneError::Io`：新增 IO 错误变体（context + source），修正塞
  `Syntax` 的语义错位。原拟 `#[from] io::Error` 与 context 字段在 thiserror
  下互斥（实证：deriving From requires no fields other than source），
  改显式 `map_err` 构造；context 是出错路径的唯一载体（std `io::Error`
  Display 不含路径，`write_path` 还会改写文件名），不采单字段 `From` 方案。
- `MemoryBudgetExceeded`：新增内存守卫错误变体，报错带精确点数与预算。
  native（python/node/rust）无内存墙，不卡预算——守卫仅 wasm 生效
  （feature `wasm-budget` 门控，browser crate 启用；core/src 禁平台 cfg，
  feature 是唯一区分手段）；native 构建 `S_BODY_BUDGET_BYTES = None`，
  永不触发该变体。
- `handle-close-on-error`：流式写失败 MUST 关闭句柄（RAII Drop），测试矩阵
  加"写失败后立即重写/删除同路径成功"。
- `py.detach`：python `from_text`/`to_text`/`to_bytes` 补释放 GIL；
  `bytes` 零拷贝借用、可变 buffer 拷贝。
- `AsyncTask`：node 四动词 + z/y/g/h getter 全转异步（BREAKING，已授权）。
  实证（napi 3.18.0 探针 + d.ts + 运行时 descriptor）：`#[napi(getter)] async`
  注册为真属性访问器，JS 形态 `await ts.z`（属性访问不变、加 await）；
  `get_s` 零拷贝与琐碎 getter（f/w/unit/z0）保持同步；Buffer 维持拷贝。
- `stream-chunk-load`：浏览器 `fromFile`/`fromUrl` 流式喂块，消费即释放。
- `budget-2.5GiB`：wasm32 s 本体预算常数（config 一处定义），超限报
  `MemoryBudgetExceeded`；wasm64 成熟后调常数。
- `transfer-pool`：浏览器解析 worker 池按行区间 transfer 传段并行，弃
  SharedArrayBuffer（旧稿改判）。
- `toWritable`：浏览器独有真流式导出动词（TS 泵 + core 既有块函数出口），
  `check_verbs.py` 加浏览器独有豁免。
- `write-driver-unify`：单核与多核共用一套写出实现（用户原话"单核的代码要
  跟多个代码一样，就是一个函数参数的事情"）——`render_chunk` 是唯一渲染器、
  `flush_prefix` 是唯一块序落盘状态机，`workers == 1` 只改驱动不改语义；
  MUST NOT 再存在"串行先把整个输出物化再一次性写"的第二套实现（实测它让
  单核导出的额外内存等于整个输出文件大小）。
- `channel-scope-drop`：写出通道 MUST 在 `thread::scope` 体内创建，使写失败的
  `?` 早退先 drop 接收端、再 join worker。实证：通道建在 scope 外时接收端随
  外层帧存活，块数超过 `sync_channel` 深度后 worker 永堵，并行导出遇写失败
  挂死（`pooled_write_reports_a_failing_sink_without_deadlocking` 复现）。
- `budget-guard-call-site`：`check_budget` 收 `Option<u64>`、调用点无条件执行，
  使 native 构建每次解析都踩守卫行；预算语义不变（`None` = 不设上限）——
  feature 门控的 `if let Some` 调用点在 native 覆盖率口径下构造性不可达。
- `round-scope-ci-green`：本轮范围 = 修 CI run #273 的红（用户原话"本轮是要
  修复github action中的错误"）；自适应参数、pass-1 扫描并行化与 1/100 时间
  内存目标移出本轮，由后续 change 承载。
- `mmap-refusal-injection`：映射失败 MUST NOT 退回普通读——快办法实测
  1.34s/私有峰值 1142MiB（整读为 1.42s/2591MiB），退路等于再养一套读实现。
  改把映射步骤抽成调用方供给的参数（私有 `map_file` 收
  `FnOnce(&File) -> io::Result<Mmap>`，`from_file` 降为薄包装），单测注入
  必失败映射器覆盖错误臂：三平台确定性触发（实测该行区段 1/6→6/6）、
  零运行时开销、不开阅卷豁免。实证"系统为什么拒绝映射"（mmap(2) ERRORS
  逐条对到本调用）：真会碰到的只有 ENODEV（`/sys` 文件、目录句柄，本机
  实测复现）与 ENOMEM（超大稀疏文件、内存耗尽，本机实测复现）；EINVAL
  （长度 0/未对齐）由 memmap2 内部处理（unix.rs:150、windows.rs:168），
  EBADF/EACCES 因句柄是自己刚只读打开的不可能；Windows 上无外部触发法
  （NTFS 单文件上限 16TB < 进程地址空间 128TB，可打开的特殊对象大小均报
  0 被 memmap2 短路），故用注入而非造文件。

## 机器化判定

- LL-124：`pnpm test:rs`（载体 `pooled_write_reports_a_failing_sink_without_deadlocking`，旧通道形状下必卡死；识别通道建立位置的静态检查未落，残留面见该条保留判定）
- `chain-failure-must-speak`：CI 链条 MUST NOT 静默退出——`VAR="$(cmd)"` 形式下
  命令零命中即赋值失败，`set -e` 在脚本自己的守卫之前中止，红格只剩"退出码 1、
  零输出"（run #274 browser windows-latest 实测：139 测试全绿仍红）。取值命令
  MUST 加 `|| true` 让既有守卫可达，链入口 MUST 置 `set -Eeuo pipefail` + ERR
  trap 打印失败行号与命令；本机复现不了的 Windows 真因待报出后再定，禁硬猜。
- `gate-failure-must-speak`：任务闸门 MUST NOT 只报退出码——`check_tasks.py` 复跑
  验证命令时把 `capture_output=True` 拿到的输出丢弃、只回传 returncode，红格只剩
  "exit 101" 无位置无原因（本轮实测：浏览器链在闸门序列里退 101，原样复现 4 次
  全绿，30 分钟定不了根因）。非零退出 MUST 打印命令原文与该命令输出尾部，成功
  MUST 保持静默；判定口径（非零即未完成）不变。
