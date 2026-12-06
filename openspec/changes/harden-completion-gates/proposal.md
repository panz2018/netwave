# Proposal

## Why

被审会话 `0240d670` 实证：智能体在 tasks.md 打勾并汇报"已完成"，但 `验证: none`
任务零命令可复跑、findings 文件零正文照样 `verdict: approved`——打勾与实作之间
零机械绑定（双层橡皮章）。同期两次体检（`Plan/体检-2026-12-04.md`、
`Plan/体检-2026-12-05.md`）又实证同族病：散文复制机器拥有的清单必漂移
（LL-104 锚点枚举、ci-matrix 覆盖率范围枚举、scripts/README 报告枚举、
`config.yaml` `rules.tasks` 锚点枚举四处活体实例）。判卷器自身还有已发生的
递归事故（LL-120：task 6.8 验证命令写 `pnpm check:tasks`），账本只有文字规矩
没有闸门。散文 MUST 已被实证拦不住，有效修法只有外部确定性验证（调研结论见
`Plan/根治虚假完成声明-2026-12-03.md` §三）。

## What Changes

- `scripts/check_tasks.py` 复跑验证命令改为**极大命令集**机制：收集全部 `验证:`
  命令 → 按 package.json 脚本图展开嵌套（`pnpm check` 自动含 `check:meta` 等）→
  被其他待跑命令覆盖者删除 → 极大命令各跑一遍；验证命令指向判卷器自身
  （`check_tasks.py` / `pnpm check:tasks`）时从列表去重跳过、不报错不递归
  （LL-120 落闸门）；极大命令失败则被它覆盖的任务全部判未完成并在报错中写明
  断在哪一段。
- **BREAKING**（对 change 起草者）：禁 `验证: none`——所有任务 MUST 带可复跑
  验证命令（判定型改写为产物存在性 + `grep -c` 逐维标题计数）；
  `verdict: approved` 的 findings 正文按任务类型分级校验（普通 ≥1 行结论，
  体检类须全部维度标题 + 逐维结论行），零正文即红。
- `.githooks/pre-commit` 新增归档 commit 校验：检测到含 `openspec/changes/archive/`
  目录移动的 commit，校验该归档目录 `.findings/` 含体检任务的逐维标题 findings，
  缺即拒绝 commit 并附精确补救命令；health-check spec"零发现不落
  `Plan/体检-*.md`"规则不动。
- `openspec/config.yaml`：tasks 规则删 `验证: none` 豁免表述；`rules.tasks`
  收尾锚点任务行删锚点枚举、改指 `operations.apply.guidance` 锚点标记全集；
  `scripts/check_proposal.py` 加反向校验（`rules.tasks` 段不得再出现锚点枚举）。
- 体检裁决修复：`openspec/specs/ci-matrix/spec.md` 覆盖率地板范围句删枚举留
  指针并删除已假的"暂不设地板"句；`scripts/README.md` coverage_gate 调用方
  句改口径不列报告名；`Plan/README.md`"当前文件"表收窄为待执行任务类文件；
  `browser/scripts/test.sh` 在 build 后接一行 `pnpm -C browser typecheck`；
  `scripts/check_ci.py` 必接 CI 的键由 `test:*` 扩为 `test:*` + 精确名
  `typecheck`（spec 措辞 MODIFIED、夹具同步）。
- 账本：LL-120 正文补"已落闸门"一句；新增 LL-121（散文抄机器拥有的清单必
  漂移）落 `openspec/specs/lessons-learned/docs.md` + INDEX，附不可门禁化原因。
- 落地后同轮删除四份 Plan 档（`根治虚假完成声明-2026-12-03.md`、
  `判卷器重入哨兵-2026-12-04.md`、`体检-2026-12-04.md`、`体检-2026-12-05.md`）。

## Capabilities

### New Capabilities

（无。）

### Modified Capabilities

