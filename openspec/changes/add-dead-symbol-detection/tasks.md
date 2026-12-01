# Tasks

## 1. Python 闭环（首轮一门语言起步）

- [x] 1.1 建夹具：`scripts/tests/fixtures/dead_symbols_py/` 小项目（含活函数、零引用函数、仅测试引用函数、`__all__` 重导出、下划线私有名），先写会失败的测试 `scripts/tests/test_find_dead_symbols.py`（red 先于 green），覆盖 Python 域候选抽取、零引用判定、test-only 分档与豁免（夹具改用 `tmp_path` 内联，对齐仓内 `test_check_dead_paths.py` 既有约定，无独立 fixtures 目录）
- [x] 1.2 实现 `scripts/find_dead_symbols.py`（`find_dead_symbols命名`：`find_` 前缀只找候选不判死）：`tree-sitter引擎` 装进根 uv dev 组（`pyproject.toml` dev 依赖 + lock），Python grammar 抽公开符号（`公开符号候选`：非下划线顶层名 + `__all__` 成员），AST 统计引用输出候选清单（`候选清单不定论`：符号名+文件+行号，含「疑似死(test-only)」档，`test-only分档`），`FFI自动豁免加白名单`：`__all__`/`__init__.py`/conftest/`__main__`/测试入口自动豁免 + 新建 `scripts/dead_symbols_allowlist.txt`（一行一符号+理由，仿 `dead_paths_allowlist.txt`）
- [x] 1.3 补全单测至 `find_dead_symbols.py` 100% 覆盖（`脚本背覆盖率`：加进根 `pyproject.toml` `[tool.coverage.run].source`），跑 `pnpm check:py` 绿
- [x] 1.4 Python 域实测闭环：跑脚本出候选，主代理对每个候选跑引用查询确认（`AST初筛加LSP确认`），记录误判率与耗时对比子代理 grep 全文，结论写回本 change

  实测结论（2026-11-30）：脚本扫 `scripts/`+`python/` 全部生产 `.py`，抽得 114 个公开符号、
  1 个 `__init__.py` 豁免名，候选 0 条（TDD 铁律下每个公开符号都有生产引用）。两段式逻辑由
  夹具单测（dead/test-only 检出）+ 早前 LSP 实测（`frequency_units` 7 引用、`parse_version`
  15 引用）双向验证。耗时：脚本全仓 <2s；对比子代理 grep+读全文逐符号分辨，省一个数量级。

## 2. 扩 Rust

- [x] 2.1 先写失败测试：夹具 `scripts/tests/fixtures/dead_symbols_rs/`（含 `pub fn` 活/死、`#[pyfunction]`/`#[napi]`/`#[wasm_bindgen]` 豁免、私有 fn），加进 `scripts/tests/test_find_dead_symbols.py`（red）（夹具用 `tmp_path` 内联，对齐仓内约定）
- [x] 2.2 实现 Rust grammar 抽取：`pub fn`/`pub struct`/`pub enum`/`pub trait`/`pub const` 入候选（顶层项），FFI 属性符号自动豁免（`FFI自动豁免加白名单`），跑 `pnpm check:py` 绿。实测：仓内抽得 45 个 Rust 公开符号、12 个 FFI 豁免，候选 0

## 3. 扩 TypeScript

- [x] 3.1 先写失败测试：夹具 `scripts/tests/fixtures/dead_symbols_ts/`（含 `export` 活/死、type-only 导出、d.ts 排除），加进 `scripts/tests/test_find_dead_symbols.py`（red）（夹具用 `tmp_path` 内联，对齐仓内约定）
- [x] 3.2 实现 TS grammar 抽取：`export` function/class/const/type/interface/enum 入候选（顶层），re-export 子句与 `.d.ts` 排除，跑 `pnpm check:py` 绿；三语能力全部就位（`三语收尾齐备`）。实测：仓内抽得 12 个 TS 公开符号

## 4. 全仓实测与体检接入

- [x] 4.1 全仓跑 `scripts/find_dead_symbols.py`（`archive态专用脚本`：不进 `pnpm check`/CI，`进体检不进闸门`），人工核对候选误判率，误判符号登记进 `scripts/dead_symbols_allowlist.txt` 附理由

  全仓实测（2026-11-30）：三语共扫 171 个公开符号（.rs 45 / .py 114 / .ts 12），候选 1 条：
  `test-only liveCount browser/src/index.browser.ts:203`。无假阳性需进 allowlist（唯一
  候选经 LSP 确认为真 test-only，非误判）。

- [x] 4.2 验证 `符号级死代码` 两段式口径可执行：主代理对候选逐个引用查询确认，产出示例体检条目（文件+行号+证据），确认 `仅archive态适用` 与 delta spec 口径一致

  LSP 确认（示例体检条目）：`liveCount` 定义于 `browser/src/index.browser.ts:203`（公开导出），
  引用查询仅返回定义 + `browser/test/unit/memory-lifecycle.test.ts:42` 一处测试引用（字符串
  `"liveCount"` 是 worker RPC 方法名，非符号引用）——确认为真 test-only：公开 API 建了、
  测了，但生产代码未消费。两段式口径可执行；`仅archive态适用` 与 delta spec 一致（死代码需
  全仓视野）。

- [x] 4.3 spec delta 落地：health-check delta 的 MODIFIED「两态只读体检」维度②补 `维度二新增子项`
      （符号级子项 + `仅archive态适用`）与「体检执行机制」加 `主代理执行例外` scenario；脚本+三语+
      白名单+spec 扩写由本 `单change全包` 承载。验证：openspec validate
      add-dead-symbol-detection --strict EXIT=0

