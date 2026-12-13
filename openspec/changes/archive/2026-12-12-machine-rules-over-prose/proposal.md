# Proposal

## Why

治理文本自身已成漂移与膨胀的主源：governance spec 964 行、账本 1495 行/88 条，
近 21 天改动最多的文件全是治理文档而非产品代码。已拍板新规矩「凡能被脚本、
闸门、CI 步骤或工具参数强制的行为，禁止写成常驻文字」，但规矩本身还没有机器
载体，且大量已被闸门强制的文字仍留在 spec 与账本里——不删不清，膨胀继续。

## What Changes

- governance spec「元规则 最小规则原则」新增两个 Scenario：能机器拦的禁写成
  文字（新增 Requirement/账本条目 MUST 在 proposal 附 `## 机器化判定` 行）；
  治理文字只降不增（四个治理文件行数与全仓注释比例超过 HEAD 值即红，由新
  `scripts/check_doc_budget.py` 强制）。
- governance spec「元规则 教学式文档与类型标注」补判据：重述签名或名字的文字
  不构成 docs。
- lessons-learned spec「被纠正即登记」替换执法句：无同类条目时禁止直接新增
  文字——先判能否门禁化，落不了闸门才向人请示，请示时 MUST 按净增预算同时
  给出本次可退役的既有条目。
- 新增闸门（一律 exit 1，无警告模式）：`check_doc_budget.py`（只降不增上限）、
  `check_ll_retire.py`（复发检测引用现存命令且无 `保留判定` 行的账本条目即红）。
- 扩现有闸门：`check_proposal.py`（`## 机器化判定` 段逐条对名）、
  `check_ci.py`（四个 CI 步骤模式检查）、`check_verbs.py`（napi usize/isize）、
  `check_vocab.py`（三个代码模式检查：wasm cfg `web_sys::window()`、
  `#[coverage(off)]`、bench 缺 `black_box`）。
- **BREAKING** 删除过时文字：账本退役逐条核对后人工圈定的 9 条（判据②证据见
  design.md 映射表）；governance spec 逐条实测后收缩为三个"已由脚本强制"
  的 Requirement 压成一句+指针、删 13 个纯叙述 Scenario（其余候选实测已是
  意图+指针形态，不凑 Plan 初判的九个/27 个；删前逐个 grep 旧锚点零入链，
  结论见 design.md）；「代码只写使用信息」的 7 类被禁标记明细删除，契约改由
  `scripts/tests/test_check_comments.py` 命名用例充当；AGENTS.md/config.yaml/
  CONTRIBUTING/子 README 重述压缩。Scenario 删除与改名按先例走 sync 直改主
  spec，不进 delta。
- 源码注释精简：删复述签名型注释（约 −25%），保留 why 型。
- 删除与闸门同一笔提交落地：不存在"闸门已装、文字未删"的中间窗口。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `project-governance`: 「元规则 最小规则原则」与「元规则 教学式文档与类型
  标注」MODIFIED delta（保留全部既有 Scenario，新增正文句与 Scenario）。
  三个 Requirement 压缩与 13 个 Scenario 删除走 sync 直改主 spec——delta 不支持
  删 Scenario（LL-122），按先例 `2026-11-29`/`slim-governance-prose` 执行。
- `lessons-learned`: 「被纠正即登记」MODIFIED delta（保留两个 Scenario 标题，
  改写正文与 THEN）。

## Impact

- 新增：`scripts/check_doc_budget.py`、`scripts/check_ll_retire.py` 及各自
  fixture 单测。修改：`scripts/check_proposal.py`、`scripts/check_ci.py`、
  `scripts/check_verbs.py`、`scripts/check_vocab.py` 及对应单测、
  `package.json`（`check:meta` 聚合）、`CONTRIBUTING.md`。
- 文档：`openspec/specs/project-governance/spec.md`、
  `openspec/specs/lessons-learned/spec.md` 与账本各分片及 `INDEX.md`、
  `AGENTS.md`、`openspec/config.yaml`、子 README。
- 源码注释：core/python/node/browser 各 `src/`。
- 本 change 自身 proposal 含 `## 机器化判定` 段（自我执法）。
- 无产品代码逻辑、无公开 API、无数据布局改动；新增 `scripts/` 代码由铁律七
  的 100% 覆盖义务约束，fixture 单测满足。

## Non-goals

- 不为"对话中自造代号"建闸门或新增账本条目——文件闸门管不到对话，命名规矩
  已有 LL-075 覆盖；上下文瘦身本身即防线，瘦完再犯才谈。
- 不执行扫描产出表六条（容差字面量/skrf-in-CI/golden 入库/rf 前缀/编号范围/
  分片行数）——留 `Plan/` 待后续立项。
- 不改能力 spec（dependency-upgrade 等）的净增口径——功能契约随功能增长，
  由既有净增预算管。
- 不重命名「元规则 提案工件必带三节」——`## 机器化判定` 段挂在「最小规则
  原则」新 Scenario 上，避免锚点改名波及。
