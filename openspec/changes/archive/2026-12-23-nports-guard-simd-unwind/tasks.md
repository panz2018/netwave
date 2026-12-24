# Tasks

## 1. nports 数据背书防线

- [x] 1.1 `数据背书规则`：先建立失败测试——`.s4294967296p` 带数据报错不 OOM、`.s0p` 报错、`Some(0)` 报错、1000 端口带数据成功、`.s1000p` 文件名成功（边界三元组：999/1000/溢出值）。验证: `pnpm test`
- [x] 1.2 `checked算术`：新增共享 checked stride helper（`2×nports²` 溢出报 `NportsTooLarge` 带数字），`touchstone.rs` 6 处调用点全部收敛，含 `to_text` 写路径。验证: `pnpm test`
- [x] 1.3 `三入口全拦`：`nports≥1` 拦文件名、显式传参 `Some(0)`、静态动词 `nports_from_filename` 三条路。验证: `pnpm test`
- [x] 1.4 `空数据放行`：回归测试钉住只有选项行无数据行的文件继续接受（`.s2p` 仅选项行→空对象 nports=2 成功，推断路径；显式传参路径四处既有往返测试不动）；`from_data` 的 npoints=0 契约不受影响。验证: `pnpm test`
- [x] 1.5 `错误顺序`：`NportsInvalid`（文法匹配值非法）与 `NportsNoMatch`（文法不匹配）为独立变体，错误信息带文件名与具体值。验证: `pnpm test`
- [x] 1.6 `node截断`：`node/src/lib.rs` 的 `nports_from_filename` 由 `as u32` 改 `try_from`，超界报错不截断。验证: `pnpm test`
- [x] 1.7 `绑定测试`：python/node/browser 各加一条畸形文件名错误传播测试（错误信息含文件名）。验证: `pnpm test`
- [x] 1.8 执行 cross-binding 跨绑定对拍，验证 nports 防线改动后四端数值一致。验证: `pnpm test:cross`
- [x] 1.9 `z0标量存储`：先立失败测试（标量 R 文件解析后 z0 内部不展开、`z0()` 输出逐值不变、转换函数结果不变），再落 `Z0` 二态枚举 + 单一私有构造函数（精确相等折叠）+ `z0()` 返回 `Cow<[f64]>`，删两处广播。验证: `pnpm test`
- [x] 1.10 `version派生` + `全同折叠` + `删除逐字符契约`：先立失败测试（`R 50 50`→version "1.0"、写回 `R 50`、再读回幂等），两条旧契约锁定测试原地改写改名，删 `version: String` 字段与三处推导，`to_text` 改 match 两分支。验证: `pnpm test`
- [x] 1.11 `set_z0` + `下标setter否决` + `三绑定同步`：core 新增 `set_z0`/`set_port_z0`（越界报 `PortIndexOutOfRange`，不重归一化 S），python/node/browser 同步暴露，`scripts/check_verbs.py` 动词名单同步，每端一条传播测试（改值→回读→version 翻转）。验证: `pnpm test`
- [x] 1.12 执行 cross-binding 跨绑定对拍，验证 z0 存储改造与 setter 落地后四端数值逐字节一致。验证: `pnpm test:cross`

## 2. SIMD 开关与探针

- [x] 2.1 `SIMD下限`：`browser/package.json` build 行显式加 `RUSTFLAGS="-Ctarget-feature=+simd128"`，覆盖率链隔离不受影响（test.sh 自设 RUSTFLAGS 整体覆盖）。验证: `pnpm check`
- [x] 2.2 `SIMD探针`：新增 `browser/scripts/check_simd.sh`（`wasm-opt --print | grep -q f64x2`，失败打印指令数并非零退出），挂 `browser/scripts/test.sh` 构建后与 CI browser 构建步骤后两处。验证: `bash browser/scripts/check_simd.sh`
- [x] 2.3 `SIMD基准`：加一条 `z()` SIMD 前后实测基准（真浏览器，显式超时），数字记录进本 change 目录，作为收益验收证据。验证: `pnpm test`
- [x] 2.4 数值不变验收：SIMD 开启后四端对拍逐字节一致（每车道标准 IEEE 754，无 fast-math 重排）。验证: `pnpm test:cross`

## 3. worker 存活（take-out 注册表）

- [x] 3.1 `take-out`：`browser/src/resources.rs` 注册表持锁调用改 take/put——`instance_call`/`with_any` 先把资源取出表、锁释放后再调用、成功后放回；trap/panic 只丢该句柄。验证: `cargo test -p netwave-browser`
- [x] 3.2 `panic源`：browser crate 测试模块造 `call()` 必 panic 的 TestResource，native `catch_unwind` 接住，断言肇事句柄报 unknown、表与其余句柄照常工作；`cargo test -p netwave-browser` 接入 `scripts/run/test_rs.sh`（当前无闸门跑该 crate native 测试）。验证: `pnpm test:rs`
- [x] 3.3 `注释波及`：`frequency_glue.rs`/`touchstone_glue.rs` 两处"锁不可重入故等返回后 insert"注释按 take-out 语义改写。验证: `pnpm check`
- [x] 3.4 `unwind证伪` + `账本落条`：typescript.md 新增 wasm panic/take-out 条目（含存活有界的诚实措辞）+ INDEX 行；退役 LL-050/LL-062（判据③前提消失，读码实证）等量删除，退役映射留本 design.md。验证: `pnpm check:md`

## 4. 收尾闸门

- [x] 4.1 `Plan回写`：把推翻 999 上限的已定裁决回写 `Plan/性能修复与并行架构.md`（5.2 节与拍板表），apply 完成后执行 `Plan/` 瘦身删除本 change 已完成章节，未完成任务行保留。验证: `pnpm check:md`
- [x] 4.2 `打包`：确认本 change 打包为单 change、三组任务、`skip_specs: true`；本次无改名/移动/删除文件，`引用归位` 与 `旧名清零` 按门禁机器判定执行（基线 diff 为空即通过）。验证: `pnpm check`
- [x] 4.3 `迟到追加`：apply 中途新增决定时写入 proposal 已定裁决段并补对应任务载体。验证: `pnpm check:meta`
- [x] 4.4 执行全量测试，确认四端测试和对拍全绿。验证: `pnpm test`
- [x] 4.5 执行 `三轴` review，按 Standards/Spec/Lessons 对照本 change 工件审实现 diff，硬伤清零。验证: `pnpm check`
- [x] 4.7 `Plan整删`：按 grilling Q5 整删 Plan/ 两文件已落地内容（接口统一 §5.6/§6.1/§9 注/纠正记录第 3 条、性能修复 §10 注），不留"已定并落地"字样；小节顺次改号并修内部引用。验证: `pnpm check:md`
- [x] 4.6 最后执行 `check:outdated`，按依赖升级 spec 消化所报 LAG 并复跑至 SUMMARY 归零。验证: `pnpm check:outdated`
