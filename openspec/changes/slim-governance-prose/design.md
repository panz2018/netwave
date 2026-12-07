# Design

## 方法：收缩 = 删复述留指针，不改被复述的脚本

本 change 全程只动文档与账本，**零脚本改动**。收缩的机械模式统一为：

1. 保留 Requirement 标题与一句"为什么需要这条规则"（存在理由）。
2. 删除正文里复述脚本行为的部分（扫描域枚举、判定步骤、Scenario 里逐条重述
   脚本逻辑的段落）。
3. 结尾统一一句"判定细节以 `scripts/check_Y.py` 实现为唯一真相源，本 spec 不重述"。

收缩对象（governance spec 元规则段，已被闸门全量强制者）：
「apply guidance 收尾覆盖门禁」「决定捕获进 change」「文档引用有效性机器闸门」
「打勾须机器证据」「语言分区机器闸门」。判据：这些条的正文 90% 在描述脚本
行为，正是「元规则 代码为唯一真相源」要删的复述。**不动**「治理脚本覆盖率
确定性」（其 tmp_path 纪律属语义约束，非纯脚本复述）与铁律一~十五（产品契约）。

## delta 形态：删 Scenario 走 sync 直改主 spec（复用改名先例）

实测 `openspec validate`（strict 与非 strict 同口径）：MODIFIED 整块替换但
**禁止丢弃主 spec 既有 Scenario 标题**，报错形如
`omits scenario(s) the current spec still has`；同名 REMOVED+ADDED 被直接拒绝，
报错形如 `Requirement present in both ADDED and REMOVED`。故"保留 Requirement、
删其 Scenario"无法用 delta 表达。

本仓既有先例已定处理方式——archive `2026-11-29-rewrite-stale-narration` §2
「scenario 标题改名（apply 态 sync 直改主 spec，不进 delta）」与
`2026-11-28-gate-dead-path-references` 任务 5.7「delta 不支持 Scenario 改名，
故留到归档后执行；改前已实测该标题无入站锚点引用」。本 change 沿用同一形态：

- **进 delta**：仅「元规则 规则生命周期」并入净增预算——保留全部既有 Scenario、
  新增「净增须附预算」一条，MODIFIED 合法。
- **不进 delta，sync 期直改主 spec**：5 条闸门类元规则收缩（删 Scenario）与
  lessons-learned「账本条目退役」改写（删旧 Scenario「未经确认不得退役」）。
  每条改前 MUST grep 全仓活文档确认被删 Scenario 的锚点零入链，改后跑
  `pnpm check:md`；任务行登记在 tasks.md，验证命令为 `pnpm check:md`。

## 净增预算落点

并入既有「元规则 规则生命周期」的"归层路由/退役判据"清单，新增一个
"净增预算"子项，不新开 Requirement——这条规则第一次生效即靠合并自证可行。
范围限 governance spec 与 lessons-learned 账本新增；能力 spec 随功能净增豁免。

## LL 退役：agent 按三判据操刀，人工发现制

执行主体从"人逐条确认"改为 agent 按判据自主删除 + design.md 留映射表。
候选预分类（apply 期逐条附证据后定稿，下表为分析非结论）：

- **判据 1（已铁律化/契约化）**：`LL-072`（正文自述"铁律一 rationale"，结论已在
  governance 铁律一）、`LL-121`（散文抄机器清单必漂移，结论已并入 governance
  「代码为唯一真相源」）。退役前核对 spec 是否缺细节，缺则先并入 rationale。
- **判据 2（已门禁化）**：凡"复发检测方式"写明某 `check_*.py` 命令、且该脚本
  单测覆盖此规则者。证据引用单测用例名（如 `scripts/tests/test_check_proposal.py`
  内对应用例），免现场手造样例。apply 期逐条 grep 单测确认覆盖后定稿。
- **判据 3（一次性事实失效）**：仅对已淘汰工具版本/已消失环境有效者。容器/CI
  平台类坑 MUST NOT 归此类（等价环境必复发）。

无行数指标：满足判据的删，不满足的留。孤儿索引行（INDEX 有行、分片正文已被
此前 change 删过）按同判据一并清。

### LL→去向映射表（apply 定稿，2026-12-06）

| LL     | 判据 | 去向（spec 锚点 / 闸门命令+单测用例名 / 废止）                                          | 证据                                                                                                                                        |
| ------ | ---- | --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| LL-106 | 1+2  | governance spec「元规则 语言分区机器闸门」+ `scripts/check_comments.py`                 | 单测 `test_cjk_in_run_step_body_is_red`（test_check_comments.py）                                                                           |
| LL-110 | 1+2  | governance spec「元规则 决定捕获进 change」+ `scripts/check_proposal.py`                | 单测 `test_decision_section_missing_is_error` 等 7 例（test_check_proposal.py）                                                             |
| LL-116 | 1    | governance spec「元规则 治理脚本覆盖率确定性」（细节已在正文，无缺口需并）+ CI 干净检出 | 该 Requirement 正文含同名反例锚点，覆盖度逐点比对无缺                                                                                       |
| LL-117 | 2    | `scripts/check_proposal.py` 基线推导                                                    | 单测 `test_change_baseline_uses_first_commit_parent` 等 5 例（test_check_proposal.py）                                                      |
| LL-120 | 2    | `scripts/check_tasks.py` 极大命令集去重（自身跳过）                                     | 单测 `test_self_check_command_skipped_without_error`、`test_maximal_commands_drops_covered_and_keeps_first_of_equal`（test_check_tasks.py） |

不退役留档（判据不成立，防下轮重复评估）：LL-032（无专属闸门单测，降级
"待落门禁"）；LL-072（铁律一 rationale 本体，非复述）；LL-121（被 governance
spec「代码为唯一真相源」正文指名，断链风险）；LL-010/LL-104/LL-115（有入站
引用，删行断链）。

## AGENTS.md 判据驱动豁免

「不确定必须问」加一句：既有 spec/账本已写明判据的批量治理动作，agent 直接
执行并留痕，不属"必须问人"范围；无判据覆盖的语义决策（改铁律、改公开 API、
改数据布局、许可变更、删未完成任务）仍问人。这是"已定裁决=已获授权"的延伸。

## Plan/ 处理

本 change 结论落 specs，不落 Plan/。Plan/ 承载未完成任务，**不删任何未完成
条目**；仅当 Plan/ 存在与本 change 完全重复的已完成章节才删，逐条核对。

## 回滚面

纯文档删除，git revert 单 change 即全量还原；账本退役靠 design.md 映射表 +
git log 追溯，人工发现误退按发现制回滚单条。
