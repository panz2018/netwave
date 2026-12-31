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
  （`Scan` 数行成块 + `MaybeUninit` 并行填充）；"行≠数据块"由扫描器把违例处起
  的字节重写成一表一块吸收（`core/src/touchstone.rs` 的 `Scan::joined`），
  全仓只有一套解析器。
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
  超限报 `MemoryBudgetExceeded`；解析 worker 池按行区间 transfer 传段并行（该池的
  传段方式用 transfer，与 SharedArrayBuffer 无涉——SAB 是活视图里程碑的既定目标）；新增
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
- "行≠数据块"是 `core/src/touchstone.rs` 明文契约：扫描器 MUST 带每行 stride
  token 数断言；违例处起的块 MUST 由扫描器重写成一表一块、仍走同一套并行填充，
  MUST NOT 以"整文件回退另一条解析路径"实现（裁决 `one-parser-every-shape`）。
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
- `line-aware-parse`：行感知两遍法 + stride 断言；「违例回退 token 流解析器」
  的**实现方式**已被 `one-parser-every-shape` 取代（契约不变，仍保正确）。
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
- `transfer-pool-landing`：池的落地形态与逐位等保证——主 worker 的一次全量 pass-1
  扫描就是计划，仅当「无 ragged 改写、选项行已解析、几何已解、预算已过、行数达阈值
  且 workers ≥ 2」才切区间（判定全在 core，TS 只搬运 `navigator.hardwareConcurrency`
  这个数）；临时 worker MUST NOT 自己数行——行首数组与字节段一并 transfer 过去，
  只跑 pass-2 `fill_rows`；数值段按文件序 push 回主 worker 的同一缓冲，收尾与单线程
  共用同一 `assemble`。不可池化即在同一次进程内调用里走单线程路径（字节已在内存，
  不属 `stream-no-restart` 所禁的"回退重读源头"）。逐位等由「pass-1 只跑一次 +
  收尾同一函数」构造保证；验收载体 = `core/tests/touchstone_shapes.rs` 钉桩表在
  workers=4 下与单线程逐字节等（阈值入测试置 0，覆盖全部脏形状）。
- `pool-fanout-shape-directive`：常驻 worker 的固定模板 MUST NOT 出现动词名——是否
  并行由 core 回包的 shape 指令决定（回包带 `scatter` 即派生临时 worker，模板只按
  形状搬运与按序收集），临时 worker 直接复用 `netwave.worker.ts` 自身作脚本（同一
  固定模板，零新协议、零新脚本），任务毕 `terminate()`；Node 侧以 mock worker
  （回环到同一 wasm 实例）驱动并行分支，真浏览器 e2e 用原生 Worker 断言与单 worker
  逐位等且常驻数仍为 1（沿用裁决 `budget-seam-mock-patch` 的 mock/patch 口径）。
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
- `stream-no-restart`：流式解析 MUST NOT 回退、MUST NOT 重读源头（用户原话"不会退，
  不重试，不违例，增加流式算法的健壮性，可以处理这种脏数据，还有其他所有情况，
  保证没有任何问题"）。实现取向 = **延迟窗口**而非第二套驱动：扫描器只返回
  它「不能替未来回答」的首行偏移——编码仍未判定且非注释行含非 ASCII、选项行未读到
  却已出现数据行、端口数未解析——驱动从该点起把字节 `parked`，EOF 用最终编码把这批
  字节跑**同一套**两遍法；注释原始字节照旧带走、`finish` 才渲染。UTF-8 增量校验与
  编码判定延到收尾，使猜测链"末尾一个非法字节即整篇按 latin-1 渲染"的逐位语义不变；
  预算越界后停止填数但续扫到篇末，`MemoryBudgetExceeded.points` 仍报真实总点数。

