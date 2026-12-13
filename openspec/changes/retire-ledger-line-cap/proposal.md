# Proposal

## Why

lessons-learned spec「账本为坑与实现决策的唯一汇集地」写有「单文件 SHOULD
≤50 行」与六个分片文件名枚举。实测该阈值从未被任何闸门执法（纯 SHOULD），
且结构性不可行：每条 LL 平均 10–16 行，`workflow.md`/`ci.md` 各 25 条已长成
401/412 行（超阈值 8 倍），要守 ≤50 行须把单个 scope 拆成约 8 个子分片、
打碎 scope 概念。阈值的设计目的（AI 先扫 INDEX 再按需打开分片，检索便宜）
已由 `INDEX.md`（87 行、一行一条、永远便宜）达成，与分片大小无关。文件名
枚举同样已漂移——spec 列六个分片，实际目录还有 `oracle.md`（清单漏列），
正是「文档复述文件清单必漂移」的现行案例。账本收缩的真实执法者是
`check_doc_budget.py` 的总和棘轮（分片行数合计 vs HEAD）+ 净增预算 +
退役机制，单文件阈值既无执法又与只增账本结构冲突。按 governance spec
「元规则 最小规则原则」（能机器拦的禁写成文字、治理文字只降不增），
这条死文字应删除。

## What Changes

- **BREAKING**（治理契约收缩）lessons-learned spec「账本为坑与实现决策的
  唯一汇集地」删除「单文件 SHOULD ≤50 行」与分片文件名枚举，保留「按 scope
  分片」约定与其余正文（INDEX 入口、四要素、检索顺序）。账本收缩职能由既有
  总和棘轮 + 净增预算 + 退役机制承担，不新增任何规则。
- 该改动为纯正文收缩、保留唯一现存 Scenario「条目格式完整」标题与 THEN，
  MODIFIED delta 合法（先例 `2026-12-12-machine-rules-over-prose`「被纠正即
  登记」同形态：保 Scenario 标题、改写正文），走 delta → apply 期应用进主
  spec，无需 sync 直改。
- Plan/ 清理（scratch 区直接编辑，随本 change 执行）：
  - `Plan/总体计划.md`「Network」条目删除错误指针「（见 project-governance
    铁律十五）」——「数据状态类唯一为 `Touchstone`」规则原住已删除的
    api-contract spec，铁律十五讲的是 fromX 工厂；保留该设计约束句本身
    （LL-090：Plan 名字与约束是未来接口提案）。
  - `Plan/测试规划.md` 测试分层总览表 `tol_rel` 改 `core_tol`（与 manifest
    实际键名、`compare_cross.py` 实读、同文件既有表述一致）。
  - `Plan/根治文档漂移-瘦身与防复发.md` 的待门禁化扫描候选迁入对应 Plan
    文档后整文件删除：oracle/CI 类三条（阅卷容差、CI 零 skrf、golden 不入库）
    → `Plan/测试规划.md`「下期任务清单」；治理类两条（core 域命名、铁律编号
    区间）→ `Plan/总体计划.md`「待办 / 待核实」；参数化防线普查已实测无新
    发现，结题记一句不作开放待办。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `lessons-learned`: 「账本为坑与实现决策的唯一汇集地」MODIFIED delta（删
  单文件行数阈值与分片文件名枚举，保留唯一现存 Scenario「条目格式完整」
  标题与 THEN，正文收缩）。纯正文改写、不删 Scenario，MODIFIED 合法，
  apply 期应用进主 spec。

## Impact

- 修改：`openspec/specs/lessons-learned/spec.md`（一处 Requirement 正文）。
- 修改：`Plan/总体计划.md`、`Plan/测试规划.md`（指针与名字纠正、候选迁入）。
- 删除：`Plan/根治文档漂移-瘦身与防复发.md`（内容迁出后整文件删除；不在
  `Plan/README.md` 表内，全仓无活引用）。
- 无产品代码、无公开 API、无数据布局改动；无新增脚本或闸门。

## Non-goals

