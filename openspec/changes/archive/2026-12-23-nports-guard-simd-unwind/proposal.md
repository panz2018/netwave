# Proposal

## Why

实测抓到三类缺陷：`.s4294967296p` 这类文件名让 `2×nports²` 整数溢出后触发超大内存分配，把进程直接撑爆（浏览器里等于整个标签页崩溃）；`.s0p` 与显式传 `Some(0)` 造出 0 端口的伪合法对象；wasm 默认 `panic=abort` 让任何一处 panic 杀死常驻 worker。同时 wasm 产物未开 SIMD，复数密集路径白白慢 1.2–1.4 倍。四项都是小改动，共同主题是"worker 存活 + 性能底线"。

## What Changes

- `nports` 防线改为**数据背书规则**，不设人为值上限：`nports ≥ 1` 三入口全拦（文件名、显式传参、静态动词）；`2×nports²` 一律 checked 算术（溢出报错带数字）；有数据时靠既有 stride 整除检查天然自限（1GB 文件自动上限约 7000 端口，任意合法大端口数文件全放行）。
- `nports=0` 从"成功造对象"变报错；`.s0p` 从 `NportsNoMatch` 改报新变体 `NportsInvalid`（带文件名与读到的值）。只有选项行、无数据行的文件**继续接受**（与 scikit-rf 可观察行为一致——z0 标量存储后空文件不再触发大分配，无需拒绝）。
- **BREAKING**：`z0` 存储二态化——`Scalar(f64)`（v1.0 单一 R）或 `Ports(Vec<f64>)`（v1.1 每端口且值不全同），删除读入时的 `vec![r0; nports]` 广播；`z0()` 返回类型 `&[f64]` 改 `Cow<[f64]>`（绑定层零改动）。`version: String` 字段删除，由 z0 变体推导（`Scalar→"1.0"`、`Ports→"1.1"`）。
- **BREAKING**：删除"写回逐字符还原"契约——v1.1 文件选项行 R 全同（如 `R 50 50`）读入即折叠为 `Scalar`，version 记 "1.0"，写回 `R 50`（语义等价，数值不变）。`from_text` 与 `from_data` 的 version 规则统一为按值折叠。
- 新增 `set_z0`（整组替换，长度 ∈ {1, nports}，拒 NaN/Inf，自动折叠）与 `set_port_z0`（单端口便捷，越界报 `PortIndexOutOfRange`）；version 随 z0 内容自动双向翻转。下标形状 `ts.z0[1]=25` 否决（browser 跨 worker 边界物理不可行）。
- node 绑定 `nports_from_filename` 的 `as u32` 截断改 `try_from`（超界报错，不再静默截断成 0）。
- wasm 构建开 SIMD128（`browser/package.json` build 行显式加 `-Ctarget-feature=+simd128`）；新增 `browser/scripts/check_simd.sh` 产物探针，挂进 `test.sh` 与 CI。
- browser 句柄注册表改 **take-out**：资源调用前先从表取出、锁释放后再调用，panic 只丢该句柄（表与其余句柄继续服务）。原 `panic="unwind"`+`catch_unwind` 设计经实测证伪（wasm32 stable 不可 catch，见 design.md 实测记录）。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无。`openspec/specs/` 下无 touchstone API 行为 spec，行为契约的唯一载体是测试；本次不新增 spec 级 Requirement，`.openspec.yaml` 设 `skip_specs: true`。

## Impact

- `core/src/touchstone.rs`：`nports_from_filename` 加 `≥1` 检查与新错误变体；`from_text` 加 `nports≥1`；6 处 `2×nports²` 收敛为共享 checked stride helper（含 `to_text` 写路径）；`z0` 字段二态化 + `version` 字段删除 + 单一私有构造函数保证折叠不变式；新增 `set_z0`/`set_port_z0`。
- `node/src/lib.rs`：`nports_from_filename` 的 `as u32` 改 `try_from`；三绑定（python/node/browser glue）各加 `set_z0`/`set_port_z0`，`scripts/check_verbs.py` 动词名单同步。
- `browser/package.json` build 行、`browser/scripts/test.sh`、`.github/workflows/ci.yml`：SIMD flag 与探针。
- `browser/src/resources.rs`：注册表持锁调用改 take-out（`take`/`put`）；`frequency_glue.rs`/`touchstone_glue.rs` 两处"锁不可重入"注释同步改写；browser crate native 测试接入 `scripts/run/test_rs.sh`。
- 测试：core 边界三元组全覆盖 + python/node/browser 各一条错误传播测试 + native 注册表存活测试（panic 资源句柄作废、表与其余句柄可用）+ `z()` SIMD 前后基准 + z0 折叠/setter 四端测试；两条旧契约锁定测试原地改写改名。
- 不引入新依赖。公开 API 变更：`z0()` 返回类型、新增两 setter、version 语义按值统一——core 未发 1.0，无外部用户。