- `one-parser-every-shape`：全仓 MUST 只有一套解析器——整篇与流式共用 `Scan`
  （数行成块）+ `fill_rows`（并行取值），token 流解析器与「快路违例回退慢路」
  **整体删除**；慢路独占的形状（一行多块、一块跨行跨注释、latin-1 空白分隔、
  残缺尾块）全部吸收进快路，行为含报错文本 MUST 逐条与已发布版本相同
  （用户原话"要降低代码量、计算时间、内存，而且不能减少任何功能，不能降低兼容度
  和适应性，要提高代码的健壮度，要能处理所有的异常，不能缺失功能！"）。
  验收载体 = `core/tests/touchstone_shapes.rs`（形状钉桩表 × 7 种喂法）与
  `core/tests/touchstone_stream.rs`（全 chunk 边界 × 三编码等价扫描）。
  实测：`parse_whole_1p_200k` 3.96→**3.40 ms**（同窗交替测 HEAD）、
  `parse_streamed_1p_200k` 6.94→**4.61 ms**、出厂 wasm 非 ASCII 注释文档
  `fromStream`/`fromBytes` 1.58→**1.07**。
- `bench-ceiling-only-tightens`：性能基准的墙钟阈值 MUST NOT 删除、MUST NOT 放宽，
  只许下调（用户原话"需要把运算时间降到最低，找出根本原因，然后降低计算时间和计算
  内存，不能删除或者增加计算时间的阈值，甚至需要把这个阈值降低"）。runner 慢不是
  放宽阈值的理由：先量出 z() 一次调用的耗时构成（core 计算 / 结果拷贝 / worker 传输
  三段）与峰值内存，按根因把时间与内存都降下来，再按新的实测基线**下调**阈值；
  统计口径改用同批多次调用的**最小值**（受负载干扰的是尾部不是最小值，此改动只换
  统计量、不放宽任何上限）。

- `compress-keeps-every-behavior`：压缩代码量 MUST NOT 以减少功能或改变行为契约为
  代价（用户原话"不能减少功能！"）。三块守门代码——`parked` 尾巴留存、编码猜测
  延迟、增量解析本体——MUST NOT 以"行数太多"为由删除，只许做行为等价的复用与去重。
  互斥性实证：语料 `UNICODE_WS_ROW_FORCED_LATIN1` 中 U+1680 在 UTF-8 渲染下是空白、
  篇末 `0xFF` 又逼整篇走 latin-1，而该判定只有 EOF 能做 → 「逐位等 + 单趟 +
  O(1) 内存」在该形状上互斥，删任一条即改行为。可减的部分已减：整篇路径的编码
  判定只作用一处（`ByteSource::join_comments`），故注释里的非 ASCII 已不再触发
  留存（快路闸门放宽，该形状出厂比值现值 **1.07**）。

- `doc-budget-one-for-one`：常驻治理文档的字数**只降不增**——新增规则 MUST 在同一
  change 内删除等量字的过时/重复/多余文字（用户原话"如果要添加就必须删除同等字数的
  文字，比如重复的、多余的、过时的等情况的内容"）。第三方校验器的
  `MAX_REQUIREMENT_TEXT_LENGTH = 500` 不是本仓要求，MUST NOT 为此新增条文（只降不增
  已由「元规则 最小规则原则」承载，重复即违规），只压缩超长正文本身；
  `openspec/changes/**` 过程文档不设字数闸（现闸门口径），但每轮 MUST 删掉被新结论
  取代的旧事实，不留陈旧。载体：`scripts/check_doc_budget.py` 与本 change 9.7 的
  模拟归档净增核算（实测行 +0、字符 −46）。

- `budget-seam-mock-patch`：6.4 的「小预算触发」用 **mock 与 patch 模拟**（用户原话
  "使用mock和patch进行模拟"）——MUST NOT 为测试新增用户可见 API，也 MUST NOT 造第二套
  wasm 构建；预算值经既有内部通路注入或改写后，触发与报错点数仍由真实 `check_budget`
  判定（core 侧 `check_budget` 已收 `Option<u64>`，私有函数直测；浏览器侧预算值不写死
  在编译期常量上）。载体任务 = 6.4。