- `project-governance`：「元规则 任务完成须独立核验」——禁 `验证: none`、
  findings 正文分级、极大命令集去重与自身跳过、失败传播。
- `ci-matrix`：「治理脚本单测进 CI」覆盖率地板范围句删枚举留指针；
  「CI 接线闸门根级口径」必接键扩为 `test:*` + 精确名 `typecheck`。
- `health-check`：新增 archive 态归档 commit 前置校验 Requirement。

## Impact

- 判卷器与门禁脚本：`scripts/check_tasks.py`、`scripts/check_proposal.py`、
  `scripts/check_ci.py` 及 `scripts/tests/` 对应单测（受 `fail_under` 地板强制
  带测试）。
- 钩子：`.githooks/pre-commit`（只加校验，不改既有 `pnpm check` 链）。
- 规则与文档：`openspec/config.yaml`、`openspec/specs/ci-matrix/spec.md`、
  `scripts/README.md`、`Plan/README.md`、账本两分片 + INDEX。
- 接线：`browser/scripts/test.sh`（build 后加 typecheck，CI 经
  `pnpm -C browser test` 传递跑到）。
- 不碰产品代码（core/browser/node/python/typescript 的 src/ 零改动）。
- 受影响铁律：铁律七（覆盖率地板覆盖新闸门逻辑，零额外动作）、铁律四
  （主 CI 零 Python——判卷器仍只在 pre-commit/apply 末尾跑，不进 CI）。

## Non-goals

- 框架/harness 维度（换不换框架、hooks 拦截宣称完成）不动——见保留的
  `Plan/根治虚假完成声明-框架选型-2026-12-04.md`。
- 不解析 shell 脚本内部（`test.sh` 里的调用链不展开），展开边界止于
  package.json 脚本图。
- 不做跨提交的结果缓存/持久化，不引入环境变量哨兵——单次运行内去重即止。
- 不回溯已归档 change 的历史 `验证: none` 任务，闸门只管在途 change。
- 不实现"防 reviewer 伪造退出码"（governance spec 已声明闸门边界不含此）。

## Prior art

- `scripts/check_proposal.py` 的 `retired_names`："graded by git diff, not by
  the agent's list"——机器推导清单、脚本自己判卷的现成范式，本次 findings
  正文校验与归档钩子沿用同思路。
- `scripts/check_tasks.py` 现有 `exit_cache` 同串去重——极大命令集是其向
  package.json 脚本图的扩展。
- evaluator-optimizer 模式（<https://agentpatterns.ai/patterns/agent-design/evaluator-optimizer/>）：
  评审者锚定确定性证据否则退化成橡皮章。

## 专家增补

- 存量豁免显式化：`check_tasks.py` 只扫在途 change（现有行为），禁 `验证: none`
  天然不回溯历史归档——无需迁移代码，但 spec delta 里 MUST 写明"只查在途"，
  防实现者好心扫 archive 导致历史全红。
- `check_ci.py` 放宽只加**精确名** `typecheck`，不采"名字含 check/type/lint
  即管"的宽口径——实测放宽后今日零新增违规（三包 `typecheck` 均有调用方），
  宽口径会把 `fix:*`、`build:release` 拖成假红。
- browser typecheck 放 `build` 之后 fail-fast：实证 `tsdown` 的 dts
  （`rolldown-plugin-dts`）不做语义诊断，注入类型错误后 `tsc --noEmit` 退出码
  1 而 build 退出码 0——browser TS 源码当前在全仓任何闸门里都无类型检查。
- 判卷器新逻辑的测试由既有 `fail_under` 地板强制（`check_tasks` 已在
  `pyproject.toml` coverage source 列表内），夹具取自真实递归场景（task 6.8），
  先红后绿。

## 已定裁决

- `极大命令集`： 判卷器收集全部验证命令，按 package.json 脚本图展开嵌套后去重，
  被覆盖的命令删除，只跑极大命令各一遍（grilling 2026-12-05 第 3-4 轮）。
