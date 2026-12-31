# Design

## 背景与实测基础

十三轮研究（`Plan/性能研究十三轮交接.md`）在 1.29GiB s4p（4.4M 点）、18 核
aarch64 上实测：整链 9.70s→0.49s（19.8×）、私有内存 4.1×、逐位等。本 change
把实测锁定的方案落进生产。原型仓：`/tmp/nw-perf4`（管线/融合链）、
`/tmp/nw-sort`（radix+置换）、`/tmp/nw-gil`、`/tmp/nw-node`、`/tmp/nw-wasm`。

## 核心结构：两条链各塌缩为一个私有引擎

```text
输入（公开名不变）                     输出（公开名不变）
from_text ── as_bytes ──┐            to_text ── Vec sink + 移动转 String
from_bytes ─ 校验不转码 ─┤→ parse_body   to_bytes ─ Vec sink
from_file ── mmap 直喂 ─┘   (私有)      to_file ── BufWriter<File> sink（流式）
                                          ↑ write_body<W: io::Write> (私有)
```

### parse_body（`pub(crate)`，字节层）

- pass-1 `Scan::lines`：memchr 逐行分类 `!`/`#`/数据行，借用不拷贝；每行做
  **stride token 数断言**，相符即记下行首偏移，违例（一行多块、一块跨行跨注释）
  从该处起把字节重写成一表一块进 `Scan::joined`，pass-2 因此只有一条取值路径
  （裁决 `one-parser-every-shape`，"行是排版单位非语义单位"契约不破）。
- pass-2 `fill_rows`：`MaybeUninit` 缓冲上并行填充（`std::thread::scope`，
  行数 ≥ 8k 频点才开线程），追加写入调用方 buffer。MA/DB `from_polar`、v1.x
  2-port N 交换、单位换算落 Hz 都在此。
- 有序快路径：段内升序 + 段边界对 + 合并后一次并行 `windows(2)` 扫描
  （兼查重复频率，`DuplicateFrequency{f}` 语义不变）。
- 乱序回退：f64→u64 全序 key（负数取反/正数置符号位，与 `total_cmp` 可证明
  同序，含 NaN/负零）→ 4×16-bit LSD 并行基数排序（稳定，per-thread 直方图 +
  digit-major 散写）→ 原位循环置换（每点一个块在栈上暂存）。实测 589ms/40MB
  vs 现状 815ms/1.17GB。
- `from_file`：`memmap2::Mmap`（native feature 门控）直喂；空文件走空切片
  （报 `MissingOptionLine`）；解析完立即 drop mmap（f/s 已是 owned，Windows
  句柄不滞留）。SIGBUS/NFS 已知限制入 lessons-learned。
- `from_bytes`：UTF-8 = `std::str::from_utf8` 只校验不转码（数据行 ASCII，
  字节层解析与解码后解析逐位同）；latin-1 = 免校验；注释按需解码，编码契约
  （猜测链/显式指令）逐字不变。

### 增量单遍入口（`stream-no-restart`，6.1 的地基）

浏览器 `fromFile`/`fromUrl` 逐块喂字节，源头不可重读，故解析器本身 MUST 吃下
全部形状（含脏数据），MUST NOT 回退重算。与 `parse_body` 跑**同一套**原语
（`Scan::lines` + `fill_rows`），只换驱动：扫描器返回它「不能替未来回答」的首行
偏移，驱动从该点起把字节留存（`parked`），EOF 用最终编码把这批字节再跑同一套
两遍法——不存在第二套解析器（裁决 `one-parser-every-shape`）。

- 残行留存待补：只在 `\n` 处切（0x0A 不会出现在 UTF-8 多字节序列内，故按行
  解码与整篇解码逐位同），窗口 = 一次 `feed` 的字节 + 最长残行。
- 留存只在答案未定时发生：编码仍未判定且非注释行含非 ASCII、选项行未读到却
  已出现数据行、端口数未解析。数据行本身（含一行多块、跨行块）不留存——扫描器
  当场重写成一表一块。
- 编码猜测链不靠整篇校验：UTF-8 **增量**校验，注释按行留存原始字节（上限于
  注释总字节，数据行纯 ASCII 与编码无关），判定延到 `finish` 渲染——"末尾一个
  非法字节即整篇按 latin-1 渲染注释"的语义不变。BOM 只看头 3 字节。
- 结构性错误（缺选项行 / 端口数 / `StrideDivisibility{len}`）延到收尾，数据
  token 错误按文档序先行；残缺尾块里的坏 token 由 `Scan::tail_bad_token` 补报，
  否则它不进任何行、会被 `StrideDivisibility` 吃掉（钉桩形状
  `"raw 0xA0 separator then an invalid byte"`）。
