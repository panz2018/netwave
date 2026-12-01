# Design

## Context

见 proposal.md「Why」。补充设计相关现状：archive 态体检按维度派发 fresh-context
子代理，子代理工具箱只有 grep/读文件/搜文件名，没有引用查询能力；主代理有内置
LSP 引用查询工具，实测对 Rust（rust-analyzer）、TS（tsserver）、Python（Pylance）
三语秒回、零建库。引用查询是「给符号名→返回引用集」的定向查询，不能反向列出全仓
零引用符号。FFI 边界（pyo3/napi/wasm-bindgen）对 LSP 不透明：`python/src/lib.rs`
的 `frequency_units` 包装在 Rust 侧只有少量引用，真实消费者在 Python 侧、LSP 看不见。
根 `pyproject.toml` 的 `[tool.coverage.run].source` 是显式白名单 + `fail_under=100`，
列出的每个 gate 脚本都背 100% 覆盖。

## Goals / Non-Goals

**Goals:**

- 用「AST 批量初筛 + LSP 确认」把符号级死代码检测做快做准，替代子代理读全文。
- 初筛脚本纯只读、可独立单测、三语统一一套引擎。
- 误判可控：FFI/入口自动豁免 + 白名单兜底 + test-only 分档。

**Non-Goals:**

- 不做 CI 闸门（不进 `pnpm check`/`check:meta`）。
- 不改文件级孤儿既有逻辑。
- 不做跨语言 FFI 自动互相索引。

## Decisions

### D1：两段式——AST 初筛 + LSP 确认

初筛脚本用 AST 统计每个公开符号的引用次数，输出「疑似零引用」候选；主代理对候选
逐个跑 LSP 引用查询确认，确认零引用才入报告。备选：纯 AST 直接定论（漏同名巧合、
FFI/动态调用误报，否决）；纯 LSP 全仓扫（引用查询不能反向枚举零引用符号，不可行）。
AST 只负责把候选集缩小到「真正没几个」，LSP 确认成本可忽略，仍比子代理读全文快几个
数量级。

### D2：AST 引擎选 tree-sitter

一个 `tree-sitter` 依赖 + rust/python/typescript 三个 grammar，单脚本解析三语。备选：
各语言原生（Python stdlib `ast` + Rust `syn` cargo bin + TS 编译器 API）——三套实现、
维护面三倍，否决。tree-sitter 是多语言 AST 的事实标准（Serena/graphify 底层皆用）。
代价：本仓第一个非 stdlib 的 scripts/ 依赖，装进根 uv dev 组；`check:outdated` 的
python 组自动覆盖它，无需额外接线。

### D3：候选只取公开符号 + 自动豁免集

候选 = Rust `pub`、TS `export`、Python 非下划线顶层名 + `__all__` 成员。私有符号
（`_` 前缀/非 pub/非 export）不查——ruff/clippy 已报 unused，重复浪费。自动豁免：
带 `#[pyfunction]`/`#[napi]`/`#[wasm_bindgen]` 属性、`__all__`/`__init__.py` 重导出名、
`conftest.py`/`__main__`/测试入口。兜底白名单 `scripts/dead_symbols_allowlist.txt`
（仿 `dead_paths_allowlist.txt`，一行一符号+理由），不复用 dead_paths 那份（语义不同）。

### D4：test-only 分档

脚本把测试目录的引用单独计数。仅测试引用 + 生产无引用 + 非 FFI 导出 → 标「疑似死
(test-only)」低一档，仍交 LSP 确认后入报告。理由：TDD 铁律下每个公开 API 都有测试，
若测试引用一律算活，test-only 死 API 永远隐身——这正是符号级检测最该抓的一类。

### D5：执行归属与触发态

符号级子项由主代理执行（候选初筛 + LSP 确认都需主代理能力），是「按维度派子代理」
的例外；仅 archive 态跑（死代码需全仓视野，apply 态单文件范围判不准）。脚本放
`scripts/find_dead_symbols.py`，`find_` 前缀表「只找候选不判死」，区别于 `check_*` 闸门。

## Risks / Trade-offs

- [AST 引用计数把同名巧合算成「有人用」（假活）] → 初筛只缩候选、LSP 确认兜底；
  假活只是漏报，不会误删。
- [FFI/动态调用符号被误判零引用] → 自动豁免集 + 白名单；且体检只报不删，人工点名才动。
- [tree-sitter grammar 版本与上游漂移] → 装进 uv dev 组受 `check:outdated` 覆盖，
  升级走既有 dependency-upgrade 流程。
- [三语 AST 抽取规则各异，首轮一门语言闭环后扩语言有回归风险] → 每语言各带夹具单测，
  进 coverage source 背 100%，扩语言时新语言先补夹具测试再接入。

## Migration Plan

首轮 Python 闭环（脚本 + 夹具单测 + LSP 确认跑通、验证误判率）→ 扩 Rust → 扩 TS →
三语齐备 + spec delta sync。回滚：脚本不进 CI，删除脚本/白名单/pyproject 两处改动即
完全回退，无数据迁移。

## Open Questions

（无——范围、引擎、豁免、触发态、执行归属均已在 proposal「已定裁决」拍板。）
