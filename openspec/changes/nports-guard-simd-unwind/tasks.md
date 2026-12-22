# Tasks

## 1. nports 数据背书防线

- [ ] 1.1 `数据背书规则`：先建立失败测试——`.s4294967296p` 带数据报错不 OOM、`.s0p` 报错、`Some(0)` 报错、1000 端口带数据成功、`.s1000p` 文件名成功（边界三元组：999/1000/溢出值）。验证: `pnpm test`
- [ ] 1.2 `checked算术`：新增共享 checked stride helper（`2×nports²` 溢出报 `NportsTooLarge` 带数字），`touchstone.rs` 6 处调用点全部收敛，含 `to_text` 写路径。验证: `pnpm test`
- [ ] 1.3 `三入口全拦`：`nports≥1` 拦文件名、显式传参 `Some(0)`、静态动词 `nports_from_filename` 三条路。验证: `pnpm test`
- [ ] 1.4 `空数据拒绝`：`from_text` 拒绝只有选项行无数据行的文件，报 `no data rows`；`from_data` 的 npoints=0 契约不受影响。验证: `pnpm test`
- [ ] 1.5 `错误顺序`：nports 合法性检查先于数据行存在性检查；`NportsInvalid`（文法匹配值非法）与 `NportsNoMatch`（文法不匹配）为独立变体，错误信息带文件名与具体值。验证: `pnpm test`
- [ ] 1.6 `node截断`：`node/src/lib.rs` 的 `nports_from_filename` 由 `as u32` 改 `try_from`，超界报错不截断。验证: `pnpm test`
- [ ] 1.7 `绑定测试`：python/node/browser 各加一条畸形文件名错误传播测试（错误信息含文件名）。验证: `pnpm test`
- [ ] 1.8 执行 cross-binding 跨绑定对拍，验证 nports 防线改动后四端数值一致。验证: `pnpm test:cross`

## 2. SIMD 开关与探针

- [ ] 2.1 `SIMD下限`：`browser/package.json` build 行显式加 `RUSTFLAGS="-Ctarget-feature=+simd128"`，覆盖率链隔离不受影响（test.sh 自设 RUSTFLAGS 整体覆盖）。验证: `pnpm check`
- [ ] 2.2 `SIMD探针`：新增 `browser/scripts/check_simd.sh`（`wasm-opt --print | grep -q f64x2`，失败打印指令数并非零退出），挂 `browser/scripts/test.sh` 构建后与 CI browser 构建步骤后两处。验证: `bash browser/scripts/check_simd.sh`
- [ ] 2.3 `SIMD基准`：加一条 `z()` SIMD 前后实测基准（真浏览器，显式超时），数字记录进本 change 目录，作为收益验收证据。验证: `pnpm test`
- [ ] 2.4 数值不变验收：SIMD 开启后四端对拍逐字节一致（每车道标准 IEEE 754，无 fast-math 重排）。验证: `pnpm test:cross`

## 3. unwind 与 worker 存活

- [ ] 3.1 `unwind兜底`：根 `Cargo.toml` `[profile.release]` 加 `panic = "unwind"`，产物体积增量记录进本 change 目录（spike 实测 +2%）。验证: `pnpm check`
- [ ] 3.2 `catch_unwind边界`：browser crate 分发入口包 `catch_unwind`，panic 转既有错误回复形态（reject），worker 存活；core 零改动。验证: `pnpm test`
- [ ] 3.3 `panic源`：browser crate 加 feature `panic-test` 门控的可控 panic 分支（生产构建不编译），真浏览器测试断言注入 panic 后该调用 reject、后续调用正常。验证: `pnpm test`

## 4. 收尾闸门

- [ ] 4.1 `Plan回写`：把推翻 999 上限的已定裁决回写 `Plan/性能修复与并行架构.md`（5.2 节与拍板表），apply 完成后执行 `Plan/` 瘦身删除本 change 已完成章节，未完成任务行保留。验证: `pnpm check:md`
- [ ] 4.2 `打包`：确认本 change 打包为单 change、三组任务、`skip_specs: true`；本次无改名/移动/删除文件，`引用归位` 与 `旧名清零` 按门禁机器判定执行（基线 diff 为空即通过）。验证: `pnpm check`
- [ ] 4.3 `迟到追加`：apply 中途新增决定时写入 proposal 已定裁决段并补对应任务载体。验证: `pnpm check:meta`
- [ ] 4.4 执行全量测试，确认四端测试和对拍全绿。验证: `pnpm test`
- [ ] 4.5 执行 `三轴` review，按 Standards/Spec/Lessons 对照本 change 工件审实现 diff，硬伤清零。验证: `pnpm check`
- [ ] 4.6 最后执行 `check:outdated`，按依赖升级 spec 消化所报 LAG 并复跑至 SUMMARY 归零。验证: `pnpm check:outdated`
