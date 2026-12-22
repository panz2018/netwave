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
- spike 实测：SIMD+unwind 同时开，产物 208K vs 基线 204K（+2%），`wasm-opt --print` 出 494 条 SIMD 指令。

## Goals / Non-Goals

**Goals:**

- 崩溃（OOM-kill）与伪合法对象（0 端口）全部变成带具体数字的报错。
- 任意端口数的合法文件（>999）继续正常工作，不设值上限。
- panic 从"杀 worker"降级为"单次调用 reject"，且不依赖 wasm 宿主的 JS 异常展开行为。
- SIMD 在位可门禁化，静默丢失当场红。

**Non-Goals:**

- 不优化 nports 合法大值下的内存占用（流式分块属并行架构 change）。
- 不保证 panic 后对象状态一致（`catch_unwind` 买的是不连坐，不是可恢复）。

## Decisions

1. **数据背书规则，不设值上限**（否决 999 上限：实测 1000 端口带数据文件今天就能解析，上限反而拦死合法文件）。有数据时 `stride ≤ tokens.len()` 天然给出 `nports ≤ √(tokens/2)`；空数据是唯一无背书场景，直接拒绝（`no data rows`）。备选"z0 内存预算"被否：又回到魔法数字。
2. **共享 checked stride helper**：新增私有 `fn stride(nports: usize) -> Result<usize, TouchstoneError>`（`2*nports*nports` 用 `checked_mul`/`checked_add`，溢出报 `NportsTooLarge { nports }` 带数字），6 处调用点全部收敛。备选"只在 from_text 检查"被否：`to_text` 的"不可能溢出"依赖跨模块推理，helper 让它变编译器保证。
3. **`nports ≥ 1` 放两处**：`nports_from_filename` 内（覆盖文件名与静态动词，报 `NportsInvalid { filename, nports }`）+ `from_text` 里 nports 确定之后（覆盖显式 `Some(0)`，报 `NportsInvalid`，filename 取推导来源或空）。检查顺序：nports 合法性先于数据行存在性——端口数推不出时"有没有数据"无从判断，且错误更可操作（改文件名/传参）。
4. **browser 边界 `catch_unwind`**：browser crate 的 Rust 分发入口（core `call` 的宿主侧）包 `std::panic::catch_unwind(AssertUnwindSafe(...))`，Err 转成既有错误回复形态（reject），worker 存活。profile `panic="unwind"` 与 catch_unwind 两层都上：unwind 让 panic 可展开，catch_unwind 让"转 reject"确定化，不赌 wasm 宿主的 JS 异常展开一致性。备选"worker 死后自动重启"被否：全部 handle 蒸发，比单次失败差一个量级。core 零改动（用户裁决：浏览器的事不出浏览器 crate）。
5. **可控 panic 源放 browser crate**：feature `panic-test` 门控（`--features panic-test` 构建下某特殊 handle 直接 `panic!`），生产构建不编译。core rlib 静态链接进同一 cdylib，panic 展开路径与 core 内部 panic 完全一致，测试等价。备选"core 加测试入口"被否：违背裁决且污染 core 公开面。
6. **SIMD flag 写 build 行**：`browser/package.json` build 前缀 `RUSTFLAGS="-Ctarget-feature=+simd128"`（cross-env 已在用）。备选 `.cargo/config.toml` 被否：对覆盖率链的隔离靠"test.sh 自设 RUSTFLAGS 恰好覆盖"的隐式优先级，易被将来改动踩翻。
7. **探针独立脚本** `browser/scripts/check_simd.sh`：`wasm-opt --print` + `grep -q f64x2`，失败打印指令数并非零退出；`test.sh` 构建后与 CI browser 构建步骤后各调一次。

## Risks / Trade-offs

- [行为变更面：`Some(0)`、`.s0p`、空数据文件从成功变报错] → 已扫全仓测试无契约锁定这三条路径；错误信息带文件名与具体值，用户可自诊断。
- [`catch_unwind` 后对象可能处于半改状态] → 契约只承诺"worker 存活 + 该调用失败"，不承诺对象一致；文档注释写明。
- [SIMD 数值漂移] → 每车道仍是标准 IEEE 754，LLVM 默认不做 fast-math 重排；四端对拍（`pnpm test:cross`）锁死。
- [unwind 使产物 +2%] → 实测数字，可接受；若异常膨胀由探针任务当场暴露。
- [`panic-test` feature 被误带进发布构建] → publish 路径不传该 feature；CI 产物探针可加一条 `strings | grep -c panic-test` 为 0 的断言（实施时并入探针脚本）。

## Migration Plan

三笔独立提交（nports 防线 / SIMD / unwind），各自可独立回滚。无数据迁移。行为变更随版本说明发布：三个"畸形输入从静默变报错"的条目。

## Open Questions

无——grilling 十七问已把全部决策清零。
