# Design

## Context

动机见 proposal.md - Why。当前状态（全部实测于本会话）：

- `core/src/touchstone.rs` 的 `nports_from_filename` 对任意位数端口数照单全收；`from_text` 里 `stride = 1 + 2*nports*nports` 在 `nports = 2^32` 时回绕成 1，3 个 token 被当作 3 个完整频点，走到 `vec![z0; nports]` 广播时申请 34GB，进程被 OOM-killer 杀掉（release 实测 SIGKILL）。
- `2*nports*nports` 共 6 处：`touchstone.rs` 340（from_text）、589（debug_assert）、611（sort_and_check_f）、661（convert_to_s）、1119（from_data 校验）、1306（to_text）。
- `nports=0` 三条入口实测全通：文件名 `.s0p`、显式 `Some(0)`、静态动词。
- `node/src/lib.rs` 的 `nports_from_filename` 做 `n as u32`，`2^32` 静默截断成 0。
- 只有选项行、无数据行的文件实测被接受（0 频点空对象）：`0 % stride == 0` 恒成立，stride 整除检查形同虚设。
- `browser/package.json` build 行无 RUSTFLAGS，产物 0 条 SIMD 指令；覆盖率链 `browser/scripts/test.sh` 自设 `RUSTFLAGS` 整体覆盖，与生产链天然隔离。
- 根 `Cargo.toml` `[profile.release]` 无 panic 设置 → wasm32 默认 `panic=abort`。
- spike 实测：SIMD 开启后产物 `wasm-opt --print` 出 SIMD 指令（unwind 对 wasm-pack 产物无体积影响，abort/unwind 字节相同，见文末实测记录）。

## Goals / Non-Goals

**Goals:**

- 崩溃（OOM-kill）与伪合法对象（0 端口）全部变成带具体数字的报错。
- 任意端口数的合法文件（>999）继续正常工作，不设值上限。
- panic 从"杀 worker"降级为"单次调用 reject"，且不依赖 wasm 宿主的 JS 异常展开行为。
- SIMD 在位可门禁化，静默丢失当场红。

**Non-Goals:**

- 不优化 nports 合法大值下的内存占用（流式分块属并行架构 change）。
- 不保证 panic 后对象状态一致（take-out 买的是不连坐——该句柄作废、其余存活，不是可恢复）。

## Decisions

