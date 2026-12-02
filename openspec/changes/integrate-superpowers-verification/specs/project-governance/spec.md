# Spec Delta: project-governance

## ADDED Requirements

### Requirement: 元规则 任务完成须独立核验

每个 OpenSpec 任务的"打勾"（`tasks.md` 里 `- [x]`）MUST 由独立于执行者的核验
承担，使"声称完成"与"实际完成"分离。核验链 MUST 终止于确定性命令的退出码，
MUST NOT 终止于任何 LLM 的自报；闸门边界只到"抓漏做/空勾"，不以"防 reviewer
自身伪造退出码"为目标（无法自证）。apply 期每个产生改动的任务 MUST 由 worker
子代理执行、reviewer 子代理独立核验，主代理 MUST NOT 既当执行者又当裁判；
worker/reviewer 定义文件 MUST 入库于 `.github/agents/`。本规则 MUST 门禁化于
`scripts/check_tasks.py`（在 pre-commit 与 apply 末尾跑，MUST NOT 进 CI），
缺证据即红。`tasks.md` 每个任务行 MUST 带 `验证:` 字段（命令或 `none`），
门禁化于 `scripts/check_proposal.py`，只查在途 change。

修复循环 MUST NOT 超过 5 轮（第 1-3 轮复用原 worker，第 4-5 轮换 fresh 上下文
并升级更强模型，第 5 轮仍红升级主代理裁决）；reviewer 发现分 Critical/Important
（阻塞打回）与 Minor（不阻塞）三级，Out-of-Scope 观察 MUST NOT 延长循环或阻塞任务。

#### Scenario: reviewer 复跑命令并写 findings

- **WHEN** reviewer 核验某任务
- **THEN** MUST 复跑该任务的 `验证:` 命令取真实退出码、读 `git diff HEAD` 工作区
  改动，把结论写入 `.findings/task-<任务号>-r<轮次>.md`（含 verdict/command/
  exit_code/severity 字段；`.findings/` 不入 git，随 change 归档进 archive）；
  MUST NOT 采信 worker 自报（本仓 worker 不写任何报告文件）

#### Scenario: 打勾无 findings 即红

- **WHEN** `tasks.md` 某任务为 `- [x]` 但 change 的 `.findings/` 下无对应
  `task-<任务号>-r*.md`
- **THEN** `scripts/check_tasks.py` 失败并指明缺 findings 的任务号

#### Scenario: 复跑退出码非零即红

- **WHEN** `check_tasks.py` 复跑某 `- [x]` 任务的 `验证:` 命令，退出码非零
- **THEN** 该闸门失败——打勾不成立，任务须回退为 `- [ ]` 并修复

#### Scenario: findings 未通过即红

- **WHEN** 某 `- [x]` 对应 findings 的 verdict 非 approved（含未闭合 Critical/Important）
- **THEN** `check_tasks.py` 失败——reviewer 未放行，任务不得算完成

#### Scenario: 判定类任务无 findings 即红

- **WHEN** 某 `- [x]` 任务写 `验证: none` 但无对应 findings 文件
- **THEN** `check_tasks.py` 失败——`验证: none` 豁免命令复跑，不豁免 findings

#### Scenario: 任务行缺验证字段即红

- **WHEN** 在途 change 的 `tasks.md` 某任务行既无 `验证: \`<命令>\``也无`验证: none`
- **THEN** `scripts/check_proposal.py` 失败并指明缺字段的任务行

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