受影响的铁律：铁律八（常驻 worker 数据权威与单点所有权——take-out 保 worker 存活）、铁律二（TDD——每个数值任务先立失败测试）、铁律十三（else 只做错误兜底——`NportsInvalid`/`NportsTooLarge` 防御性错误臂各带直接测试）。

## Non-goals

- 不做 proptest 随机字节不 panic 防线（属"理论防 bug"体系，另开 change）。
- 不做 SAB、worker 池、wasm64/memory64 或活视图（属并行架构 change）。
- 不改 `nports` 的公开 API 签名，只改错误语义。
- 不设任何 nports 值上限（999 类魔法数字已否决）。
- 本次规划不修改项目代码或主 spec。

## Prior art

- MDN `WebAssembly` SIMD / Baseline：wasm SIMD128 已进 Baseline，Chrome 91+ / Firefox 89+ / Safari 16.4+。
- wasm32-unknown-unknown stable 下 panic 不可 catch（实测证伪，证据全录 design.md 实测记录：stable rustc 只发 legacy EH、现代 Chromium 已移除支持、预编译 std 仅 abort 线）；std wasm mutex（`sys/sync/mutex/no_threads.rs`）trap 时锁不释放；take-out 方案探针实证 trap 后同实例继续服务。
- 同生态：scikit-rf / SignalIntegrity 的 Touchstone 解析器均不设端口上限，靠数据形状自限——与本仓数据背书规则一致。
- scikit-rf 显式接受无数据行文件（`skrf/io/touchstone.py` `load_file`：`if not len(self.f): self.s = np.empty((0, rank, rank)); return`）；其空文件零内存因 `np.empty` 0 元素 + z0 `broadcast_to` 视图——本仓 z0 标量存储达到同等效果。
- SignalIntegrity `.s0p` 实测路径：`SParameterFile.py:217` `reshape((-1, 0, 0, 2))` 抛 `ValueError`——0 端口在参考实现中并非受支持特性（numpy 语义推断，未实测）。
- 本仓 `core/src/touchstone.rs`、`browser/src/netwave.worker.ts`、`Plan/性能修复与并行架构.md` 第 5 节。

## 专家增补

- `core/src/touchstone.rs:1306`：`to_text` 写路径的 `1 + 2*n*n` 也换成共享 checked helper，让"构造有界后不可能溢出"从跨模块推理变编译器保证。
- `core/src/touchstone.rs`：`.s0p` 新增 `NportsInvalid { filename, nports }` 变体，与 `NportsNoMatch`（文法不匹配）分开——否则用户看到"文件名不匹配"会去改扩展名而非查端口数。
- `browser/scripts/check_simd.sh`：SIMD 探针同时挂 CI 构建步骤后，让"只构建不测试"的路径也拦得住静默丢失。
- `core/src/touchstone.rs`：wasm32 的 `usize` 是 32 位——`2×nports²+1` 在 n>46340 即回绕（原生 64 位要到 2³²），checked helper 防的是浏览器端的中等端口数而非极端值；`.s50000p` 带正常数据即可骗过原生端拦得住的整除检查。
- `core/src/touchstone.rs`：`to_text` 的 `self.z0[0]` 索引在 z0 二态化后由 match 分支取代，`Ports` 分支因构造函数保证非空，空数组 panic 路径结构性消失。

## 已定裁决

