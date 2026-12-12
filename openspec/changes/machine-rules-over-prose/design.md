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

逐条按 lessons-learned spec 三判据核对后，人工圈定"闸门/测试真拦得住且正文无
闸门管不到的额外纪律"的 9 条先退役（正文与 INDEX 行同删，不留墓碑）。原全景表
"退役 17 条"是初判，逐条实测后大量对不上判据②（见下"未退役"），故收缩为 9：

| LL     | 去向判据证据（现存执法者 + 单测用例名）                                                                                               |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| LL-010 | `check_py.py` encoding 检查：`test_read_text_without_encoding_is_error`、`test_text_open_without_encoding_is_error`                   |
| LL-044 | 编译器 `cargo clippy --workspace -D warnings`（`pnpm check:rs`）：互斥属性写错即编译红                                                |
| LL-054 | `node/test/frequency-unit.test.ts` 读 `FrequencyUnit.GHz`，生成 mjs 丢枚举即红（test:node）                                           |
| LL-078 | `scripts/tests/test_offline_guard.py` 钉死 getaddrinfo 拦截点（每次 pytest 跑）                                                       |
| LL-088 | `python/tests/test_touchstone_class.py` buffer 三件套 + numpy 拒绝用例；用错 API 编译红                                               |
| LL-104 | `check_proposal.py` guidance 锚点覆盖：`test_missing_one_anchor_is_error`                                                             |
| LL-105 | `check_py.py` project scoping：`test_nested_project_without_pytest_table_is_error`、`test_coverage_floor_without_source_is_error`     |
| LL-113 | 绊线测试 `test_anchors_mirrored_in_config_yaml`（check:py 必跑，pre-commit+CI 双兜）                                                  |
| LL-028 | markdownlint MD024（`check:md` 启用）：实测造重复 `### Requirement: dup` 标题即报 MD024 红、退出码 1，正是本坑后果（spec 重复需求块） |

未退役（逐条核对后判据②不成立，留待后续单独议，不在本 change 删）：

- LL-005：复发检测自陈"先记账不上闸"，引用的 `check_artifact_commands.py` 不存在；
  `check_commands.py` 只查 pnpm 脚本名/路径，不查 cargo/openspec 子命令——待落门禁。
- LL-019/LL-024：`test_cross.sh` 自陈"never rebuilds"，只在产物缺失时报错，陈旧
  产物对拍反而通过——机器拦不住，保留。
- LL-032：只门禁化"阶段N/stage/phase"，"方案一二三"讨论代号与日期戳无闸门——规则宽于闸门。
- LL-102/LL-115：核心是不可见空白/过程纪律，连 markdownlint 都不一定抓得到 NBSP；
  pre-commit 钩子无单测证明——属"何时跑闸门"的纪律，保留。
- LL-015/LL-016：布局/零拷贝核心有对拍与 `test_from_data_s_view_is_zero_copy` 拦，
  但"期望值独立计算""maturin 打包/版本配对"细节未门禁化——部分门禁，待定。
- LL-076/LL-107：各只一半被拦（SKIP_DIRS 有闸门、版本解析第二套靠 review；
  `test_repository_import.py` 只钉 `repository.py` 一模块）——部分门禁，待定。
- LL-101/LL-029/LL-046/LL-057：引用的是检测语境不是执法者，保留。
  其中 LL-057 复发检测写"出现 `--fail-under-lines 100` 即红"，但全仓无脚本拦该串——待落门禁。

落地补记：退役提醒闸门实跑标记 9 条（LL-015/016/019/024/029/076/107/111/115——
复发检测引用现存 `pnpm` 脚本、`scripts/*.py` 或测试路径），各按上述"只拦一半"
分析补 `保留判定：<理由>` 行作出口；LL-029 的 `check:meta` 属现存执法者故也被
标记，理由=GPL 混入检测未立项。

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
（账本退役与保留判定行提交后 HEAD 已移动，闸门按当前 HEAD 对比，上列为立案时
快照。）

### sync 直改实测收缩（Plan 初判"九个/27 个"不成立）

逐条核对 governance spec 全部 Requirement 后，正文仍重述闸门判据的只有三个：
「提案工件必带三节」（全量重述 check_proposal 判据，压成意图+指针，删 4 个
重述闸门行为的 Scenario）、「治理脚本覆盖率确定性」（两 Scenario 与正文互抄，
合一）、「代码只写使用信息」（7 类标记明细删除，契约=check_comments 实现+
单测命名，删 8 个重述 Scenario、留 2 个分层判据 Scenario）；账本 spec
「可门禁化条目转 check 脚本」补 `check_ll_retire.py` 指针并删 2 个被闸门承载
的 Scenario。其余候选（文档引用有效性、打勾须机器证据、语言分区、apply
guidance、决定捕获）实测已是"意图+指针+单 Scenario"形态，无压缩空间——
不凑 Plan 初判数字。删除的 Scenario 标题删前逐个 grep 全仓零入链（archive
内的历史副本不算活引用）。

## Risks / Trade-offs

- 只降不增上限会拦住"确需净增的治理文字"：这是设计意图——真要净增由人点名
  放宽（本 change Non-goals 已列能力 spec 不受管）。
- `check_doc_budget.py` 用 `git show` 取 HEAD 内容，干净检出首跑时 HEAD 即
  最新提交，工作树=HEAD 恒绿，不误伤 CI。
- 退役误删风险：6 条保留者已显式标注；人工发现制回滚（账本既有裁决）。