- `自身跳过`： 验证命令指向判卷器自身（`check_tasks.py`/`pnpm check:tasks`）时
  去重跳过、不报错不递归——"给判卷器加闸门"的任务验证命令本就应是它
  （grilling 第 2-3 轮纠正：排除≠报错，方案 A/B/哨兵均否）。
- `失败传播`： 极大命令（&& 链）失败时，被它覆盖的任务全部判未完成，报错写明
  断在哪一段（grilling 末轮 Q1a）。
- `展开边界`： 只展开 package.json 脚本图（含 `pnpm -C <dir>` 跟进子包
  package.json），不解析 shell 脚本内部（grilling 末轮 Q2a）。
- `禁验证none`： `验证: none` 全禁、无判定型豁免——任何任务都能自称判定型，
  留豁免即留后门（grilling 第 2 轮 Q4）。
- `findings正文分级`： approved findings 正文按任务类型分级——普通 ≥1 行结论，
  体检类须全部维度标题 + 逐维结论行（"已查，无"合法），grep 可判
  （grilling 第 2 轮 Q2b）。
- `维度按态`： 体检类 findings 的维度标题按体检态要求——apply 态查①②③④四维
  （health-check spec 规定维度⑤与符号级子项仅 archive 态适用），archive 态查
  ①-⑤全五维；判卷器据 findings 头部 `state: apply|archive` 字段选维度子集，
  缺该字段按 apply 处理（apply 期定案，防 task 5.6 被误杀）。
- `维度全名标题`： findings 里维度以全名标题行标记（如"维度①文档断言"），
  脚本内置全名常量；`scripts/tests/` 单测 grep health-check spec「五维度清单」
  断言圈号①②③④（archive 加⑤）计数与常量一致，防常量漂移。
- `归档体检钩子`： 含 `archive/` 移动的 commit，pre-commit 校验归档目录
  `.findings/` 含逐维标题；零发现不落 `Plan/` 文件的既有规则不动
  （grilling 第 2 轮 Q3a）。
- `rules.tasks删枚举`： `config.yaml` `rules.tasks` 锚点行删枚举改指
  `operations.apply.guidance`，`check_proposal.py` 加反向校验，两项 MUST
  同任务交付（`Plan/体检-2026-12-04.md` 追加待修项）。
- `ci-matrix删枚举`： 覆盖率地板范围句改"以 `pyproject.toml`
  `[tool.coverage]` source 列表为唯一真相源"，连带删除已假的"暂不设地板"
  整句（`Plan/体检-2026-12-05.md` 处置裁决 1）。
- `README口径`： `scripts/README.md` coverage_gate 行改"由各产出覆盖率报告的
  测试入口调用"，不列报告名（同上裁决 1 第 2 条）。
- `Plan表收窄`： `Plan/README.md`"当前文件"表限定待执行任务类文件并注明
  体检输出档与待拍板档不入表（同上裁决 2）。
- `typecheck接线`： `browser/scripts/test.sh` 在 build 后加
  `pnpm -C browser typecheck`，fail-fast，CI 传递跑到（同上裁决 3）。
- `check_ci放宽`： `check_ci.py` 必接键扩为 `test:*` + 精确名 `typecheck`，
  spec 措辞 MODIFIED 与夹具同步两处 MUST 同任务交付（同上裁决 4）。
- `LL-121`： 新增账本条目"散文抄机器拥有的清单必漂移"落 docs.md 分片 + INDEX，
  附不可门禁化原因（同上裁决 5）。
- `LL-120闸门标注`： LL-120 正文补"已落闸门：极大命令集去重（自身跳过）"一句，
  规则正文保留作解释（`Plan/判卷器重入哨兵-2026-12-04.md` 波及面）。
- `单change全装`： 判卷器加固 + 修法 2/3/4 + 两批体检裁决装进本单一 change
  （grilling 第 1 轮 Q6/Q7）。