- `数据背书规则`：nports 必须有真实数据背书，`nports≥1` + checked stride + 不设值上限，有数据时靠 stride 整除天然自限。
- `三入口全拦`：`nports≥1` 拦文件名、显式传参 `Some(0)`、静态动词 `nports_from_filename` 三条路。
- `空数据放行`：只有选项行无数据行的文件继续接受（与 scikit-rf 一致）；z0 标量存储后空文件不再触发大分配，拒绝规则撤销（推翻本 change 早先"空数据拒绝"裁决，出处：三方参考调研 + z0 存储改造）。
- `错误顺序`：`NportsInvalid`（文法匹配值非法）优先于 `NportsNoMatch`（文法不匹配），两者不合并。
- `checked算术`：6 处 `2×nports²` 收敛为共享 checked stride helper，含 `to_text` 写路径。
- `node截断`：node `nports_from_filename` 的 `as u32` 改 `try_from`，超界报错。
- `SIMD下限`：认 Safari 16.4 兼容下限，开 SIMD128。
- `SIMD探针`：`browser/scripts/check_simd.sh` 探针（`wasm-opt --print | grep -q f64x2`）挂 test.sh 与 CI 两处。
- `SIMD基准`：加一条 `z()` SIMD 前后实测基准作为验收证据，不做全矩阵。
- `unwind证伪`：原 `unwind兜底`/`catch_unwind边界` 两条裁决经实测证伪作废——wasm32-unknown-unknown stable 下 panic 不可 catch（stable rustc 只发 legacy EH、现代 Chromium 已删支持、预编译 std 仅 abort 线、wasm-pack 强制 panic_abort；nightly 路线被用户否决"只能用stable"）。证据全录 design.md 实测记录。
- `take-out`：worker 存活改由注册表 take-out 结构保证——资源调用前从表取出、锁释放后调用、成功后放回；trap 只丢该句柄，表与其余句柄继续服务（探针实证同实例 trap 后照常工作）。存活有界：每次 trap 泄漏该调用栈段与参数堆（Rust Drop 不执行），浅 panic 数千次量级，spec 措辞禁写"无限存活"。
- `panic源`：存活测试走 native——browser crate 测试模块造 call() 必 panic 的 TestResource，host 上 catch_unwind 接住（native 可 catch），断言肇事句柄报 unknown、表与其余句柄可用；生产面零改动，不加 feature 后门。
- `注释波及`：take-out 后"锁不可重入故等返回后 insert"的注释理由失效，`frequency_glue.rs`/`touchstone_glue.rs` 两处同步改写（LL-034 波及面）。
- `绑定测试`：python/node/browser 各加一条畸形文件名错误传播测试。
- `打包`：一个 change、三笔提交、tasks 按三项分组、`skip_specs: true`；proptest 另开 change。
- `z0标量存储`：z0 存 `Scalar(f64)`/`Ports(Vec)` 二态，删 `vec![r0; nports]` 广播；`z0()` 返回 `Cow<[f64]>`；折叠不变式（`Ports` 内值必不全同）由单一私有构造函数保证；全同判定用精确相等无容差。
- `version派生`：`version: String` 字段删除，由 z0 变体推导（`Scalar→"1.0"`、`Ports→"1.1"`）；`from_text`/`from_data` 双轨制消失。
- `全同折叠`：v1.1 文件 R 全同读入即折 `Scalar`（version "1.0"，写回单 R）；`from_data` 现有折叠行为不变。
- `删除逐字符契约`：删除"写回逐字符还原"契约（唯一载体 `write_preserves_stored_version_11_all_equal_z0` 与 `option_line_v11_per_port_r_records_version_11` 两条测试原地改写改名）；数据行 bit-exact 契约不受影响。
- `set_z0`：新增 `set_z0`（整组，长度 ∈ {1, nports}，拒 NaN/Inf，自动折叠）与 `set_port_z0`（单端口，越界报 `PortIndexOutOfRange`）；不重归一化已存 S；version 随内容双向自动翻转，旧"单向升级"设计作废。
- `下标setter否决`：`ts.z0[1]=25` 形状否决（browser 跨 worker 边界不可行，三绑定现返回拷贝）；单端口改动统一 `set_port_z0(1, 25.0)`。
- `三绑定同步`：两 setter 本 change 内 python/node/browser 同步暴露，每端一条传播测试（改值→回读→version 翻转）。
- `Plan回写`：推翻 999 上限的已定裁决记入本 proposal 已定裁决段（起草即记）；apply 时把该裁决回写 `Plan/性能修复与并行架构.md`（5.2 节与拍板表），并把 `Plan/接口统一设计与浏览器性能.md` §5.6 待拍板三改写为已定裁决（version 派生 + 双向折叠 + 下标否决），apply 完成后删除本 change 已完成部分。
- `Plan整删`：Plan/ 的最终目标是整体删除，已完成部分 MUST 整节删除，不留
  "已定并落地"指针段（裁决正文在已定裁决段与账本，行为以代码为准）——推翻
  `Plan回写` 中"改写为已定裁决注"的残留写法。接口统一 §5.6/§6.1 与两文件汇总注
  整删；纠正记录"version 永远由 z0 现算——错"一条方向已反转，整删（grilling Q5）。
- `迟到追加`：apply 中途新增决定时写入 proposal 已定裁决段并补任务载体。

## 机器化判定

- LL-123：`cargo test -p netwave-browser`（take-out 注册表的 panic 存活测试，经 `pnpm test:rs` 执行）