- `oracle-corpus-clean-only`：`oracle/samples/` 只放四端对拍与 golden 判卷所用的
  **干净语料**；脏形状（CRLF、隔行注释、tab、MA/DB 渲染、行序乱）属单元测试内容，
  MUST 以 inline fixture 落在各端自己的测试套件里（用户原话"这一堆新增的文件明显是
  属于单元测试的内容的，为啥要放到四端比较的位置，移回各自的单元测试去"）。四个 dump
  脚本与 `compare_cross.py` 的语料清单 MUST 显式列举、MUST NOT 用目录 glob——落进
  该目录的任何文件都会静默改变闸门所判的内容。载体任务 = 7.2。

- `core-pub-is-binding-plumbing`：用户可见面只有三份构建产物（python `.pyi`、node
  d.mts、浏览器 `index.browser.d.mts`），由 `scripts/check_verbs.py` 在
  `pnpm test:cross` 里判等；core 与四端 crate 全 `publish = false`、node/browser
  package `private: true`，所以 core 的 Rust `pub`（本轮 `TouchstoneStreamParser`
  与 6.3 的 `to_chunks`/`TouchstoneChunks`）是 crate 间管道——Rust 无「跨 crate 但
  对外隐藏」的可见性，绑定层要消费就必须 `pub`。裁决 `write_body`「渲染引擎不公开」
  仍然成立：`write_body`/`chunk_rows`/`render_chunk` 保持私有，公开的只是游标外壳。
  推论两条：MUST NOT 把「看见 `pub`」当作公开 API 变更来打回；MUST NOT 以「只是
  管道」为由绕开铁律十二。载体任务 = 7.1。

- `slow-path-counters-retired`：删慢路必然使双路径计数器 `parse_path_counters`
  （core pub fn，HEAD 内仅被旧双路径测试引用、四端零引用）失去意义，随裁决
  `one-parser-every-shape` 一并删除；它不在任何用户可见产物里，故不占 BREAKING
  位、无需 spec delta，去向记在 commit message。载体任务 = 8.3。

## 收尾追加裁决（2026-12-30 拷问轮，载体任务见本 change tasks.md「收尾拍板批次」）

- `plan-notes-single-file`：Plan/ 的收尾笔记归并为单一文件
  `Plan/待拍板与缓办清单.md`，本 change 不执行的缓办项、下一 change 的任务与流程
  改进任务一律写入该文件，不再新开 Plan md；过期交接笔记删除。
- `live-view-is-goal`：浏览器活视图与 SharedArrayBuffer 是**既定目标**，未实现不等于
  被禁止；delta 铁律八里 `MUST NOT 采用 SharedArrayBuffer` 的禁令本轮已撤销，铁律八对
  SAB 不再表态；把目标写进法律的措辞（三段式复刻铁律四 golden）留待后续，方案与真冲突
  点（「每份数据只有唯一所有者」与共享互斥，「不持有副本」不冲突）记在
  `Plan/待拍板与缓办清单.md`。`Plan/总体计划.md` 与
  `Plan/接口统一设计与浏览器性能.md` 的 COOP/COEP「可选增强」表述仍有效、不改。
- `perf-memory-ratchet`：性能与内存的验收口径 = **CI 记录一个计算时间数值与一个内存
  数值，只降不增**（与治理文本行数棘轮同机制），不设人工容差、不做同会话 A/B；本地
  criterion 闸门就此正式降级为参考。
- `dep-hygiene-stale-pkgs`：选第三方运行时依赖前 MUST 查其末次提交日期与维护状态，
  已点名否决的停更包不得在后续 change 里被重新提出；该判据待落 lessons-learned 账本。
- `ask-after-research`：MUST NOT 未研究即提问——遇不确定先研究背景与牵连后果，列出
  全部可选方案的优缺点与取舍，再用大白话提问，复杂决策树直接用 grill-me。