1. **数据背书规则，不设值上限**（否决 999 上限：实测 1000 端口带数据文件今天就能解析，上限反而拦死合法文件）。有数据时 `stride ≤ tokens.len()` 天然给出 `nports ≤ √(tokens/2)`。空数据文件**继续接受**（推翻早先"空数据拒绝"裁决：z0 标量存储后空文件只占 8 字节，无分配可拒；scikit-rf 同样接受空文件，`skrf/io/touchstone.py` `load_file` 空数据早返回）。备选"z0 内存预算"被否：又回到魔法数字。
2. **共享 checked stride helper**：新增私有 `fn stride(nports: usize) -> Result<usize, TouchstoneError>`（`2*nports*nports` 用 `checked_mul`/`checked_add`，溢出报 `NportsTooLarge { nports }` 带数字），6 处调用点全部收敛。备选"只在 from_text 检查"被否：`to_text` 的"不可能溢出"依赖跨模块推理，helper 让它变编译器保证。
3. **`nports ≥ 1` 放两处**：`nports_from_filename` 内（覆盖文件名与静态动词，报 `NportsInvalid { filename, nports }`）+ `from_text` 里 nports 确定之后（覆盖显式 `Some(0)`，报 `NportsInvalid`，filename 取推导来源或空）。依据：v1.x 扩展名语义 ".snp where n is the number of network ports"（0 端口无意义）；SignalIntegrity `.s0p` 在 `reshape((-1,0,0,2))` 处崩、scikit-rf 无 0 端口语义——参考实现均不支持 0 端口；本仓接受 0 端口会静默吞数据（stride=1）且 `to_text` 索引空 z0 panic。
4. **z0 二态存储 + version 派生**（用户裁决"该改的"）：`z0` 字段存私有枚举 `Scalar(f64)`/`Ports(Vec<f64>)`，删 `vec![r0; nports]` 广播；`version: String` 字段删除，由变体推导（`Scalar→"1.0"`、`Ports→"1.1"`）。折叠不变式（`Ports` 内值必不全同）由单一私有构造函数保证，全同判定精确相等无容差（`to_text` 最短往返契约要求值逐位保真）。`z0()` 返回 `Cow<[f64]>`（`Ports` 零拷贝、`Scalar` 按需展开），绑定层零改动。随带删除"写回逐字符还原"契约（用户裁决）：`R 50 50` 读入即折叠，写回 `R 50`，两条旧契约测试原地改写改名；`from_text`/`from_data` 的 version 双轨制（形状 vs 值）统一为按值折叠。新增 `set_z0`/`set_port_z0`（拒 NaN/Inf，越界报 `PortIndexOutOfRange`，不重归一化 S，version 双向自动翻转）；下标形状 `ts.z0[1]=25` 否决（browser 跨 worker 边界不可行，三绑定现返回拷贝）。
5. **注册表 take-out（取代原 catch_unwind 设计）**：原决策"profile unwind + 分发入口 catch_unwind 两层都上"经实测证伪（证据见文末实测记录），作废。改为：`resources.rs` 的 `instance_call`/`with_any` 先把资源 `take` 出表（锁随即释放），再调用 core，成功后 `put` 放回。wasm trap 跳过 Rust Drop，持锁调用会让 std wasm mutex（`no_threads` 实现，本质一个 bool）永久卡死、实例全废；take-out 下 trap 只丢该句柄，表与其余句柄继续服务（探针实证同实例 trap 后照常工作）。native 多线程下 guard 正常析构，语义不变，无 unsafe。存活有界：每次 trap 泄漏该调用的栈段（`call` 导出 SP 只减不重置）与参数堆/externref 槽（Drop 不执行），浅 panic 数千次量级后栈耗尽——契约措辞 MUST NOT 写"无限存活"。备选"AtomicBool+UnsafeCell 自研锁"被否：对象留表内 trap 后半改，脏数据下次可读；备选"worker 重启"被否（grilling Q5）。
6. **存活测试走 native**：core 零可达 panic（组 1 防线），生产构建内 JS 输入无法触发 panic，e2e 注入只能靠后门；native 测试模块造 `call()` 必 panic 的 TestResource，host 上 `catch_unwind`（native 可 catch）接住，断言肇事句柄报 unknown、表与其余句柄可用。生产面零改动。备选"feature 门控 panic 源 + 真浏览器 e2e"被否：e2e 跑生产 wasm，后门不在其中，测不到。
7. **SIMD flag 写 build 行**：`browser/package.json` build 前缀 `RUSTFLAGS="-Ctarget-feature=+simd128"`（cross-env 已在用）。备选 `.cargo/config.toml` 被否：对覆盖率链的隔离靠"test.sh 自设 RUSTFLAGS 恰好覆盖"的隐式优先级，易被将来改动踩翻。
8. **探针独立脚本** `browser/scripts/check_simd.sh`：`wasm-opt --print` + `grep -q f64x2`，失败打印指令数并非零退出；`test.sh` 构建后与 CI browser 构建步骤后各调一次。

## Risks / Trade-offs

- [行为变更面：`Some(0)`、`.s0p` 从成功变报错；`R 50 50` 全同 v1.1 文件写回变 v1.0] → 已扫全仓：三绑定 "1.1" 断言清一色差异值 `R 50 45` 不受折叠影响；oracle 样本均差异值；数据行 bit-exact 契约不受影响；错误信息带文件名与具体值，用户可自诊断。
- [take-out 后 trap 丢句柄] → 契约只承诺"worker 存活 + 该句柄作废"，不承诺对象一致；panic 在 core 零可达前提下是"本不该发生"的最后保险，泄漏有界（浅 panic 数千次量级）。
- [SIMD 数值漂移] → 每车道仍是标准 IEEE 754，LLVM 默认不做 fast-math 重排；四端对拍（`pnpm test:cross`）锁死。

