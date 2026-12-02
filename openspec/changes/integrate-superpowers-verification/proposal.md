# Proposal

## Why

上一 change 的 apply 收尾把任务 5.5（apply 态体检）打了勾却根本没跑——"空勾"
（声称完成而实际未做）是当前流程最严重的诚信漏洞：现有 `check_proposal.py` 只查
"已定裁决关键词有没有任务载体"，不查"打了勾的任务到底做没做"，主代理既当运动员
又当裁判，自报完成无人复核。需要一套让"打勾 = 真做了"机器可证、且零人工介入、
无死循环的核验机制。

## What Changes

- 新增闸门 `scripts/check_tasks.py`：在 pre-commit 与 apply 末尾跑（不进 CI），
  对每个 `- [x]` 任务行复跑其 `验证:` 命令取真实退出码、核对 findings 文件存在、
  做命令去重；`验证: none` 判定类任务豁免复跑但仍需 findings（Q26/Q31/Q47/Q56/Q62）。
- 扩 `scripts/check_proposal.py`：每个 `- [x]`/`- [ ]` 任务行 MUST 带
  `验证: \`<命令>\``或`验证: none` 字段，缺则红；只查在途 change（Q18/Q19）。
- 新增 `.github/agents/worker.agent.md`（`tools: [execute, edit, read]`，干活）与
  `.github/agents/reviewer.agent.md`（同权限但行为纪律限定只写 findings 文件，
  裁判）；二者入库（Q45/Q55/FINAL）。
- 引入 superpowers 的**判据**（非机制）：`verification-before-completion`
  （无新鲜验证证据不得声称完成）与 `subagent-driven-development`（三级严重度、
  5 轮修复循环上限、Out-of-Scope 不延长循环）；克隆到 `~/.claude/superpowers`
  并软链这 2 个 skill，机器级不入仓（Q39/Q43）。
- `scripts/versions/check_outdated.py` 加 git-clone 探针类型，跟踪 superpowers
  上游 tag 版本（Q41）。
- `openspec/config.yaml` 的 apply/archive guidance 引用双代理核验流程与 skill 名。
- health-check spec 补"零发现不落 `Plan/` 文件"（Q2/Q3）。
- 删除空壳 `Plan/体检-2026-12-01-archive.md`（Q4）。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `project-governance`: 新增元规则「任务完成须独立核验」——worker/reviewer
  双代理分离、每个勾带 `验证:` 字段、reviewer 复跑命令取退出码并写 findings、
  三级严重度与 5 轮修复循环上限、`check_tasks.py` 闸门边界（抓漏做不抓伪造）。
- `health-check`: 「三级去重与归属一处」补"全部发现零命中或全豁免时只汇报、
  MUST NOT 产生 `Plan/` 文件"，并加对应 Scenario。

## Impact

- 闸门：新建 `scripts/check_tasks.py` + `scripts/tests/test_check_tasks.py`
  （100% 覆盖）；改 `scripts/check_proposal.py` + 其测试；改
  `scripts/versions/check_outdated.py` + 其测试。
- agent 文件：新建 `.github/agents/worker.agent.md`、`.github/agents/reviewer.agent.md`。
- 机器级（不入仓）：克隆 `~/.claude/superpowers`、软链 2 个 skill。
- 流程：`openspec/config.yaml` apply/archive guidance；pre-commit hook 接 `check_tasks.py`。
- spec：`project-governance`、`health-check` 各一份 delta。
- 删除：`Plan/体检-2026-12-01-archive.md`。
- 引用铁律：无产品代码/铁律改动（纯治理与工具链）。

## Non-goals

- 不抓"伪造退出码"——reviewer 复跑命令的退出码是信任锚，闸门边界只到"抓漏做/空勾"，
  不防 reviewer 自身撒谎（Q16/Q17）。
- 不引入 superpowers 的 worktree、自动 commit、JS 编排等机制，只取其判据（Q54）。
- 不在任务执行期产生任何 commit；reviewer 读 `git diff HEAD` 工作区（Q53）。
- 不给 worker 写任何报告文件——污染面从源头消除（Q51）。
- `check_tasks.py` 不进 CI，只在 pre-commit 与 apply 末尾跑（Q47/Q62）。

## Prior art

