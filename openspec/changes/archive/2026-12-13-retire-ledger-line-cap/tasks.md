# Tasks

## 1. spec 修订（lessons-learned delta 应用进主 spec）

- [x] 1.1 `删单文件行数阈值`：把「账本为坑与实现决策的唯一汇集地」MODIFIED delta 应用进主 spec——删「（`ci.md`/…/`workflow.md`，单文件 SHOULD ≤50 行）」括号枚举，「按 scope 分片为小文件」直接接「+ `INDEX.md` 一行一条索引」，唯一 Scenario「条目格式完整」原样保留 验证: `pnpm check:md`
- [x] 1.2 `删分片文件名枚举`：确认改后正文无残留文件名枚举与行数阈值，「按 scope 分片」约定保留 验证: `! grep -rn "SHOULD ≤50" openspec/specs/lessons-learned/spec.md`
- [x] 1.3 `开 change 承载`：本 change 即 spec 编辑与全部裁决的载体，Plan 清理任务（第 2 组）随本 change 执行 验证: `test -f openspec/changes/retire-ledger-line-cap/proposal.md`
- [x] 1.4 `不加 doc_budget 指针`：确认改后 lessons-learned spec 无 `check_doc_budget.py` 指针新增（governance spec 已拥有棘轮规则） 验证: `! grep -rn "check_doc_budget" openspec/specs/lessons-learned/spec.md`
- [x] 1.5 改后跑账本对账闸门，确认 INDEX 与分片一致性不受影响（本 change 不触 INDEX） 验证: `python3 scripts/check_ll_refs.py`

## 2. Plan/ 清理（scratch 区直接编辑）

- [x] 2.1 `债务一只删指针`：`Plan/总体计划.md`「Network」条目删错误指针「（见 project-governance 铁律十五）」，保留「数据状态类唯一为 `Touchstone`」设计约束句 验证: `! grep -rn "铁律十五" Plan/总体计划.md`
- [x] 2.2 `候选迁目标体例`：`Plan/测试规划.md`「下期任务清单」追加三条 oracle/CI 候选（阅卷脚本无字面量容差/主 CI 测试步骤零 skrf/golden `.bin` 不入 git），目标体例无序列表项、铁律编号内联、保留落点脚本 验证: `grep -c "check_tol\|check_ci" Plan/测试规划.md`
- [x] 2.3 `候选迁目标体例`：`Plan/总体计划.md`「待办 / 待核实」追加两条治理候选（core 类型无 `rf` 前缀/裸 50Ω、文档禁写铁律编号区间），`- [ ]` 勾体例 验证: `grep -c "check_domain" Plan/总体计划.md`
- [x] 2.4 `候选四先修判据`：core 域命名候选条目写明「先修判据（排除 Touchstone Option Line R 缺省值 `50.0` 与注释 RF 字样误报）再上门禁」，不照抄原 grep 验证: `grep -c "先修判据" Plan/总体计划.md`
- [x] 2.5 `普查结题`：`Plan/总体计划.md`「待办 / 待核实」记一句参数化防线普查已实测无新发现（`term-missing` 已在、`coverage_gate.py` 打印缺失行号、CI 无 quiet、vitest 无定制 reporters），不作开放待办 验证: `grep -c "参数化防线普查" Plan/总体计划.md`
- [x] 2.6 `候选落现有文档`：`Plan/测试规划.md` 测试分层总览表 `tol_rel` 改 `core_tol`（全文件 grep 确认无其他 `tol_rel` 残留） 验证: `! grep -rn "tol_rel" Plan/测试规划.md`
- [x] 2.7 `候选落现有文档`：删除 `Plan/根治文档漂移-瘦身与防复发.md`（删前全仓 grep 确认零活引用，实测仅归档 change tasks.md 提及） 验证: `test ! -f Plan/根治文档漂移-瘦身与防复发.md`

## 3. 收尾（apply guidance 锚点逐条覆盖）

- [x] 3.1 `Plan/`：本 change 完成的任务在 Plan/ 中无残留已完成章节（候选迁入即承载，源文件已删），逐条核对未误伤其他未完成任务行 验证: `pnpm check:md`
- [x] 3.2 `旧名清零`：本 change 无改名/移动/删除的公开符号；删除文件 `Plan/根治文档漂移-瘦身与防复发.md` 的散文引用已核对零残留 验证: `pnpm check`
- [x] 3.3 `引用归位`：删除文件清单 = `Plan/根治文档漂移-瘦身与防复发.md`，其散文引用全仓 grep 已确认零活引用（归档 change 提及属冻结历史） 验证: `pnpm check:meta`
- [x] 3.4 `迟到追加`：apply 中途若有新拍板，当场追加进 proposal.md「已定裁决」段并补对应任务行；收尾复查每个关键词载体任务已打勾 验证: `python3 scripts/check_proposal.py`
- [x] 3.5 三轴 review：按 governance spec「元规则 review 三轴」（Standards/Spec/Lessons）对照本 change 工件审实现 diff，diff 文件集逐文件对上 tasks.md，硬伤清零 验证: `pnpm check`
- [x] 3.6 `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec「apply 末尾体检与升级预授权」消化所报 LAG 至 SUMMARY 归零，消化后复跑至退出码 0 验证: `pnpm check:outdated`
