# Design

## 决策一：核验链的信任锚与边界

信任锚 = 确定性命令的退出码，不是任何 LLM 的自报。链路：worker 干活 → reviewer
独立复跑 `验证:` 命令取退出码 + 读 `git diff HEAD` → 写 findings → `check_tasks.py`
在 pre-commit/apply 末尾**再独立复跑一次**命令并核对 findings 存在。两道复跑
（reviewer 一道、闸门一道）都是确定性命令，主代理无法伪造退出码。

边界：闸门抓"漏做/空勾"（勾了但命令实际失败、或没有 findings），抓不到
"reviewer 自己撒谎说退出码是 0"——后者无法自证，明确划在 Non-goal。

## 决策二：findings 文件格式

每轮每任务一个文件，落在 change 目录下的 `.findings/` 子目录，命名
`task-<任务号>-r<轮次>.md`（如 `.findings/task-2.3-r1.md`）。`.findings/` 由
`openspec/changes/.gitignore` 排除、不入 git，是 reviewer 的核验草稿；归档时随 change
目录一起 `mv` 进 `archive/`，只活在写它的本机。机器可解析字段：

```yaml
verdict: approved | rejected
command: <reviewer 复跑的命令原文>
exit_code: <整数>
severity: none | minor | important | critical
```

`verdict=approved` 当且仅当无未闭合 Critical/Important。`check_tasks.py` 解析
verdict 与 exit_code 两字段判卷。

## 决策三：check_tasks.py 判卷逻辑

1. 解析在途 change 的 `tasks.md`，收集所有 `- [x]` 行的任务号与 `验证:` 字段。
2. 命令去重：相同 `验证:` 命令只 `subprocess.run` 一次，缓存退出码（Q56）。
3. 每个 `- [x]`：非 `验证: none` 者复跑命令，退出码非零即红；`验证: none` 者跳过复跑。
4. 每个 `- [x]`（含 `验证: none`）：核对 change 的 `.findings/` 存在
   `task-<任务号>-r*.md` 且最新轮次 verdict=approved，缺或未通过即红。
5. reviewer 越界写检测（两层）：change 顶层只许既有工件名，散落 `task-*.md` 即
   放错位置报红；`.findings/` 内每个文件 MUST 匹配 `task-*.md`，混入其他文件即红
   （配合 FINAL 裁决）。
6. `~/.claude/superpowers` 缺失时 SKIP skill 校验，仍跑 3/4/5（Q48）。
   接入点：pre-commit hook + apply 末尾；MUST NOT 进 CI（Q47/Q62）。

## 决策四：check_proposal.py 扩"验证字段"校验

在既有"已定裁决关键词须有任务载体"逻辑旁，加一条：`tasks.md` 每个 `- [ ]`/`- [x]`
行 MUST 含 `验证:` 子串（后接反引号命令或 `none`），缺则红并指行号。只扫在途
change（archive 不回溯，沿用既有范围口径）。

## 决策五：双代理定义文件

`.github/agents/worker.agent.md`：frontmatter `tools: [execute, edit, read]`，
正文 = 干活纪律 + 引用 superpowers `verification-before-completion`（无新鲜证据
不得声称完成）。

`.github/agents/reviewer.agent.md`：frontmatter `tools: [execute, edit, read]`
（给 edit 是为写 findings，省得折腾），正文行为纪律 = **只许创建/修改
`.findings/task-*.md`，其他写动作禁止** + 引用 superpowers `subagent-driven-development`
的 reviewer 判据（三级严重度、Do Not Trust the Report、Out-of-Scope）。

## 决策六：superpowers 集成范围（判据非机制）

只取 2 个 skill 的**判据**，不引入 worktree/自动 commit/JS 编排：

- `verification-before-completion`：无新鲜验证证据不得声称完成。
- `subagent-driven-development`：fix-loop 5 轮上限（1-3 同 worker、4-5 fresh+
  更强模型、第 5 轮升级裁决）、三级严重度、Out-of-Scope 不延长循环。

克隆到 `~/.claude/superpowers`（机器级不入仓），软链这 2 个 skill 到 agent 可读位。
`config.yaml` guidance 引用 skill 名。

## 决策七：check_outdated.py 加 git-clone 探针

`PROBES` 加一项 superpowers，`latest_version()` 新增 `("git-clone", url)` 源类型：
浅克隆/`git ls-remote --tags` 取最新 tag（v7.0.2 形态），与本地 `~/.claude/superpowers`
HEAD 比对报 LAG。沿用既有 `("github", repo)` 源类型的输出格式。

## 决策八：零发现不落空壳 + 删历史空壳

health-check spec 补"零发现/全豁免只汇报、不创建 `Plan/体检-<日期>.md`"，
并删除已提交的空壳 `Plan/体检-2026-12-01-archive.md`（零内容，吸收即删）。

## 决策九：关键假设先实测

双代理核验依赖"子代理能执行命令"——已在设计阶段用 verifier 探针子代理实跑
命令证实（返回真实退出码 0 + git hash）。apply 阶段第一步 MUST 再实测
`worker.agent.md` 可被调起且真能改文件，假设破裂即停手报告，不带病实现。
