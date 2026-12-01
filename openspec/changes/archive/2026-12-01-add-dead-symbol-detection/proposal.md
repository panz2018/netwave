# Proposal

## Why

archive 态体检的维度②（死代码/孤儿）目前只覆盖文件级孤儿，且靠 fresh-context 子代理
逐维度 grep + 读全文，对 544 个跟踪文件单次耗时长。真正没人调用的「函数/属性建了却
从不被引用」（符号级死代码）既不在维度②口径内，也没有快速机械手段发现——而内置 LSP
引用查询对 Rust/TS/Python 三语都能秒回，子代理却拿不到该能力。本变更新增符号级死代码
检测能力并把它接进 archive 态体检，用「AST 批量初筛 + LSP 确认」替代子代理读全文。

## What Changes

- 新增 `scripts/find_dead_symbols.py`：用 tree-sitter 抽取三语公开符号，AST 统计引用，
  输出「疑似零引用候选」清单（含 test-only 分档），只初筛不定论。
- 新增 `scripts/dead_symbols_allowlist.txt`：FFI/动态调用等误判兜底白名单。
- health-check spec 维度②新增「符号级死代码」子项，标「仅 archive 态适用」，并在执行
  机制加例外：该子项由主代理执行（需 LSP 引用查询能力），不派子代理。
- `find_dead_symbols.py` 加进根 `pyproject.toml` 覆盖率 source、背 100%；tree-sitter
  装进根 uv dev 依赖组。
- 首轮一门语言闭环起步，change 收尾时 Rust/TS/Python 三语能力全部就位。

## Capabilities

### New Capabilities

（无新增能力——符号级死代码检测是 health-check 既有维度②的子项扩展，归入既有能力。）

### Modified Capabilities

- `health-check`：维度②新增「符号级死代码」子项（仅 archive 态、主代理执行例外、
  AST 初筛 + LSP 确认两段式、FFI 豁免与 test-only 分档口径）。

## Impact

- 新增脚本：`scripts/find_dead_symbols.py`、`scripts/dead_symbols_allowlist.txt`、
  `scripts/tests/test_find_dead_symbols.py`。
- 配置：根 `pyproject.toml`（coverage source + dev 依赖 tree-sitter）。
- spec：`openspec/specs/health-check/spec.md`（经 delta sync）。
- 文档：`Plan/体检提速-代码图谱工具.md`（结论吸收后按 Plan/ 生命周期删除）。
- 不接进 `pnpm check` / CI（不进闸门）；不改动文件级孤儿既有逻辑。

## Non-goals

- 不把符号级检测做成 CI 闸门（误判源多，只进 archive 态体检、只报不删）。
- 不改现有文件级孤儿检测（`check_dead_paths.py` 查的是文档路径时效，与本能力两码事）。
- 不引入 graphify/codegraph/Serena 等外部图谱或索引工具（内置 LSP 引用查询已覆盖需求）。
- 不做跨语言 FFI 边界的自动互相索引（FFI 不透明，靠 `check_vocab.py` + build.rs 生成链）。

## Prior art

- 内置 LSP 引用查询（本环境主代理工具）：Rust/TS/Python 三语秒回、零建库，实测见
  `core/src/frequency.rs` 的 `frequency_units`（7 引用）与 `scripts/versions/lib/version.py`
  的 `parse_version`（15 引用）。
- Serena（<https://github.com/oraios/serena>）：LSP/tree-sitter 符号级检索，官方评估
  显示符号级查询比 grep 省全文件读取；本环境已有等价 LSP 能力，不引入其本体。
- tree-sitter（<https://tree-sitter.github.io/>）：多语言增量 AST 解析的事实标准，
  Serena/graphify 底层皆用它。
- 仓内既有闸门 `scripts/check_dead_paths.py`、白名单 `scripts/dead_paths_allowlist.txt`
  提供脚本与白名单文件的既有写法范式。

## 专家增补

- 顶尖专家会先确认 FFI 导出符号（`#[pyfunction]`/`#[napi]`/`#[wasm_bindgen]`）在 LSP
  引用查询里看不到边界外的消费者，故必须自动豁免——实测 `python/src/lib.rs` 的
  `frequency_units` 包装即此类，否则「零引用」误判会误删公开 API。
- 顶尖专家会把「仅测试引用、生产无人调用」的符号单列 test-only 档：本仓 TDD 铁律下
  每个公开 API 都有 `scripts/tests/` 里的测试，若把测试引用一律算活，test-only 死 API
  将永远隐身。
- 顶尖专家会要求候选初筛脚本 `scripts/find_dead_symbols.py` 保持纯只读、可独立单测
  （夹具小项目 `scripts/tests/fixtures/`），把「定论」留给 LSP 确认与人工点名，避免
  AST 近似误判直接进删除路径。

## 已定裁决

- `符号级死代码`：本次范围是函数/属性建了没人用，新能力，不与文件级孤儿混。
- `进体检不进闸门`：符号级检测只进 archive 态体检，不进 `pnpm check`/CI。
- `AST初筛加LSP确认`：脚本 AST 缩候选，定论必经主代理 LSP 引用查询确认。
- `公开符号候选`：候选只取公开符号（pub/export/非下划线顶层/`__all__`）。
- `维度二新增子项`：符号级作为 health-check 维度②的新增子项，与文件级并存。
- `archive态专用脚本`：脚本放 `scripts/`，仅 archive 态体检调用，不接 `pnpm check`。
- `候选清单不定论`：脚本只输出疑似零引用候选（名+文件+行号），不下死代码定论。
- `FFI自动豁免加白名单`：FFI/`__all__`/conftest/`__main__`/测试入口自动豁免，兜底白名单
  `scripts/dead_symbols_allowlist.txt`（不复用 dead_paths 那份）。
- `三语收尾齐备`：首轮一门语言起步，change 收尾时 Rust/TS/Python 全部就位。
- `单change全包`：脚本+三语+白名单+spec 扩写由本单一 change 承载。
- `脚本背覆盖率`：`find_dead_symbols.py` 加进 coverage source、背 100%，仿 `check_dead_paths`。
- `tree-sitter引擎`：AST 引擎用 tree-sitter（一个依赖通吃三语），装进根 uv dev 组。
- `主代理执行例外`：符号级子项由主代理执行（需 LSP），是「子代理并行」机制的例外。
- `test-only分档`：仅测试引用+非 FFI 导出的符号列低一档「疑似死(test-only)」，仍交 LSP。
- `find_dead_symbols命名`：脚本名 `find_dead_symbols.py`，`find_` 表只找候选不判死。
- `仅archive态适用`：符号级子项仅 archive 态跑（死代码需全仓视野，apply 态范围判不准）。
