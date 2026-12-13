# Design

## Context

动机见 proposal.md「Why」。本 design 只记实现层决策与实测证据。

实测证据（2026-12-13，本会话）：

- 账本分片现状：`workflow.md` 412 行/25 条、`ci.md` 401 行/25 条、
  `core.md` 119 行/10 条、`python.md` 84 行/7 条、`docs.md` 67 行/5 条、
  `typescript.md` 61 行/6 条、`oracle.md` 11 行/1 条；每条平均 10–16 行。
- `INDEX.md` 87 行、79 条 LL 一行一条，与分片条目数对账一致
  （`check_ll_refs.py` 绿）。
- 「单文件 SHOULD ≤50 行」无任何闸门执法：`check_doc_budget.py` 对账本的
  口径是**分片行数合计** vs HEAD（总和棘轮），无单文件检查；
  `check_ll_retire.py` 管退役提醒，不管行数。
- spec 第 15 行分片枚举列六个文件名（ci/core/python/typescript/docs/workflow），
  实际目录另有 `oracle.md`（提交 `5458132` 加入）——枚举已漂移。
- 50 行阈值出处：`2026-09-27-docs-audience-split/design.md` 决策 1，目的是
  「AI 先扫 INDEX（永远便宜）再按需打开分片」+ 防单文件 ledger.md 长成巨型
  文件。INDEX 机制已达成检索便宜目标；防巨型文件目标由总和棘轮承担。

## Goals / Non-Goals

**Goals:**

- 删除 lessons-learned spec 的死文字（单文件行数阈值 + 分片文件名枚举），
  保留「按 scope 分片」约定与其余正文。
- Plan/ 清理：两处指针/名字纠正、六条扫描候选迁入对应文档、源文件删除。

**Non-Goals:**

- 不拆 `workflow.md`/`ci.md` 分片、不退役任何 LL 条目（用户点名暂不处理）。
- 不落任何新闸门脚本。
- 不给 lessons-learned spec 加 `check_doc_budget.py` 指针（governance spec
  「元规则 最小规则原则」已拥有棘轮规则，账本侧再加即复述）。

## Decisions

### delta 形态：MODIFIED 合法，不走 sync 直改

本改动是纯正文收缩（删一句阈值 + 删文件名枚举），保留该 Requirement 唯一
现存 Scenario「条目格式完整」的标题与 THEN 不变。openspec delta 的限制是
**禁止丢弃主 spec 既有 Scenario 标题**（LL-122），本改动不触任何 Scenario，
故 MODIFIED delta 合法——与先例 `2026-12-12-machine-rules-over-prose`
「被纠正即登记」（保 Scenario 标题、改写正文与 THEN）同形态。无需 sync
直改主 spec，apply 期把 delta 应用进主 spec 即可。

被否方案：sync 直改（先例 `slim-governance-prose` 用于删 Scenario 场景）——
本改动不删 Scenario，用 sync 直改反而绕开 delta 生命周期、丢失可追溯性。

### 收缩后正文措辞

删「（`ci.md`/`core.md`/`python.md`/`typescript.md`/`docs.md`/`workflow.md`，
单文件 SHOULD ≤50 行）」整段括号枚举，「按 scope 分片为小文件」后直接接
「+ `INDEX.md` 一行一条索引」。分片约定由「scope 名即分片文件名」隐含
（INDEX 的 scope 列与分片文件名一一对应，现状即如此），不新增解释句——
最小规则原则：能由现有机制表达的不写散文。

### Plan 候选迁移格式

六条候选迁为目标文档体例的任务条目（`测试规划.md` 用无序列表项、
`总体计划.md` 用 `- [ ]` 勾），每条保留可执行核心（拦什么 + 落点脚本），
铁律编号内联提及，删源表格的「现属」独立列（与内联铁律重复）。候选④
（core 域命名）写成「先修判据（排除 Touchstone Option Line R 缺省值与
注释中 RF 字样误报）再上门禁」，不照抄原 grep 判据。

### 普查任务结题

参数化防线普查本会话已实测：`pyproject.toml` 两处 `--cov-report=term-missing`
已在、`coverage_gate.py` 失败时打印缺失行号、`ci.yml` 无 quiet 参数、vitest
各配置无定制 reporters——无新发现。在 `总体计划.md`「待办 / 待核实」记一句
结题，不作开放待办勾选项。

## Risks / Trade-offs

- [删阈值后账本分片继续增长无单文件约束] → 既有防线已覆盖：总和棘轮
  （`check_doc_budget.py`）拦账本总量增长、净增预算（governance spec
  「元规则 规则生命周期」）拦新增条目、退役机制（`check_ll_retire.py` +
  三判据）促收缩。单文件阈值本就无执法，删除不削弱任何现有防线。
- [删文件名枚举后新 scope 分片无清单可依] → 分片约定「scope 名即文件名」
  由 INDEX 的 scope 列承载（现状即一一对应），新 scope 加文件 + INDEX 一行
  即成立，无需 spec 清单。枚举已证明会漂移（漏 `oracle.md`）。
- [Plan 候选迁移丢失源表格上下文] → 源文件 `Plan/根治文档漂移-瘦身与防复发.md`
  删除前全仓 grep 确认零活引用（实测仅归档 change tasks.md 提及，冻结历史）；
  迁移条目保留可执行核心，完整论证在归档 change
  `2026-12-12-machine-rules-over-prose` 与 git log。
