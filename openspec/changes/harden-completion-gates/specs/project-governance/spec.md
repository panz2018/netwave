# Spec Delta: project-governance

## MODIFIED Requirements

### Requirement: 元规则 任务完成须独立核验

每个 OpenSpec 任务的"打勾"（`tasks.md` 里 `- [x]`）MUST 由独立于执行者的核验
承担，使"声称完成"与"实际完成"分离。核验链 MUST 终止于确定性命令的退出码，
MUST NOT 终止于任何 LLM 的自报；闸门边界只到"抓漏做/空勾"，不以"防 reviewer
自身伪造退出码"为目标（无法自证）。apply 期每个产生改动的任务 MUST 由 worker
子代理执行、reviewer 子代理独立核验，主代理 MUST NOT 既当执行者又当裁判；
worker/reviewer 定义文件 MUST 入库于 `.github/agents/`。本规则 MUST 门禁化于
`scripts/check_tasks.py`（在 pre-commit 与 apply 末尾跑，MUST NOT 进 CI），
缺证据即红。`tasks.md` 每个任务行 MUST 带 `验证:` 字段且值为可复跑命令——
`验证: none` 不被接受（判定型任务的验证写成产物存在性与逐维标题计数等可复跑
形式；留 `none` 豁免即给任何任务留自称判定型的后门），门禁化于
`scripts/check_proposal.py` 与 `scripts/check_tasks.py`，两者均只查在途 change、
MUST NOT 回溯 `archive/`。

判卷器复跑验证命令 MUST 按**极大命令集**执行，使一条命令一次运行内只真跑一遍：
先收集全部已勾任务的 `验证:` 命令，再按根与子包 `package.json` 的脚本图展开
嵌套（`pnpm check` 自动含其 && 链内的 `check:md`/`check:meta` 等，`pnpm -C <dir>`
跟进该子包 `package.json`），凡被另一条待跑命令覆盖者从列表删除，剩下的极大
命令各跑一遍。展开边界止于 `package.json` 脚本图，MUST NOT 解析 shell 脚本内部
调用链。验证命令指向判卷器自身（`check_tasks.py` 或 `pnpm check:tasks`）时
MUST 从列表去重跳过——不报错、不递归（"给判卷器加闸门"这类任务的验证命令本就
应是它，报错等于把合法任务判死）。极大命令失败时，被它覆盖的任务 MUST 全部
判未完成，报错 MUST 写明该 && 链断在哪一段。

`verdict: approved` 的 findings 文件 MUST 含实质正文，MUST NOT 只有机器头
（verdict/command/exit_code/severity）——正文按任务类型分级：普通任务 ≥1 行
非空结论；体检类任务 MUST 含维度全名标题行（如"维度①文档断言"）与逐维结论行
（"已查，无"是合法结论），维度集合按体检态取——findings 头部 `state: apply`
（缺省即 apply）查①②③④四维，`state: archive` 查①-⑤全五维（health-check
spec 规定维度⑤与符号级子项仅 archive 态适用）。容差：存在性、逐维标题计数与
退出码闸门，无数值阈值。

修复循环 MUST NOT 超过 5 轮（第 1-3 轮复用原 worker，第 4-5 轮换 fresh 上下文
并升级更强模型，第 5 轮仍红升级主代理裁决）；reviewer 发现分 Critical/Important
（阻塞打回）与 Minor（不阻塞）三级，Out-of-Scope 观察 MUST NOT 延长循环或阻塞任务。

#### Scenario: reviewer 复跑命令并写 findings

- **WHEN** reviewer 核验某任务
- **THEN** MUST 复跑该任务的 `验证:` 命令取真实退出码、读 `git diff HEAD` 工作区
  改动，把结论写入 `.findings/task-<任务号>-r<轮次>.md`（含 verdict/command/
  exit_code/severity 字段与逐维或逐条结论正文；`.findings/` 不入 git，随 change
  归档进 archive）；MUST NOT 采信 worker 自报（本仓 worker 不写任何报告文件）

#### Scenario: 打勾无 findings 即红

- **WHEN** `tasks.md` 某任务为 `- [x]` 但 change 的 `.findings/` 下无对应
  `task-<任务号>-r*.md`
- **THEN** `scripts/check_tasks.py` 失败并指明缺 findings 的任务号

#### Scenario: 复跑退出码非零即红