- 不放宽 proposal 既有四节税与 `验证:` 要求；不恢复已退役的体检/双代理仪式。
- 不动 `openspec/changes/**`（归档冻结）。

## Prior art

- 本仓 commit `8907ebb`：`--cov-report=term-missing` 一行参数替代散文规则，
  本 change 的判据原型。
- `scripts/check_tasks.py`——退出码裁判、零豁免、归档不回溯的闸门形态先例。
- `openspec/changes/archive/2026-12-07-slim-governance-prose/`——"闸门收缩
  元规则 + sync 直改主 spec 删 Scenario"的同型处理先例。
- 无外部现成方案（文档行数棘轮属本仓治理定制）。

## 专家增补

- 只降不增上限用"工作树对比 HEAD"实现而非扫描 git 历史最小值：闸门落地后
  每笔提交被强制 ≤ 父提交，归纳法下"≤ HEAD"与"≤ 历史最小值"等价，且 O(1)
  无历史扫描——见 `scripts/check_doc_budget.py` docstring 与 design.md。
- `## 机器化判定` 的"新增"机械判据取 delta 中 ADDED Requirement 标题 + diff
  中新增 `### LL-` 编号，MODIFIED 不占判定行（MODIFIED 的语义增量归净增
  预算 review 轴）——`scripts/check_proposal.py`。
- `web_sys::window()`/`#[coverage(off)]`/`black_box` 三个代码模式检查落
  `scripts/check_vocab.py`（grep 闸门家族）而非全景表原写的
  `check_comments.py`/`bench_gate.py`——前两者扫注释、后者读 criterion 输出，
  均与代码模式 grep 的 I/O 不符；理由见 design.md。

## 机器化判定

本 change 无 ADDED Requirement、无新增账本条目（全部为 MODIFIED 与删除），
判定段值为：无。

## 已定裁决

- `机器优先于散文`：新规矩并入「元规则 最小规则原则」，不新开 Requirement
  （用户"其他可以"确认 Q1）。
- `机器化判定逐条对名`：proposal 新必填段，新增几条规矩就有几行，开头写
  条目名，闸门逐条核对；无新增时写"无"合法（用户确认 Q1 推荐 A）。
- `不可机器化唯一出口`：只认 `不可机器化：<非空理由>` 前缀；"可门禁化"后
  无现存命令即红（用户确认 Q3 推荐 A）。
- `注释明细以测试名为契约`：7 类被禁标记明细删除，每条类别 MUST 有对应
  `scripts/tests/test_check_comments.py` 命名用例（用户确认 Q4）。
- `重述签名不算docs`：「教学式文档」补判据（用户确认 Q5）。
- `一律报错不警告`：所有新闸门 exit 1（用户原话"警告等于杀也没说，有问题
  直接失败，直接报错，才能处理"）。
- `只降不增上限管五文件与注释比例`：governance spec、账本合计、AGENTS.md、
  config.yaml、CONTRIBUTING.md + 全仓注释比例；上限=git log 历史最小值，
  "只能降低不能增加"（用户原话"新改的行数永远在git log中是最小的值"；
  注释纳入因用户"省得你觉着无法写到文本中就往代码中瞎写"）。
- `删除与闸门同笔提交`：不存在中间窗口（用户确认 Q4 选 A）。
- `登记先根治后请示`：「被纠正即登记」的"无同类则 MUST 新增条目"替换为
  "先判能否脚本/参数根治，落不了闸门才向人请示"（用户"如何修改这条规矩，
  禁止这么胡来"）。
- `请示配对退役`：请示时必须同时给出本次可退役的既有条目，按净增预算
  一进一出配对（用户原话"请示的同时需要给出那段文字可以退役啦，从而保证
  文字不会无限膨胀"）。
- `账本退役逐条核对`：原"退役 17 条"是初判，逐条按三判据实测后大量对不上判据②
  （引用不存在的脚本、或执法者只拦一半）。人工圈定"闸门/测试真拦得住且正文无
  闸门管不到的额外纪律"的 9 条先退役（LL-010/028/044/054/078/088/104/105/113，
  LL-028 经造重复标题实测 MD024 拦得住），其余留待逐条议（用户"哪几项确认
  可以直接删除的列出来"→"清理这些吧"、"删除它"）。
  映射表与未退役理由见 design.md。
- `保留判定行出口`：保留条目加 `保留判定：<理由>` 行作退役闸门出口，理由
  归 review 核真实性（用户确认 Q2 推荐 A）。
- `八个模式检查`：CI 步骤缺 shell: bash/缺 mkdir/缺 GITHUB_TOKEN/路径 regex
  单反斜杠、napi usize、wasm window()、coverage(off)、bench black_box。
- `单change承载`：加规矩+删过时文字一个 change（用户原话"这么简单的任务，
  为啥要拆成两个change"）。
- `命名问题零新增`：不建代号闸门、不新增账本条目，引用 LL-075（用户纠正
  "明明都已经写好啦，只需要加强"与"你建markdown闸门有用吗，会管对话吗"）。
