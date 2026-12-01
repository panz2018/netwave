# Tasks

## 1. Python 闭环（首轮一门语言起步）

- [ ] 1.1 建夹具：`scripts/tests/fixtures/dead_symbols_py/` 小项目（含活函数、零引用函数、仅测试引用函数、`__all__` 重导出、下划线私有名），先写会失败的测试 `scripts/tests/test_find_dead_symbols.py`（red 先于 green），覆盖 Python 域候选抽取、零引用判定、test-only 分档与豁免
- [ ] 1.2 实现 `scripts/find_dead_symbols.py`（`find_dead_symbols命名`：`find_` 前缀只找候选不判死）：`tree-sitter引擎` 装进根 uv dev 组（`pyproject.toml` dev 依赖 + lock），Python grammar 抽公开符号（`公开符号候选`：非下划线顶层名 + `__all__` 成员），AST 统计引用输出候选清单（`候选清单不定论`：符号名+文件+行号，含「疑似死(test-only)」档，`test-only分档`），`FFI自动豁免加白名单`：`__all__`/`__init__.py`/conftest/`__main__`/测试入口自动豁免 + 新建 `scripts/dead_symbols_allowlist.txt`（一行一符号+理由，仿 `dead_paths_allowlist.txt`）
- [ ] 1.3 补全单测至 `find_dead_symbols.py` 100% 覆盖（`脚本背覆盖率`：加进根 `pyproject.toml` `[tool.coverage.run].source`），跑 `pnpm check:py` 绿
- [ ] 1.4 Python 域实测闭环：跑脚本出候选，主代理对每个候选跑引用查询确认（`AST初筛加LSP确认`），记录误判率与耗时对比子代理 grep 全文，结论写回本 change

## 2. 扩 Rust

- [ ] 2.1 先写失败测试：夹具 `scripts/tests/fixtures/dead_symbols_rs/`（含 `pub fn` 活/死、`#[pyfunction]`/`#[napi]`/`#[wasm_bindgen]` 豁免、私有 fn），加进 `scripts/tests/test_find_dead_symbols.py`（red）
- [ ] 2.2 实现 Rust grammar 抽取：`pub fn`/`pub struct`/`pub trait` 方法/`pub const` 入候选，FFI 属性符号自动豁免（`FFI自动豁免加白名单`），跑 `pnpm check:py` 绿

## 3. 扩 TypeScript

- [ ] 3.1 先写失败测试：夹具 `scripts/tests/fixtures/dead_symbols_ts/`（含 `export` 活/死、type-only 导出、d.ts 排除），加进 `scripts/tests/test_find_dead_symbols.py`（red）
- [ ] 3.2 实现 TS grammar 抽取：`export` function/class/const/type 入候选，跑 `pnpm check:py` 绿；三语能力全部就位（`三语收尾齐备`）

## 4. 全仓实测与体检接入

- [ ] 4.1 全仓跑 `scripts/find_dead_symbols.py`（`archive态专用脚本`：不进 `pnpm check`/CI，`进体检不进闸门`），人工核对候选误判率，误判符号登记进 `scripts/dead_symbols_allowlist.txt` 附理由
- [ ] 4.2 验证 `符号级死代码` 两段式口径可执行：主代理对候选逐个引用查询确认，产出示例体检条目（文件+行号+证据），确认 `仅archive态适用` 与 delta spec 口径一致

## 5. 收尾（按 config.yaml operations.apply.guidance 八锚点）

- [ ] 5.1 `pnpm test` 全绿（全量含四端对拍，先于 review）
- [ ] 5.2 `Plan/`：删除 `Plan/体检提速-代码图谱工具.md`（结论已吸收进本 change），删后跑 `pnpm check:md`
- [ ] 5.3 `三态时效`：扫 `openspec/specs/` 全目录，对照本 change 产出更新/新增/退役结论留痕于本文件完成记录
- [ ] 5.4 `旧名清零`：跑 `pnpm check`（本 change 含删除 `Plan/体检提速-代码图谱工具.md`，退役清单由门禁机器推导判卷，exit 0 才算完成）
- [ ] 5.5 `引用归位`：对搬动文件清单（含被删 Plan 文档）grep 全仓散文引用逐条确认已更新，门禁 `scripts/check_proposal.py` exit 0
- [ ] 5.6 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，diff 文件集逐文件对上本文件，硬伤清零
- [ ] 5.7 `体检`：执行 apply 态被触碰文件全文只读体检（health-check spec apply 态；符号级子项 `仅archive态适用` 不在本步），发现落 Plan/ 等点名
- [ ] 5.8 `迟到追加`：复查 proposal.md `## 已定裁决` 每个关键词（`符号级死代码`、`进体检不进闸门`、`AST初筛加LSP确认`、`公开符号候选`、`维度二新增子项`、`archive态专用脚本`、`候选清单不定论`、`FFI自动豁免加白名单`、`三语收尾齐备`、`单change全包`、`脚本背覆盖率`、`tree-sitter引擎`、`主代理执行例外`、`test-only分档`、`find_dead_symbols命名`、`仅archive态适用`）的载体任务行均已打勾，未打勾即红
- [ ] 5.9 `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化所报 LAG（含 tree-sitter 直装工具组升级），复跑至退出码 0（SUMMARY 归零）才算完成