- **WHEN** `check_tasks.py` 复跑某 `- [x]` 任务的极大验证命令，退出码非零
- **THEN** 该闸门失败——打勾不成立，任务须回退为 `- [ ]` 并修复

#### Scenario: findings 未通过即红

- **WHEN** 某 `- [x]` 对应 findings 的 verdict 非 approved（含未闭合 Critical/Important）
- **THEN** `check_tasks.py` 失败——reviewer 未放行，任务不得算完成

#### Scenario: findings 零正文即红

- **WHEN** 某 `- [x]` 的 findings 文件写 `verdict: approved` 但机器头之外无正文，
  或体检类任务缺任一维度标题行
- **THEN** `check_tasks.py` 失败并指明任务号——零正文盖章是橡皮章，不构成核验

#### Scenario: 验证命令为 none 即红

- **WHEN** 在途 change 的 `tasks.md` 某任务行写 `验证: none`
- **THEN** `check_tasks.py` 与 `check_proposal.py` 失败并指明任务行——判定型
  任务须改写为可复跑的产物存在性/逐维计数命令

#### Scenario: 判定类任务无 findings 即红

- **WHEN** 某 `- [x]` 任务无任何可复跑 `验证:` 命令（旧口径 `验证: none`）且无
  对应 findings 文件
- **THEN** `check_tasks.py` 失败——判定类任务既缺可复跑命令又缺 findings，
  双重不成立（旧口径的"none 豁免复跑"已随禁 `验证: none` 废止）

#### Scenario: 任务行缺验证字段即红

- **WHEN** 在途 change 的 `tasks.md` 某任务行无 `验证: \`<命令>\`` 字段
- **THEN** `scripts/check_proposal.py` 失败并指明缺字段的任务行

#### Scenario: 嵌套命令只跑一遍

- **WHEN** 同一 change 的 tasks.md 同时有验证 `pnpm check` 与验证 `pnpm check:meta`
  的已勾任务
- **THEN** `check_tasks.py` 只跑 `pnpm check` 一遍（`check:meta` 被其覆盖而删除），
  MUST NOT 先跑 `check:meta` 再在 `check` 内重复跑它

#### Scenario: 验证命令指向判卷器自身时跳过不递归

- **WHEN** 某已勾任务的 `验证:` 命令是 `pnpm check:tasks` 或
  `python3 scripts/check_tasks.py`
- **THEN** `check_tasks.py` 从待跑列表中去重跳过该命令，不报错、不复跑自己，
  该任务仍照常校验 findings——判卷器自身的闸门由外层那次运行承担

#### Scenario: 极大命令失败时覆盖任务一并判红

- **WHEN** 极大命令 `pnpm check` 在其 && 链前段（如 `check:md`）失败，
  另有任务的验证命令是被它覆盖的 `pnpm check:meta`
- **THEN** 两个任务都判未完成，报错写明链断于 `check:md`、`check:meta` 未跑到——
  无证据不判绿

#### Scenario: reviewer 越界写文件即红

- **WHEN** reviewer 在 change 顶层散落 `task-*.md`，或在 `.findings/` 内新增/修改
  `task-*.md` 以外的文件
- **THEN** `check_tasks.py` 失败——reviewer 只许在 `.findings/` 写报告，越界写动作即红

#### Scenario: 修复循环超上限升级裁决

- **WHEN** 某任务 reviewer 连续打回达 5 轮仍未通过
- **THEN** 停止自动循环，升级主代理裁决——MUST NOT 进入第 6 轮无限重试

#### Scenario: Minor 与越界观察不阻塞

- **WHEN** reviewer 某发现分级为 Minor，或属 Out-of-Scope 观察
- **THEN** 该发现不触发打回、不延长修复循环——只有 Critical/Important 阻塞

#### Scenario: superpowers 未安装时优雅跳过

- **WHEN** `check_tasks.py` 运行时 `~/.claude/superpowers` 不存在
- **THEN** 跳过 skill 相关校验、仍执行 findings 与退出码校验，闸门不因缺 superpowers 报错

#### Scenario: 不回溯已归档 change

- **WHEN** `check_tasks.py` 扫描 change 目录
- **THEN** 只判 `openspec/changes/` 下在途 change，`archive/` 内历史任务的
  `验证: none` 与旧口径 findings MUST NOT 使闸门变红