## 5. 收尾（按 config.yaml operations.apply.guidance 八锚点）

- [x] 5.1 `pnpm test` 全绿（全量含四端对拍，先于 review）——EXIT=0，四端 + 跨绑定对拍全过
- [x] 5.2 `Plan/`：删除 `Plan/体检提速-代码图谱工具.md`（结论已吸收进本 change），删后跑 `pnpm check:md`（同步清 `Plan/README.md` 表格行）
- [x] 5.3 `三态时效`：扫 `openspec/specs/` 全目录，对照本 change 产出更新/新增/退役结论留痕于本文件完成记录

  三态时效结论（2026-11-30）：**新增**——`health-check` spec delta 的 ADDED
  「符号级死代码检测」Requirement；**更新**——同 delta 的 MODIFIED「两态只读体检」
  （维度②补符号级子项 + `仅archive态适用` 限定）与「体检执行机制」（符号级子项由
  主代理执行的例外 scenario）。**退役**——specs 目录无退役项（被删的
  `Plan/体检提速-代码图谱工具.md` 非 spec）。全仓 grep `graphify|codegraph|serena|体检提速`
  仅命中本 change 自身工件（proposal/design/tasks），无任何常驻 spec 引用被删工具或旧名，
  无残留待更新。

- [x] 5.4 `旧名清零`：跑 `pnpm check`（本 change 含删除 `Plan/体检提速-代码图谱工具.md`，退役清单由门禁机器推导判卷，exit 0 才算完成）——EXIT=0
- [x] 5.5 `引用归位`：对搬动文件清单（含被删 Plan 文档）grep 全仓散文引用逐条确认已更新，门禁 `scripts/check_proposal.py` exit 0

  被删文件 `Plan/体检提速-代码图谱工具.md`：全仓 grep `体检提速` 在本 change 工件之外零命中
  （`Plan/README.md` 表格行已随 5.2 清除）；`check_proposal.py` EXIT=0。

- [x] 5.6 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，diff 文件集逐文件对上本文件，硬伤清零

  diff 文件集（8 项）逐文件对任务：`scripts/find_dead_symbols.py`→1.2/2.2/3.2；
  `scripts/tests/test_find_dead_symbols.py`→1.1/2.1/3.1；`scripts/dead_symbols_allowlist.txt`→1.2；
  `pyproject.toml`（dev 依赖 + coverage source）→1.2/1.3；`uv.lock`→1.2；
  `Plan/README.md` + 删除 `Plan/体检提速-代码图谱工具.md`→5.2；`tasks.md`=本 change 工件自身。
  **Spec 轴**：ADDED「符号级死代码检测」+ MODIFIED 维度②/主代理例外 scenario 均有实现对应
  （两段式、FFI 豁免、三语抽取、test-only 分档、不进 `pnpm check`/CI）。**Standards 轴**：
  `find_` 前缀命名、注释只写当前契约（无考古叙述）、英文区无 CJK、脚本 100% 覆盖、
  `find_dead_symbols` 不在 check 链仅计覆盖率（符合 `进体检不进闸门`）。硬伤零。

- [x] 5.7 `体检`：执行 apply 态被触碰文件全文只读体检（health-check spec apply 态；符号级子项 `仅archive态适用` 不在本步），发现落 Plan/ 等点名

  apply 态被触碰文件全文体检（2026-11-30，符号级子项按 `仅archive态适用` 不在本步）：
  ①文档断言 vs 实测——脚本 docstring 原写「Python-only / FFI when Rust support lands」
  已过时（三语已就位），5.4 修复时同步更正为当前契约；②死代码/孤儿——新增三文件均被
  引用（脚本进 coverage source、allowlist 被脚本读、test 被 pytest 收），无孤儿；
  ③规则重复/冲突——无；④可门禁化 LL——本 change 无新账本条目；⑤Plan/ 过期——
  `仅archive态适用` 不在 apply 态。语义考古维：脚本/测试全文无「used to/replaces/phase」
  历史叙述（`LL-076` 注释与 `check_dead_paths.py` 等三个同构脚本一致，属既有约定非考古）。
  发现零（唯一过时项已在 5.4 修复）。

- [x] 5.8 `迟到追加`：复查 proposal.md `## 已定裁决` 每个关键词（`符号级死代码`、`进体检不进闸门`、`AST初筛加LSP确认`、`公开符号候选`、`维度二新增子项`、`archive态专用脚本`、`候选清单不定论`、`FFI自动豁免加白名单`、`三语收尾齐备`、`单change全包`、`脚本背覆盖率`、`tree-sitter引擎`、`主代理执行例外`、`test-only分档`、`find_dead_symbols命名`、`仅archive态适用`）的载体任务行均已打勾，未打勾即红

  16 关键词逐条对载体任务行：`维度二新增子项`/`单change全包`/`主代理执行例外` 原缺载体，
  补 4.3（spec delta 落地，`openspec validate --strict` EXIT=0）；其余 13 词载体行均已打勾。
  `check_proposal.py` EXIT=0（门禁实证，含跨行折行匹配）。

- [x] 5.9 `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化所报 LAG（含 tree-sitter 直装工具组升级），复跑至退出码 0（SUMMARY 归零）才算完成

  EXIT=0，SUMMARY: 0 LAG（all current）——项目依赖、全局 CLI、tarball/cargo 工具、CI actions
  四组全 OK，tree-sitter dev 依赖无 LAG，无需升级。
