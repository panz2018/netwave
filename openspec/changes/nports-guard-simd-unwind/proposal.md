# Proposal

## Why

实测抓到三类缺陷：`.s4294967296p` 这类文件名让 `2×nports²` 整数溢出后触发超大内存分配，把进程直接撑爆（浏览器里等于整个标签页崩溃）；`.s0p` 与显式传 `Some(0)` 造出 0 端口的伪合法对象；wasm 默认 `panic=abort` 让任何一处 panic 杀死常驻 worker。同时 wasm 产物未开 SIMD，复数密集路径白白慢 1.2–1.4 倍。四项都是小改动，共同主题是"worker 存活 + 性能底线"。

## What Changes

- `nports` 防线改为**数据背书规则**，不设人为值上限：`nports ≥ 1` 三入口全拦（文件名、显式传参、静态动词）；`2×nports²` 一律 checked 算术（溢出报错带数字）；有数据时靠既有 stride 整除检查天然自限（1GB 文件自动上限约 7000 端口，任意合法大端口数文件全放行）。
- **BREAKING**：`from_text` 拒绝只有选项行、无数据行的文件（报 `no data rows`）；`nports=0` 从"成功造对象"变报错；`.s0p` 从 `NportsNoMatch` 改报新变体 `NportsInvalid`（带文件名与读到的值）。
- node 绑定 `nports_from_filename` 的 `as u32` 截断改 `try_from`（超界报错，不再静默截断成 0）。
- wasm 构建开 SIMD128（`browser/package.json` build 行显式加 `-Ctarget-feature=+simd128`）；新增 `browser/scripts/check_simd.sh` 产物探针，挂进 `test.sh` 与 CI。
- workspace profile 加 `panic = "unwind"`；browser crate 分发入口加 `catch_unwind`，把 panic 确定性地转成单次调用的 reject，worker 存活。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无。`openspec/specs/` 下无 touchstone API 行为 spec，行为契约的唯一载体是测试；本次不新增 spec 级 Requirement，`.openspec.yaml` 设 `skip_specs: true`。

## Impact

- `core/src/touchstone.rs`：`nports_from_filename` 加 `≥1` 检查与新错误变体；`from_text` 加数据行检查与 `nports≥1`；6 处 `2×nports²` 收敛为共享 checked stride helper（含 `to_text` 写路径）。
- `node/src/lib.rs`：`nports_from_filename` 的 `as u32` 改 `try_from`。
- `browser/package.json` build 行、`browser/scripts/test.sh`、`.github/workflows/ci.yml`：SIMD flag 与探针。
- 根 `Cargo.toml`：`[profile.release]` 加 `panic = "unwind"`。
- `browser/src`：分发入口 `catch_unwind` + feature 门控的可控 panic 源（生产构建不编译）。
- 测试：core 边界三元组全覆盖 + python/node/browser 各一条错误传播测试 + worker panic 存活测试 + `z()` SIMD 前后基准。
- 不引入新依赖，不改公开 API 签名。

受影响的铁律：铁律八（常驻 worker 数据权威与单点所有权——unwind+catch_unwind 保 worker 存活）、铁律二（TDD——每个数值任务先立失败测试）、铁律十三（else 只做错误兜底——`NportsInvalid`/`NportsTooLarge` 防御性错误臂各带直接测试）。

## Non-goals

- 不做 proptest 随机字节不 panic 防线（属"理论防 bug"体系，另开 change）。
- 不做 SAB、worker 池、wasm64/memory64 或活视图（属并行架构 change）。
- 不改 `nports` 的公开 API 签名，只改错误语义。
- 不设任何 nports 值上限（999 类魔法数字已否决）。
- 本次规划不修改项目代码或主 spec。

## Prior art

- MDN `WebAssembly` SIMD / Baseline：wasm SIMD128 已进 Baseline，Chrome 91+ / Firefox 89+ / Safari 16.4+。
- Rust `std::panic::catch_unwind`、`panic` profile 与 wasm32 `panic=abort` 默认（rustc 目标定义）。
- 同生态：scikit-rf / SignalIntegrity 的 Touchstone 解析器均不设端口上限，靠数据形状自限——与本仓数据背书规则一致。
- 本仓 `core/src/touchstone.rs`、`browser/src/netwave.worker.ts`、`Plan/性能修复与并行架构.md` 第 5 节。

## 专家增补

- `core/src/touchstone.rs:1306`：`to_text` 写路径的 `1 + 2*n*n` 也换成共享 checked helper，让"构造有界后不可能溢出"从跨模块推理变编译器保证。
- `core/src/touchstone.rs`：`.s0p` 新增 `NportsInvalid { filename, nports }` 变体，与 `NportsNoMatch`（文法不匹配）分开——否则用户看到"文件名不匹配"会去改扩展名而非查端口数。
- `browser/scripts/check_simd.sh`：SIMD 探针同时挂 CI 构建步骤后，让"只构建不测试"的路径也拦得住静默丢失。

## 已定裁决

- `数据背书规则`：nports 必须有真实数据背书，`nports≥1` + checked stride + 不设值上限，有数据时靠 stride 整除天然自限。
- `三入口全拦`：`nports≥1` 拦文件名、显式传参 `Some(0)`、静态动词 `nports_from_filename` 三条路。
- `空数据拒绝`：`from_text` 拒绝只有选项行无数据行的文件，报 `no data rows`。
- `错误顺序`：nports 检查先于数据行检查；`NportsInvalid`（文法匹配值非法）优先于 `NportsNoMatch`（文法不匹配），两者不合并。
- `checked算术`：6 处 `2×nports²` 收敛为共享 checked stride helper，含 `to_text` 写路径。
- `node截断`：node `nports_from_filename` 的 `as u32` 改 `try_from`，超界报错。
- `SIMD下限`：认 Safari 16.4 兼容下限，开 SIMD128。
- `SIMD探针`：`browser/scripts/check_simd.sh` 探针（`wasm-opt --print | grep -q f64x2`）挂 test.sh 与 CI 两处。
- `SIMD基准`：加一条 `z()` SIMD 前后实测基准作为验收证据，不做全矩阵。
- `unwind兜底`：workspace profile 加 `panic = "unwind"`，让 panic 可展开。
- `catch_unwind边界`：browser 分发入口直接加 `catch_unwind`（与 unwind 两层都上），把 panic 转 reject，worker 存活为结构保证。
- `panic源`：可控 panic 源放 browser crate feature 门控分支，core 零改动，生产构建不编译。
- `绑定测试`：python/node/browser 各加一条畸形文件名错误传播测试。
- `打包`：一个 change、三笔提交、tasks 按三项分组、`skip_specs: true`；proptest 另开 change。
- `Plan回写`：推翻 999 上限的已定裁决记入本 proposal 已定裁决段（起草即记）；apply 时把该裁决回写 `Plan/性能修复与并行架构.md`（5.2 节与拍板表），并在 apply 完成后删除本 change 已完成部分。
- `迟到追加`：apply 中途新增决定时写入 proposal 已定裁决段并补任务载体。

## 机器化判定

无。