## Migration Plan

三笔独立提交（nports 防线 / SIMD / take-out），各自可独立回滚。无数据迁移。行为变更随版本说明发布：三个"畸形输入从静默变报错"的条目。

## Open Questions

无——grilling 十七问已把全部决策清零。

## 实测记录（SIMD 基准，任务 2.3）

fixture：4 端口 × 2000 点 S→Z（`browser/test/e2e/browser-simd-bench.test.ts`，真 Chromium，20 次取均值）。

| 构建               | f64x2 指令数 | z() ms/call |
| ------------------ | ------------ | ----------- |
| 无 simd128（基线） | 0            | 1.120       |
| `+simd128`         | 74           | 1.195       |

结论（诚实记录）：z() 本身前后持平（差异在噪声内）。`wasm-opt --print -n` 实证：74 条 f64x2 全部落在 `Frequency::from_f` / `from_wavelength` 的单位换算循环；z() 的复数除法含 sqrt/除法链，LLVM 不自动向量化。simd128 的收益在轴构造/换算类逐元素循环，不在 z()。基准测试保留为回归钉（<50ms 上限拦 codegen 退化）；SIMD 收益验收以 f64x2 探针（`browser/scripts/check_simd.sh`）+ 四端对拍逐字节一致为准。

## 实测记录（unwind 证伪与 take-out 探针，组 3）

catch_unwind 路线四重否决（全部实测，stable 1.100 + wasm-pack 0.15.2 + 真 Chromium）：

1. 真浏览器注入 panic → `RuntimeError: unreachable`，Rust `catch_unwind` 不触发（错误串非 panic 消息）；panic 后第二次调用亦 trap。
2. stable rustc wasm32 只发 legacy `rethrow`（产物反汇编 3 条，无新 EH `try_table`）；`-Ctarget-feature=+exception-handling` 不改变；现代 Chromium 已移除 legacy EH 支持。
3. 纯 cargo `-Cpanic=unwind` 编译失败：`the crate core requires panic strategy abort`——预编译 std 仅 abort 线；wasm-pack 内部写死 `build-std=["std","panic_abort"]`（二进制 strings 实证），profile unwind 对其产物无影响（abort/unwind 字节相同）。
4. nightly build-std 可绕 3，被用户否决（"只能用stable的版本"）。

实例报废真因（std 源码 + 探针）：wasm 无 atomics 时 std mutex 用 `sys/sync/mutex/no_threads.rs`——一个 bool + `assert_eq!(locked.replace(true), false, "cannot recursively acquire mutex")`；trap 跳过 `MutexGuard::drop`，标志永久卡 true，下次 lock 即 trap。wasm trap 不破坏线性内存（write-then-trap 后 JS 读回旧值成功）。

take-out 探针（stable 纯 cargo wasm32，真 std Mutex + 持锁期 panic）：trap 后 `poisoned=0`、同实例后续调用与句柄分配照常。泄漏边界：`call` 导出 SP 只减不重置（真实产物反汇编 `(global.set $global$0 (i32.sub …))`），每次 trap 漏该调用栈段+参数堆+externref 槽（表可 grow）；浅 panic 实测第 4680 次 trap 后栈溢出——存活有界，数千次量级。

退役映射（任务 3.4 判据③前提消失，读码实证）：LL-050（glue 已含完整模块树，全仓无 `extern crate`，复发检测点名的逐动词导出被泛化 `call` 取代）；LL-062（fetch 后端已移出 core，规则正文教的 `Window` dyn_ref 写法被 `WorkerGlobalScope` 注入参数实现取代，`browser/src/touchstone_glue.rs`）。
