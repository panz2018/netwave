# Design

## Context

见 proposal.md「Why」。设计约束：openspec delta 不能删/改 Scenario（LL-122），
故 Scenario 删除与 Requirement 压缩走 sync 直改主 spec；闸门落地即进
`pnpm check:meta`，与删除动作必须同笔提交否则自拦；账本退役判据②要求证据
（现存闸门单测用例名或违规样例红）。

## Goals / Non-Goals

**Goals:**

- 新规矩有跑时载体（proposal 判定段、只降不增上限、退役提醒三盏灯）。
- 已被机器强制的文字一次清干净，且清完不会长回。

**Non-Goals:**

- 不追求注释比例归零（新模块合法要写 docs，用比例而非绝对行数）。
- 不实现扫描产出表六条（留 Plan/）。

## Decisions

### 只降不增上限用"工作树对比 HEAD"而非扫描历史最小值

闸门取 `git show HEAD:<file>` 的行数与当前工作树行数比较，当前 > HEAD 即红。
落地后每笔提交被强制 ≤ 父提交，归纳法下与"≤ git 历史最小值"等价，且 O(1)
无历史扫描。注释比例同理：当前全仓注释行数/代码行数 > HEAD 值即红（HEAD 值
取 `git show` 逐文件行数现算，不缓存）。被否方案：扫全历史求最小值（O(n) 且
首跑慢）、基线存 allowlist 文件（多一份要维护的清单，正是本 change 要消灭的）。

### 受管文件集合

governance spec、lessons-learned 账本目录合计（含 INDEX）、`AGENTS.md`、
`openspec/config.yaml`、`CONTRIBUTING.md` 五个绝对行数；全仓注释比例一条。
能力 spec 不在内（功能契约随功能增长，由净增预算管）；`Plan/` 不在内
（AGENTS.md 强制新想法先落 Plan 新文档，上限与之冲突；Plan/ 终态本就是整目录
删除）。注释比例扫描域沿用 `check_comments.py` 的后缀集合与豁免口径。

### `## 机器化判定` 段的"新增"机械判据

取在途 change 的 `specs/**/spec.md` delta 中 `### Requirement:` 标题（ADDED
段内者）+ `git diff` 中账本新增的 `### LL-` 编号。每命中一个，判定段 MUST 有
一行以该名字开头，值为现存命令（`pnpm <script>` 在 package.json 或
`scripts/*.py` 在磁盘）或 `不可机器化：<非空>`。MODIFIED 不占判定行——其语义
增量归净增预算 review 轴。无新增时段内写"无"合法（沿用专家增补空节先例）。

### 三个代码模式检查落 `check_vocab.py` 而非全景表原写的文件

`web_sys::window()`、`#[coverage(off)]`、bench 缺 `black_box` 是源码 grep，
与 `check_vocab.py` 的"绑定边界 grep 闸门"同 I/O 形态；`check_comments.py`
扫注释、`bench_gate.py` 读 criterion 输出，均不符。偏离全景表落点已在此注明
理由（LL-034 波及面同步）。

### 退役提醒闸门的扫描与出口

`check_ll_retire.py` 解析各分片每条 LL 的「复发检测」字段，提取反引号内
`pnpm <cmd>`/`scripts/*.py`/测试文件路径；任一在磁盘或 package.json 存在，
且该条目无 `保留判定：<非空理由>` 行 → 红并报编号。`保留判定` 行的理由真实
性归 review Standards 轴。

### 账本退役映射表（判据②证据=现存闸门单测/命令）

退役 17 条（正文与 INDEX 行同删，不留墓碑）：

| LL     | 去向判据证据                                                           |
| ------ | ---------------------------------------------------------------------- |
| LL-005 | `scripts/check_commands.py` 强制文档命令存在（test_check_commands.py） |
| LL-010 | `scripts/check_py.py` encoding 检查（test_check_py.py）                |
| LL-032 | `check_md.py` STAGE WORD/VERSION TAG/DECISION TAG（test_check_md.py）  |
| LL-015 | `pnpm test:cross` 对拍红即拦布局漂移                                   |
| LL-016 | `pnpm test:cross` 对拍红即拦绑定搬运漂移                               |
| LL-019 | `pnpm test:cross` 触碰 core 后四端不一致即红                           |
| LL-024 | `pnpm test:cross` 改 core 未重建绑定即红                               |
| LL-044 | `pnpm check:rs` clippy `-D warnings` 特性互斥即红                      |
| LL-076 | `check_py.py` single SKIP_DIRS 检查（test_check_py.py）                |
| LL-078 | `scripts/tests/test_offline_guard.py` 钉死拦截点                       |
| LL-088 | `python/tests/test_touchstone_class.py` 钉死 memoryview 行为           |
| LL-102 | `.githooks/pre-commit` 自动跑 check（LL-115 同族）                     |
| LL-104 | `check_proposal.py` guidance 锚点覆盖检查（test_check_proposal.py）    |
| LL-105 | `check_py.py` project scoping 检查（test_check_py.py）                 |
| LL-107 | `scripts/tests/test_repository_import.py` 钉死延迟导入                 |
| LL-113 | `check:py` 绊线测试钉死 guidance 锚点联动                              |
| LL-115 | `.githooks/pre-commit` prepare 自动装 + 钩子强制                       |

保留 6 条（加 `保留判定：<理由>` 行）：LL-101（无闸门强制"验证 clean 真生效"，
test:rs 只是发现场景）、LL-111（profraw 污染无执法者）、LL-028（archive sync
去重属流程语义）、LL-029（许可表 GPL 不开源部分语义）、LL-046/LL-057（度量
纪律语义，CI 命令形态部分已被配置钉死）。

### 删除与闸门同笔提交

tasks.md 顺序：先写全部新闸门与其单测（此时旧文字仍在，但只降不增上限取
HEAD 对比——闸门自身落地那一笔只加 `scripts/` 代码不动受管文档，不触红），
同笔或紧随其后做删除；受管文档首次被触碰的那笔 MUST 同时含删除，使该笔
行数 ≤ HEAD。注释比例检查在组 7 压缩完成的那笔起生效：组 2–4 的 TDD 单测
先落地会临时抬高注释比例，故注释比例档在组 7 压缩那一笔随实现加入
`check_doc_budget.py` 并接入 `check:meta`，组 2 落地时只含绝对行数档
（绝对行数上限不受影响，因组 2–6 不动受管文档）。

对账基线（HEAD 实测，组 2 落地时记录）：governance spec 964、账本合计 1495、
`AGENTS.md` 172、`openspec/config.yaml` 94、`CONTRIBUTING.md` 127。组 5–6 触碰
受管文档时，该笔 MUST 使对应目标 ≤ 上述值；组 2–4 只动 `scripts/`，不触红。

## Risks / Trade-offs

- 只降不增上限会拦住"确需净增的治理文字"：这是设计意图——真要净增由人点名
  放宽（本 change Non-goals 已列能力 spec 不受管）。
- `check_doc_budget.py` 用 `git show` 取 HEAD 内容，干净检出首跑时 HEAD 即
  最新提交，工作树=HEAD 恒绿，不误伤 CI。
- 退役误删风险：6 条保留者已显式标注；人工发现制回滚（账本既有裁决）。