- 预算：无 pass-1 预行数，改每落一个块查一次；越界后停止填数但续扫到篇末，
  `points` 仍报真实总点数。副作用（明示）：wasm 构建里"脏文件 + 超预算"在旧的
  token 路径下完全不设防，改造后会被拦下——这是 6.4 要的口径，native 预算为
  `None` 不受影响。

### write_body（`pub(crate) fn<W: io::Write>`）

- 窃取循环：`AtomicUsize` 行块（32768 行）+ `sync_channel(8)` 背压 +
  `BTreeMap` 乱序重排 → sink。线程数 `available_parallelism()`，
  <8k 频点单线程直写。
- 格式化 MUST 用 `ryu::Buffer::format`（非 `format_finite`——后者遇 inf/NaN
  panic；前者输出与 std `format!` 逐字符同，实测）。字面量变更（`1`→`1.0`、
  `-0`→`-0.0`、大写 `E`）入硬编码断言改写清单（约 8 处）。
- `parameter`≠S：域变换融进 worker（栈上逐点变换后直接 ryu），中间域缓冲
  全程不存在。`z()/y()/g()/h()/data()` 公开语义不变（显式物化）。
- `to_file`：`File::create` + `BufWriter` → File sink。失败经 RAII Drop 关
  句柄（可立即重写/删除同路径）；半截文件语义 = 接受（已定裁决）。
- 编码：数据行 ryu 纯 ASCII，UTF-8/latin-1 字节相同，热路径零转码；仅头部
  注释逐字符编码（`CharNotLatin1` 在写第一字节前即可失败）。

### 错误变体（公开枚举，BREAKING 已授权）

- `TouchstoneError::Io { context, source }`（显式 `map_err` 构造，thiserror
  `#[from]` 与 context 互斥）：
  `to_file`/`from_file` 的 IO 错误不再塞 `Syntax{token}`。
- `TouchstoneError::MemoryBudgetExceeded { points, budget_bytes }`：守卫触发。
- 守卫精确制：检查点 = pass-1 行数在分配 s 前（native 构建预算为 None、
  守卫不触发——native 无内存墙，已定裁决）；浏览器 = 逐块累计行数
  超预算即中止（`File.size` 仅用于明显荒谬文件的秒拒，非契约）。

## 绑定层

- **python**：`from_text`/`to_text`/`to_bytes` 补 `py.detach`。`from_bytes`
  对不可变 `bytes` 持 `Py<PyBytes>` 引用零拷贝借用（释放 GIL 后只读不可变
  对象指针）；`bytearray`/`memoryview` 维持拷贝——释放 GIL 期间他线程可写
  可变 buffer，借用即静默错数之门。
- **node**：`fromText`/`fromBytes`/`toText`/`toBytes` + `z`/`y`/`g`/`h`
  getter 全转 AsyncTask（**BREAKING**：JS 返回 Promise）。Buffer 维持拷贝
  （不 transfer，避免用户 Buffer 被 detach）。
- **browser**：
  - `fromFile`/`fromUrl` 流式喂块：TS 只把 `File.stream()`/fetch 响应体作为
    `ReadableStream` transfer 进 worker，wasm 侧按固定窗口（`subarray` 视图 +
    一份复用缓冲）切片喂增量入口——行边界与残行由 core 解析器自己处理，浏览器
    层不数行；消费即释放，峰值 = s 本体 + 一个窗口（Node/Chromium 会把整个
    `File` 当一个块给出，故必须切片才守此界）。窗口内全是完整行时，增量入口把
    它交给整篇路径同一套 `Scan` + 填充（不写第二份填充器），故流式与整块的
    每行成本同级：实测出厂 wasm 上 `fromStream` / `fromBytes` = **1.07**
    （ASCII 对照文档 10.89 ms / 11.65 ms）。留存的唯一例外：编码**仍可两种读法**
    且首个含非 ASCII 的**数据/选项行**出现时，该处到篇末的字节 MUST 留存至
    `finish`（判定只有 EOF 能做）；篇中已出现非法字节即已判 latin-1，不留存
    （实测 raw 0xA0 分隔文档不再整篇留存）。注释行的非 ASCII 字节本就按原样
    留存、`finish` 才渲染，与 token 切分无关，故不触发留存（中文注释文件因此
    走快路：实测该形状 `fromStream` / `fromBytes` 由 1.58 → 1.16 → **1.07**）。
  - 解析 worker 池（裁决 `transfer-pool-landing`）：主 worker 一次全量 pass-1
    扫描即"计划"，按行首把字节切成区间，字节段与相对行首数组 transfer 给临时
    worker（各持独立 wasm 实例，只跑 pass-2 取值），数值段 transfer 回主 worker
    按序 push 进同一缓冲，收尾走与单线程同一条 `assemble`；
    `navigator.hardwareConcurrency` 派生数量（TS 只搬运该数，判定在 core）；
    wasm 内 `available_parallelism()`=1 自动门控 core 内部并行（同一份 core
    代码）。逐位等由构造保证：行边界、脏形状改写、编码判定、注释与选项行全部
    在主 worker 一次定死，worker 只按给定行首取值。
  - `toWritable(writable, parameter, format, encoding?)`：core 侧把 `write_body`
    的窃取循环体塌缩成**唯一的顺序块游标**，一次性导出（`to_text`/`to_bytes`/
    `to_file` 的单线程分支）与浏览器增量导出消费同一游标——两条出口因此不可能
    漂移，也不存在第二份写引擎。TS 泵循环逐块 `writer.write()`；`toFile` 全量
    语义不变。进度回调只住 TS glue（可选 `onProgress`，core 签名不碰）。
    泵的形状由本机实测锁定（Node 24 与 Chromium 双跑）：`close()` 后
    `releaseLock()` 合法、写失败后 `abort(err)` resolve，故泵不 `releaseLock`、
    失败时 await `abort(err)` 再原样上抛。
  - 预算：wasm32 s 本体 ≤ 2.5GiB config 常数；wasm64（Chrome 133/FF 134/
    Safari 27.3 已支持，rust Tier 3 + wasm-bindgen 未支持）成熟后调常数。

