# 清理 superpowers 残留（待执行删除）

## 背景与判据

superpowers 由已归档 change `integrate-superpowers-verification`（2026-12-02）
引入。它当初写入的 spec 要求（任务独立核验、双代理、skill 缺失优雅跳过）已从
`openspec/specs/project-governance/spec.md`、`openspec/config.yaml`、
`scripts/check_tasks.py` 三处全部移除——逐处 grep `superpower` 零命中。项目侧
已无任何功能依赖 superpowers，故判定为孤儿，列入本计划待后续立项删除。

## 待删清单（实测活引用，排除 archive/缓存/git log）

| 位置                                            | 残留内容                                                                                    | 删除动作                                                           |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `scripts/versions/check_outdated.py`            | `PROBES` 里的 superpowers 项（含 `git -C ~/.claude/superpowers ...` 命令与 `git-clone` 源） | 删该探针项                                                         |
| `scripts/versions/lib/latest.py`                | `latest_version()` 的 `git-clone` 分支（`git ls-remote --tags`）                            | 删该分支——实测 `git-clone` 仅 superpowers 一处使用，无其他探针依赖 |
| `scripts/tests/versions/test_check_outdated.py` | `test_superpowers_git_clone_probe` 用例                                                     | 删该用例                                                           |
| `scripts/tests/versions/lib/test_latest.py`     | `git-clone` 断言行                                                                          | 删该行（若 `git-clone` 机制随之移除）                              |

## 机器级残留（不入仓，人工处置）

`~/.claude/superpowers` 克隆目录与软链的 skill 属机器级，不在仓库内。删除
探针后该目录不再被任何脚本读取，是否清理由人工决定，agent 不动机器级目录。

## 立项时注意

- `git-clone` 探针机制若确认仅服务 superpowers，应连同 `latest.py` 分支一起删，
  不留无主机制；若届时已有其他探针复用 `git-clone`，则只删 superpowers 探针项。
- 删除后跑 `pnpm check:py`（覆盖率地板 100%）确认 `latest.py` 无残留死分支。