- [obra/superpowers](https://github.com/obra/superpowers) 的
  `verification-before-completion`（"NO COMPLETION CLAIMS WITHOUT FRESH
  VERIFICATION EVIDENCE"）与 `subagent-driven-development`（fix-loop 5 轮上限、
  task-reviewer-prompt 三级严重度与 Out-of-Scope）——本 change 取其判据，非其机制。
- `scripts/check_proposal.py`——现行"已定裁决关键词须有任务载体"闸门，本 change
  在同一脚本上扩"每个勾须带 `验证:` 字段"，非另起炉灶。
- `openspec/specs/project-governance/spec.md`「元规则 review 三轴」"结论须附证据"
  段——已确立"机械判定 MUST 由闸门承担、语义判断留可复跑证据"，本 change 是其
  在任务粒度的延伸。
- `scripts/versions/check_outdated.py` 的 `PROBES`/`latest_version`——git-clone
  探针类型在其既有 `("github", repo)` 源类型上扩展。

## 专家增补

- 顶尖专家会在依赖"子代理能执行命令"这一假设前先实测：本 change 已用 verifier
  探针子代理实跑命令，返回真实退出码 0 + git hash，证实 VS Code 自定义 agent 的
  `execute` 工具在子代理内可用，双代理核验的信任锚成立。
- 顶尖专家会让新闸门在 superpowers 未安装时优雅 SKIP（Q48），而非硬报错——
  `check_tasks.py` 检测到 `~/.claude/superpowers` 缺失时跳过 skill 相关校验、
  仍执行 findings/退出码校验，保证换机器不炸。
- 顶尖专家会实测"复跑 `验证:` 命令会不会让 pre-commit 变慢到不可用"：命令去重
  （Q56）保证同一命令在多个勾间只跑一次，且 `check_tasks.py` 不进 CI 只本地跑，
  把成本限制在开发机。

## 已定裁决

- `双代理核验`：apply 期每个产生改动的任务由 worker 子代理执行、reviewer 子代理
  独立核验，主代理不既做又验（Q45）。
- `验证字段`：每个任务行 MUST 带 `验证: \`<命令>\``（Q30）。
- `判定任务豁免`：无语义可跑命令的判定类任务写 `验证: none`，豁免复跑仍需 findings（Q55）。
- `闸门复跑退出码`：`check_tasks.py` 对每个 `- [x]` 的 `验证:` 命令复跑取真实退出码（Q26）。
- `check_tasks闸门`：新闸门只在 pre-commit 与 apply 末尾跑，不进 CI（Q31/Q47/Q62）。
- `check_proposal扩验`：`check_proposal.py` 校验每个勾带 `验证:` 字段，只查在途 change（Q18/Q19）。
- `findings格式`：reviewer 写 `.findings/task-<任务号>-r<轮次>.md`，含 verdict/
  command/exit_code/severity 字段（Q59）；`.findings/` 由 `openspec/changes/.gitignore`
  排除、不入 git，是 reviewer 本机核验草稿，归档时随 change 目录 `mv` 进 archive
  （Q1）；越界写检测两层——change 顶层禁散落 `task-*.md`、`.findings/` 内只准
  `task-*.md`（Q2）。
- `每勾带findings`：每个 `- [x]` MUST 有对应 findings 文件，verdict=approved 才算过（Q60）。
- `reviewer只写报告`：reviewer 给 `edit` 权限但只许写 findings 文件，其他写动作禁止（FINAL）。
- `五级修复循环`：修复循环上限 5 轮，1-3 同 worker、4-5 fresh+更强模型、第 5 轮仍红升级主代理裁决。
- `三级严重度`：Critical/Important 阻塞打回，Minor 不阻塞。
- `越界观察不阻塞`：Out-of-Scope 观察不延长循环、不阻塞任务。
- `零commit核验`：任务执行期零 commit，reviewer 读 `git diff HEAD` 工作区（Q53）。
- `无worker报告`：worker 不写任何报告文件，污染面从源头消除（Q51）。
- `命令去重`：`check_tasks.py` 对相同 `验证:` 命令只跑一次（Q56）。
- `superpowers两技能`：只集成 verification-before-completion 与 subagent-driven-development（Q43）。
- `superpowers克隆`：克隆到 `~/.claude/superpowers` 并软链 skill，机器级不入仓（Q39）。
- `git探针`：`check_outdated.py` 加 git-clone 探针类型跟踪 superpowers tag（Q41）。
- `agent文件入库`：worker/reviewer agent 文件放 `.github/agents/` 并入库（Q55）。
- `零发现不落文件`：体检零发现或全豁免时只汇报，MUST NOT 产生 `Plan/` 文件（Q2/Q3）。
- `删空壳体检档`：删除 `Plan/体检-2026-12-01-archive.md`（Q4）。
- `单change承载`：本改进以 `integrate-superpowers-verification` 单 change 承载全部拍板（Q5/Q63）。
