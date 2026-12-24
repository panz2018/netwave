# Tasks

## 1. core 测试入口归位

- [x] 1.1 `入口归位` + `脚本名保留`：`git mv scripts/run/test_rs.sh core/scripts/test.sh`；`package.json` 的 `test:rs` 只改路径不改脚本名；`CONTRIBUTING.md` 与 `.github/workflows/ci.yml` 的路径与注释同步。验证: `pnpm check`
- [x] 1.2 `看门狗留守`：搬后脚本保留 `cargo build --workspace --all-targets` 与 profraw 前后清扫，文件头注释改写为 core 入口职责（含"看门狗为何在此"一句）。验证: `pnpm test:rs`
- [x] 1.3 引用面收尾：`scripts/tests/test_python_wiring.py` 路径常量改新路径并确认文件缺失时该测试失败而非跳过；`scripts/run/clean_stray_profraw.py` docstring 路径同步。验证: `pnpm check`

## 2. browser native 测试归位

- [x] 2.1 `native测试归位`：core 脚本删 `cargo test -q -p netwave-browser` 行；`browser/scripts/test.sh` 在 SIMD 探针后、build 前加该行（快速失败先于慢覆盖率链）。验证: `pnpm test:browser`
- [x] 2.2 `三格全跑`：`.github/workflows/ci.yml` browser job 不加 step 级 `if`，native 测试随三 OS 矩阵全跑；确认无新增装配步骤（job 本就装钉版 Rust）。验证: `pnpm check`
- [x] 2.3 `账本现行行`：`openspec/specs/lessons-learned/ci.md` 已落闸门行与 `typescript.md` LL-123 复发检测行的入口路径改新值；带日期历史叙述行不动。验证: `pnpm check:md`

## 3. 收尾闸门

- [x] 3.1 `旧名清零`：本 change 含文件移动（test_rs.sh→core/scripts/test.sh），退役旧名残留由门禁从 diff 机器推导自判卷。验证: `pnpm check`
- [x] 3.2 `引用归位`：搬动文件 `scripts/run/test_rs.sh` → `core/scripts/test.sh`；对其 grep 全仓 spec 与文档中描述其位置/职责的散文，逐条确认改到。基线 diff 另混入上一 change 归档提交（3fee006）的移动，非本 change 搬动、归档件无活文档引用，按门禁判卷要求一并列出：`openspec/changes/nports-guard-simd-unwind/.openspec.yaml`、`openspec/changes/nports-guard-simd-unwind/design.md`、`openspec/changes/nports-guard-simd-unwind/proposal.md`、`openspec/changes/nports-guard-simd-unwind/tasks.md`、`openspec/changes/archive/2026-12-23-nports-guard-simd-unwind/.openspec.yaml`、`openspec/changes/archive/2026-12-23-nports-guard-simd-unwind/design.md`、`openspec/changes/archive/2026-12-23-nports-guard-simd-unwind/proposal.md`、`openspec/changes/archive/2026-12-23-nports-guard-simd-unwind/tasks.md`。验证: `pnpm check`
- [x] 3.3 `Plan/`：本 change 不动 Plan/——两 Plan 文件 grep `test_rs`/`test:rs` 零命中（2026-12-23 实证），无已完成规划文字可删——跳过 2026-12-23。验证: `pnpm check:md`
- [x] 3.4 `迟到追加`：apply 中途新增决定时写入 proposal 已定裁决段并补对应任务载体。验证: `pnpm check:meta`
- [x] 3.5 执行全量测试，确认四端测试和对拍全绿（含搬动后两条链）。验证: `pnpm test`
- [x] 3.6 执行 `三轴` review，按 Standards/Spec/Lessons 对照本 change 工件审实现 diff，硬伤清零。验证: `pnpm check`
- [x] 3.7 最后执行 `check:outdated`，按依赖升级 spec 消化所报 LAG 并复跑至 SUMMARY 归零。验证: `pnpm check:outdated`
