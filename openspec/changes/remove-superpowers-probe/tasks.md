# Tasks

## 1. 死代码证据（先 red）

- [ ] 1.1 red：跑 `uv run pytest --no-cov scripts/tests/versions -q` 确认现状全绿
      后，临时注释 `check_outdated.py` 的 superpowers 探针项，跑
      `uv run pytest scripts/tests/versions -k "git_clone or superpowers" -q`
      记录其对已删探针的依赖失败面，恢复注释。失败面恰为待删用例集
      （`test_superpowers_git_clone_probe` 与 `test_latest.py` 的 3 个 git-clone
      用例），无其他用例受影响。
      验证: `uv run pytest --no-cov scripts/tests/versions -q`

## 2. 探针与机制删除

- [ ] 2.1 `机制整体删`：删 `scripts/versions/check_outdated.py` `PROBES` 的
      superpowers 项（含两行注释、`git -C ~/.claude/superpowers ...` 命令与
      `("git-clone", ...)` 源）；删 `scripts/versions/lib/latest.py`
      `latest_version()` 的 `git-clone` 分支与 docstring 中
      `("git-clone", url)` 类型说明。
      验证: `! grep -rn "git-clone\|superpower" scripts/versions/check_outdated.py scripts/versions/lib/latest.py`
- [ ] 2.2 `测试用例范围修正`：删 `scripts/tests/versions/test_check_outdated.py`
      的 `test_superpowers_git_clone_probe`；删
      `scripts/tests/versions/lib/test_latest.py` 的 3 个 git-clone 用例
      （`test_git_clone_picks_highest_version_tag` /
      `test_git_clone_failure_raises` /
      `test_git_clone_no_tags_returns_question`）。
      验证: `! grep -rn "git-clone\|superpower" scripts/tests/versions`
- [ ] 2.3 覆盖率地板验收：`pnpm check:py` 退出 0（fail_under=100 机器证明
      `latest.py` 无残留死分支）。验证: `pnpm check:py`

## 3. Plan/ 与引用同步

- [ ] 3.1 `Plan整删`：删除 `Plan/清理superpowers残留.md`（内容已全部承载进本
      change），逐条核对未误伤其他 Plan 文件未完成任务行。验证: `pnpm check:md`
- [ ] 3.2 `机器级保持删除`：核对 `~/.claude/superpowers` 与
      `~/.claude/skills/verification-before-completion`、
      `~/.claude/skills/subagent-driven-development` 均不存在（保持已删状态，
      不恢复、不新建）。
      验证: `! test -e ~/.claude/superpowers && ! test -e ~/.claude/skills/verification-before-completion && ! test -e ~/.claude/skills/subagent-driven-development`

## 4. Workflow follow-up

- [ ] 4.1 `pnpm test` 全绿（apply 全部实现任务完成后、三轴 review 之前）。
      验证: `pnpm test`
- [ ] 4.2 `旧名清零`：跑全量闸门清退役旧名残留（本 change 删除探针与 Plan 承载
      文档，退役旧名由门禁从 diff 机器推导自判卷）。验证: `pnpm check`
- [ ] 4.3 `引用归位`：核对被删文件（`Plan/清理superpowers残留.md`）与删除符号
      （git-clone 源类型）的散文引用已随改动更新，由门禁自判卷。
      验证: `pnpm check:meta`
- [ ] 4.4 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审
      实现 diff，diff 文件集逐文件对上 tasks.md，结论附执行记录。验证: `pnpm check`
- [ ] 4.5 `迟到追加`：复查 `## 已定裁决` 每个关键词的载体任务已打勾。
      验证: `python3 scripts/check_proposal.py`
- [ ] 4.6 `check:outdated`：跑体检并消化所报 LAG 至 SUMMARY 归零。
      验证: `uv run python scripts/versions/check_outdated.py`
- [ ] 4.7 `一笔提交预案`：apply 收尾核对工作区改动集恰为脚本删除、Plan 整删与
      change 目录三组，给出单笔 commit 分组全景表等人工点名（agent 不自行
      commit）。验证: `git status --short`
