# Proposal

## Why

superpowers 由已归档 change `integrate-superpowers-verification`（2026-12-02）
引入，其判据已被本仓自身机制吸收（`scripts/check_tasks.py` 现以 `验证:` 命令退出
码为信任锚，正文零 superpowers 引用；governance spec、`openspec/config.yaml` 逐处
grep `superpower` 零命中）。仓库内仅剩版本体检探针一处孤儿引用，属无主死代码，
按 `Plan/清理superpowers残留.md` 登记立项清除。

## What Changes

- 删除 `scripts/versions/check_outdated.py` `PROBES` 中的 superpowers 探针项
  （含 `git -C ~/.claude/superpowers ...` 命令与注释）。
- 删除 `scripts/versions/lib/latest.py` `latest_version()` 的 `git-clone` 分支
  （`git ls-remote --tags` 逻辑）及 docstring 中 `("git-clone", url)` 类型说明
  ——实测 `git-clone` 全仓仅 superpowers 一处消费，机制整体删，不留无主分支。
- 删除两个测试文件中的对应用例：`scripts/tests/versions/test_check_outdated.py`
  的 `test_superpowers_git_clone_probe`；`scripts/tests/versions/lib/test_latest.py`
  的 3 个 git-clone 用例（实测为 3 个完整用例，非计划原写的"一行"）。
- 删除 `Plan/清理superpowers残留.md`（内容全部迁入本 change，Plan/ 不留已完成登记）。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无——`dependency-upgrade` spec 只写"探针集为体检程序内常量"的判据、不列探针
清单（代码为唯一真相源），删除一个探针项不改变任何 spec 级行为。本 change 为
纯工具链删除，`skip_specs: true`。

## Impact

- `scripts/versions/check_outdated.py`、`scripts/versions/lib/latest.py`：删代码。
- `scripts/tests/versions/test_check_outdated.py`、
  `scripts/tests/versions/lib/test_latest.py`：删用例。
- `Plan/清理superpowers残留.md`：整删。
- 机器级：`~/.claude/superpowers` 与两个 skill 软链已不存在（见已定裁决，
  无仓库动作）。
- `pnpm check:outdated` 探针集少一项，其余探针不受影响。

## Non-goals

- 不恢复机器级 `~/.claude/superpowers` 克隆与 skill 软链。
- 不动 `openspec/changes/archive/` 内的历史工件（归档即定案历史）。
- 不改 `check_outdated.py` 其余探针、`latest_version()` 其余源类型与任何输出格式。
- 不新增 spec 要求、不引入替代探针机制。

## Prior art

- 本仓同类"孤儿机制整体删"先例：归档 change
  `openspec/changes/archive/2026-12-08-close-residual-doc-drift/tasks.md`
  （Plan 承载文档整删 + 旧名清零闸门验收的收尾模式）。
- 探针与测试的现状结构见 `scripts/versions/lib/latest.py` 与
  `scripts/tests/versions/lib/test_latest.py`（删除即逆向该归档 change
  `integrate-superpowers-verification` 任务 4.2 写入的内容）。

## 专家增补

- 顶尖专家会先确认 `PROBE_NAMES` 映射表无 superpowers 条目再删（已实测零命中，
  删除不产生查表死键）。
- 顶尖专家会在删测试后、删实现前跑一次覆盖率地板，用 `pnpm check:py` 的
  100% fail_under 机器验证"`git-clone` 分支已成无覆盖死代码"，作为 red 证据。

## 已定裁决

- `机制整体删`：`git-clone` 探针机制实测仅服务 superpowers、无其他探针复用，
  连同 `latest.py` 分支与 docstring 类型说明一起删，不留无主机制。
- `测试用例范围修正`：`test_latest.py` 的 git-clone 残留实测为 3 个完整用例
  （picks_highest_version_tag / failure_raises / no_tags_returns_question），
  删除范围按实测修正，不照抄计划原文"一行"。
- `机器级保持删除`：`~/.claude/superpowers` 与两个 skill 软链保持已删除状态，
  不恢复。
- `Plan整删`：`Plan/清理superpowers残留.md` 整份删除，内容迁入本 change，
  Plan/ 不留已完成登记。
- `一笔提交预案`：脚本删除、Plan 整删与 change 目录同属一次逻辑变更，提交预案
  为一笔；commit 本身仍等人工点名。
- `重复注释删除`：apply 中人工点名"只选重复的、别处已有正文、会产生漂移且影响
  单一真相源的注释"——删 `check_outdated.py` 三处复述注释（探针集常量、uv 项目
  发现、运行时钉版），正文唯一真相源在 dependency-upgrade spec 与本文件
  docstring；此举同时使注释比例棘轮通过纯删码场景。
