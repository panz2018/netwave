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

- `scan_header`：行感知扫 `!`/`#` 头，借用不拷贝。
- pass-1 `count_rows`：memchr SIMD 数 `\n`，行首字节快车道跳过 `!`/`#`/空行。
- pass-2 `fill_rows`：`MaybeUninit` 缓冲上并行填充（`std::thread::scope`，
  行数 ≥ 8k 频点才开线程）；行感知 + **每行 stride token 数断言**，任一违例
  （跨行数据块——`core/src/touchstone.rs` 明文契约"行是排版单位非语义单位"）
  → 整文件回退 token 流解析器（现状解析器保留为私有函数，罕见路径保正确不
  保速度）。MA/DB `from_polar`、v1.x 2-port N 交换、单位换算落 Hz 都在此。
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
  - `fromFile`/`fromUrl` 流式喂块：`File.stream()`/fetch 响应逐块进 wasm，
    每满行边界 count+fill、消费即释放；峰值 = s 本体 + 块窗口。
  - 解析 worker 池：主 worker 按行边界切区间，字节段 transfer 给临时
    worker（各持独立 wasm 实例），数值段 transfer 回主 worker 拼接；
    `navigator.hardwareConcurrency` 派生数量；wasm 内 `available_parallelism()`
    =1 自动门控 core 内部并行（同一份 core 代码）。
  - `toWritable(writable, parameter, format, encoding?)`：TS 泵循环调 core
    既有块函数（`write_body` 窃取循环体的 wasm 出口，`pub(crate)`→wasm
    export）逐块 `writer.write()`；`toFile` 全量语义不变。进度回调只住 TS
    glue（可选 `onProgress`，core 签名不碰）。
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