## 偏离论证（铁律十：更强收获）

node `z/y/g/h` getter 与四动词转 Promise：scikit-rf 同名概念是同步的，本仓
node 端偏离为 Promise。更强收获：① 同步大解析冻结事件循环（实测 ticks=0），
Promise 化后宿主事件循环全程存活，JS 应用总墙钟时间更短；② AsyncTask 是
napi 官方重活出口，与既有 `fromFile`/`toFile` 形状一致（内部一致性）。
python 端不受影响（GIL detach 已覆盖，无事件循环）。

## 铁律十一自证

TS 泵/worker 池调度属 worker 协议层（消息搬运与背压），无数值计算、无状态
存储、无业务逻辑——与既有 `fromFile` 的 arrayBuffer+transfer glue 同类；
块函数本体在 core。python/node 改动全为 GIL/AsyncTask 搬运，零壳逻辑。

## 回滚

各端独立可回滚：core 引擎由私有函数承载，公开动词是薄包装，revert 即回
现状；闸门豁免（check_verbs）与错误变体随 revert 一并退役。

## 账本一换一（LL→去向映射，判据证据）

新增 LL-124 的净增预算按「同 change 内退役/收缩」付账（不留常驻副本）：

- **LL-020 退役**（判据 2 已门禁化）：`#[coverage(off)]` 由编译器拦——受控样例跑
  `rustc +1.100 --edition 2021` 报 E0658（the coverage attribute is an
  experimental feature），退出码 1；条目自陈 `cargo build` 即红。正文与 INDEX
  行删除，`ci.md` 的"即 LL-020"指针同批删（除该指针外全仓零入链，`check_ll_refs`
  口径下归档区不计）。
- **LL-005 收缩**（13 行 → 8 行）：删事故叙述与"闸门还没建
  `check_artifact_commands.py`"的过时陈述。文档侧去向 `scripts/check_commands.py`
  （`check:meta` 内，CI lint 格必跑），红保护单测 `test_fake_script_is_red`、
  `test_dash_c_fake_script_is_red`、`test_recursive_flag_fake_script_is_red`、
  `test_dash_c_missing_package_is_red`；保留判定写明闸门扫不到对话命令与参数语义。
- **LL-124 新增**（`core.md` + `INDEX.md`）：本轮并行写出死锁修复的复发检测；
  带保留判定（单测只钉本仓这一处调用点，无静态检查可识别通道建立位置）。
- **顺手修两处过时**（不计入退役，属正文纠错）：LL-076 的"复发检测"与"保留判定"
  曾把同一句 `skip =` 变体清单抄两遍（删重复），且其单测指针
  `scripts/tests/test_repository.py` 在 `e247cf1`（tests 按域镜像）后已迁至
  `scripts/tests/versions/lib/test_repository.py`，指针同步改到现存路径。
- **LL-115 否决退役**（判据不成立，记此防复发）：该条自带保留判定——pre-commit 钩子
  可被 `-n` 绕过，新机器 `hooksPath` 未装的首次核对仍靠 review；本轮确有一笔提交在
  `pnpm check` 红时进去，残留风险为真，不得判为"已门禁化"。钩子本身有效（受控死链下
  `git hook run pre-commit` 退出码 1）。