- `red并入green`： red 夹具任务与 green 实现任务合并为一个任务——worker 先写
  失败测试看到 red、再实现到 green，验证命令在 green 态退出码 0；red 过程作
  为证据写进 findings 叙述（apply 期定案：纯 red 任务的验证命令在 red 态必红，
  与"打勾需退出码 0"新规矩冲突，故 red 不作独立可复跑闸门，由 reviewer 读
  diff+findings 认定）。
- `findings免检`： `.findings/`（gitignored、随 change 走、非交付物）加进
  `.prettierignore` 与 markdownlint 配置忽略——reviewer 报告散文不得弄红
  `pnpm check`（apply 期实证：task 1.2 r1 报告格式差一次弄红 prettier，
  reviewer 只能越界重排自己报告才恢复）。
- `判卷器先行`： tasks.md 里判卷器改造排最前，后续文档修复任务被新闸门直接检验
  （grilling 第 1 轮 Q7）。
- `Plan档删除`： 落地后同轮删四份 Plan 档，框架选型档保留（grilling 第 2 轮 Q5）。
- `补修并入本change`： apply 收尾后自查出的五项缺陷（判卷器漏语义考古维、
  reviewer 模板缺字段、打勾时序违规、体检只读边界违规、双管道口径含糊）全部
  并入本 change 承载，不新开（grilling 2026-12-05 第 1 轮 Q1）。
- `补修新节`： 补修任务在 tasks.md 新开第 6 节，编号 6.x 与 findings 命名对齐，
  不插入已判卷的第 5 节（防已勾任务编号与 `task-5.x-rN.md` 错位）
  （grilling 第 1 轮 Q8）。
- `考古维不占圈号`： 语义考古维不编入圈号序列，判卷器常量拆为「圈号五维」与
  「语义考古维（两态通用）」两组，apply 态要求①-④+考古维、archive 态要求
  ①-⑤+考古维；防漂移单测改 grep health-check spec「语义考古维」scenario
  （grilling 第 1 轮 Q2=B，spec 原文即「两态通用」，编圈号会造二次特例）。
- `旧findings不豁免`： 新口径生效后已打勾的 5.6 旧 findings（仅四维标题）不享
  时间豁免，重跑 r3 按新口径重扫重写，兼作考古维活体实测——给判卷器开时间
  豁免口子与 `禁验证none` 时否决的豁免逻辑同构（grilling 第 1 轮 Q3=A）。
- `reviewer模板补全`： `.github/agents/reviewer.agent.md` 的 findings 格式补
  `state: apply|archive` 字段、体检类任务逐维标题行指引、以及"报告写 change
  目录绝对路径"一句（本会话实证 reviewer 两次把报告落到仓库根 `.findings/`）
  （grilling 第 1 轮 Q4）。
- `打勾时序LL`： 新增账本条目"打勾 MUST 在 reviewer findings approved 落档
  之后"，时序本身不可门禁化（判卷器只查终态）故诚实标注，复发实例
  task 5.7/5.9/5.10/5.1（grilling 第 1 轮 Q5）。
- `只读边界LL`： 新增账本条目"体检发现 MUST NOT 当场修复，等人工点名"，
  spec「只读边界」已有规则而未遵守，复发实例为 apply 态体检发现的
  `scripts/README.md` 聚合命令句 minor 被当场改（grilling 第 1 轮 Q5，
  与 `打勾时序LL` 根因不同故分条）。
- `双管道并存`： health-check spec「三级去重与归属一处」段正文补一句——
  `.findings/`（判卷证据）与 `Plan/体检-*.md`（待点名清单）是并存的两条输出，
  非二选一；不另立 scenario（grilling 第 1 轮 Q6）。
- `delta口径同步`： `project-governance` 与 `health-check` 两个 delta 的维度
  口径句本轮即改为"圈号五维 + 语义考古维（两态通用）"，不留到 archive sync
  ——delta 与已改的判卷器口径互相矛盾即 LL-121 现行复发（grilling 第 2 轮 Q7）。