- `subagent-task-execution-study`：研究「由 subagent 串行执行 tasks.md 任务、主 agent
  只做统筹与验收」的可行性，使每个智能体的上下文保持在健康水位。
- `core-tests-split`：`core/src` 的内联测试迁到 `core/tests/`，源代码与测试分离；
  迁移 MUST NOT 为测试扩张公开 API。
- `api-surface-audit`：本 change 新增的动词、类型与内部状态逐项审查能否删除或合并，
  判据是「接口能力不变、计算时间不变、内存量不变」；包从未发布（三端 0.0.1、无 tag、
  无 CHANGELOG），故本 change 新增的名字不受既有接口保护。
- `code-slim-no-perf-cost`：源代码需精简优化，但 MUST NOT 以牺牲计算时间与内存量为
  代价，亦 MUST NOT 为精简扩张公开面；注释预算由新增代码行或压缩本 change 自己的
  注释付账，不删既有注释、不改门禁判据。
- `thin-shell-sink-to-core`：浏览器壳解码 core 私有 spec 字节并自行校验段覆盖的行数
  核对，下沉回 core（core 私有字段记住应有行数，复用 `DimensionMismatch`），壳内
  不留该逻辑，不新增公开接口。
- `dead-type-and-false-comments`：删除无人生产的死类型 `NetwaveBuffer` 与两处宣称
  frequency 已搭便车的伪注释；频率轴搭 `data()` 便车的**实现**另立 change，主 spec
  那条要求不动。
- `browser-export-compared-by-tol`：四端对拍里浏览器的导出渲染按 manifest `core_tol`
  数值化比较、其余三端仍逐字节等；DB 换算跨端逐位等留作后续任务。
- `local-bench-gate-advisory`：本地 criterion 闸门只作参考（本机热态支配测量），
  「上限只降不升」由 e2e 墙钟钉桩承重；重钉上限须先有可控测量环境。
- `test-lock-race-fix`：给 `browser/src/resources.rs` 那个未取测试锁的用例补锁，
  根治 `live_count` 竞态（HEAD 即有，非本 change 引入）。
- `gate-exemption-self-test`：给浏览器动词豁免清单补自测（浏览器集合 = 规范集 ∪
  清单，多一少一即红）；壳内非数字参数静默兜底 0 改为直接报错。
- `pool-threshold-1m`：`POOL_MIN_ROWS` 抬到 1_048_576，阈值保持编译期常数不为测试
  扩公开面；上线前须真 Chromium 尺寸扫描复测，若 spawn 成本远高于 Node 实测则把
  该池判为「暂不上线」。
- `pool-decision-deferred`：真 Chromium 尺寸扫描已做完（盈亏点 ≈45 万行 w4 / ≈80 万行
  w18，触发区间 −12%～−35%，峰值内存 +30%，spawn 86× 于 Node，数据与三条路线的取舍表
  在 `Plan/待拍板与缓办清单.md`「解析池的真 Chromium 尺寸扫描」一节）。因「盈亏点」判据
  与本条 `pool-threshold-1m` 的 spawn 判据互斥，删/留本轮不判：池代码原样留在工作树，
  其附属必修项（`fromBytes` pass-1 双跑、`thin-shell-sink-to-core`、glue 非数字参数报错、
  `Planned.document` 整篇留存）与「冷路径重复」中由第二条解析路径造成的那部分一并留后
  处理。载体任务 = 10.2。
- `comment-gate-widening`：注释闸门放宽到能拦本仓实际发生过的两类违规——中文考古
  叙述词与反引号连字符代号（排除出现在代码/路径中的真标识符）；英文 `used to`/
  `retired` 不纳入（实测 16 红 15 误报）。
- `npm-global-deferred`：机器级全局 npm 的升级本轮不处理，8.7 保持未打勾。
  2026-12-31 复批：该缓办是**当轮**限定、不是永久禁令——收尾体检报出 npm 已是最新
  （无落后项可升），缓办对象消失，8.7 随之打勾。