- 不处理账本分片行数现状（`workflow.md`/`ci.md` 超 50 行）——用户已点名
  「暂时不用处理」，本 change 只删阈值文字，不拆片、不退役条目。
- 不为六条扫描候选落任何闸门脚本（`check_tol.py`/`check_domain.py` 等）——
  只把候选迁入 Plan 待后续立项，闸门实现属未来独立 change。
- 不新增 lessons-learned spec 对 `check_doc_budget.py` 的指针——governance
  spec「元规则 最小规则原则」已拥有只降不增规则与执法者，账本侧再加即复述。
- 不动 governance spec、不动其他能力 spec、不动账本条目正文与 INDEX。
- 不 commit（等用户点名）。

## Prior art

- 本仓 change `2026-12-12-machine-rules-over-prose`
  （`openspec/changes/archive/2026-12-12-machine-rules-over-prose/`）：
  「治理文字只降不增」棘轮 + Scenario 删除走 sync 直改主 spec 的同型先例。
- 本仓 change `2026-09-27-docs-audience-split`
  （`openspec/changes/archive/2026-09-27-docs-audience-split/design.md`）：
  50 行阈值的原始设计意图（INDEX 永远便宜、分片防巨型文件）出处，本 change
  论证该意图已由 INDEX 达成。
- governance spec「元规则 最小规则原则」
  （`openspec/specs/project-governance/spec.md`）：能机器拦的禁写成文字、
  治理文字只降不增——本 change 删死文字的判据来源。
- 无外部现成方案（账本分片行数治理属本仓定制）。

## 专家增补

- 删阈值时须同步核对 `INDEX.md` 与分片的一致性不受影响——本 change 只动
  spec 正文一句，不触 INDEX，但 apply 后应跑 `python3 scripts/check_ll_refs.py`
  确认 INDEX 与分片对账仍绿（该闸门已存在，无需新增）。
- `Plan/测试规划.md` 的 `tol_rel`→`core_tol` 纠正须全文件 grep 确认无其他
  `tol_rel` 残留（实测仅测试分层总览表一处），避免改一半。
- 删除 `Plan/根治文档漂移-瘦身与防复发.md` 前须全仓 grep 其散文引用
  （实测仅归档 change tasks.md 提及，属冻结历史），确认零活引用再删。

## 已定裁决

- `删单文件行数阈值`：lessons-learned spec 删「单文件 SHOULD ≤50 行」，
  账本收缩交给既有总和棘轮 + 净增预算 + 退役机制（grilling Q1）。
- `删分片文件名枚举`：同句删六个分片文件名枚举（已漏 `oracle.md`，证明
  枚举必漂移），留「按 scope 分片」约定（grilling Q2）。
- `候选落现有文档`：六条扫描候选中 oracle/CI 三条迁
  `Plan/测试规划.md`「下期任务清单」、治理两条迁 `Plan/总体计划.md`
  「待办 / 待核实」，不新开 Plan 文件（grilling Q3）。
- `债务一只删指针`：`Plan/总体计划.md`「数据状态类唯一为 `Touchstone`」
  保留，只删错误指针「（见 project-governance 铁律十五）」（grilling Q4）。
- `开 change 承载`：本改动开 change `retire-ledger-line-cap` 承载 spec
  编辑与全部裁决，Plan 清理列入 tasks.md（grilling Q5/Q9）。
- `候选迁目标体例`：六条候选迁为目标文档体例的任务条目，保留可执行核心
  （拦什么 + 落点脚本），铁律编号内联，删「现属」列（grilling Q6）。
- `普查结题`：参数化防线普查已实测无新发现，结题记一句，不作开放待办
  （grilling Q7）。
- `候选四先修判据`：core 域命名候选写成「先修判据（排除规范缺省值与注释
  误报）再上门禁」，不照抄原 grep（grilling Q8）。
- `不加 doc_budget 指针`：lessons-learned spec 不加 `check_doc_budget.py`
  指针（governance spec 已拥有棘轮规则，再加即复述）（第二轮默认）。

## 机器化判定

无