## 机器化判定

- LL-124：`pnpm test:rs`（载体 `pooled_write_reports_a_failing_sink_without_deadlocking`，旧通道形状下必卡死；识别通道建立位
- LL-014：`pnpm test:rs`（载体 `core/scripts/test.sh` 看门狗的 `--features pyo3/extension-module`——按发布形状建绑定就不向宿主索要可链接 libpython）置的静态检查未落，残留面见该条保留判定）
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
- `pyo3-link-shape`：全仓构建 MUST 按**发布的链接形状**建绑定——maturin 产出的
  `python/netwave/_netwave.abi3.so` 不链 libpython，只有 pyo3 默认 auto 形状才链
  `-lpythonX.Y`，于是 `cargo build --workspace --all-targets` 凭空要求"某个解释器有可链接的
  libpython"。本轮实测：CI 因 runner 镜像自带 `python3-dev` 一直绿，红只发生在缺 dev 包的
  机器上——所以"三件套 export + 环境守卫"是把本机特征当项目前提，那版守卫整套删除。看门狗
  遂带 `--features pyo3/extension-module`（实测裸 shell 零 export 全仓绿、五个 crate 全编到、
  产物不链 libpython），`core/scripts/test.sh` 位置不动（已定裁决 `看门狗留守` 仍成立）。
  该形状带出一个平台尾差（CI run 52899487559 的 `rust (darwin-arm64)`）：macOS 上
  extension-module 让 cdylib 不链 libpython，裸 `cargo build` 当场 Undefined symbols，而
  maturin 自己补 `-undefined dynamic_lookup`（`python/.venv/bin/maturin` 内含
  `link-arg=-undefined`/`dynamic_lookup`），cargo 不补——maturin 格一直绿、看门狗独红即此。
  正解取上游函数：`python/build.rs` 调 `pyo3_build_config::add_extension_module_link_args()`
  （`pyo3-build-config-0.30.1/src/lib.rs:54,355` 写明"should be called from a build script"），
  本机实测该调用在 `TARGET=aarch64-apple-darwin` 下吐两行 cdylib link arg、在
  `x86_64-unknown-linux-gnu` 与 `x86_64-pc-windows-msvc` 下 no-op，故只有 darwin 格受影响。
  两条已实测否决的路：`.cargo/config.toml` 设 `VIRTUAL_ENV`——venv 缺失时 pyo3 只拼路径不
  回退（`impl_.rs:2600-2612`），CI rust job 无 venv 必红；把 extension-module 设为默认
  feature——`stub_gen` 这个 bin 立刻链不上（undefined reference to PyDict_SetItem）。
  `.vscode/settings.json` 的三件套注入写死机器专属路径，删除；`python/README.md`
  只留 `uv sync` 一句 setup，不再要求任何 export。
- `ma-pin-host-libm`：MA/DB 的解析值是**算出来的**——core 走
  `num_complex::Complex64::from_polar`，其实现是 `r*theta.cos()`/`r*theta.sin()`
  （`num-complex-0.4.6/src/lib.rs:234`），落到宿主 libm。本轮实测：glibc 与 wasm（纯
  Rust libm）此处逐 bit 一致，Windows CRT 的 `cos`/`sin` 给另一侧末位、差 1 ULP，于是
  `rust (windows-x64)` 连红五轮（CI run 52889672072）。裁决：pin 表分两档——精确常量
  仍逐 bit `{:?}` 钉死（LL-042），经 libm 的行移入 `pins::LIBM_SHAPES` 按 15 位有效
  数字（`{:.14e}`）评：吸收宿主 libm 的 1 ULP，真改公式（0.495）仍红。否决"加 `libm`
  依赖强制四端逐 bit 一致"：为一家 CRT 引新依赖，且会让本机值也可能挪位。
