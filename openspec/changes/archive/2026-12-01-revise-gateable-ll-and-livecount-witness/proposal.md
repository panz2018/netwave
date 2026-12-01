# Proposal

## Why

体检 2026-12-01 维度④实测证伪：账本把 LL-011/LL-013 登记为"可门禁化——
shellcheck/yamllint"，但这两个通用 linter 只校验语法，对 LL-011（Windows
`GITHUB_PATH` 平台路径语义）与 LL-013（GitHub API 运行时缺认证）的具体失败
模式无检出能力——登记口径是错误承诺。同时符号级死代码扫描把 `liveCount`
误报为候选，而它是三端 Drop 证人、故意保留的公开 API，结论未持久化。

## What Changes

- 修订 `openspec/specs/lessons-learned/ci.md` 中 LL-011、LL-013 两条的
  「复发检测」口径：删除"可门禁化——shellcheck/yamllint"，改为"通用 linter
  不可达，留 review 三轴人工核对"。
- 在 `scripts/dead_symbols_allowlist.txt` 登记 `liveCount` 为故意保留的
  三端 Drop 证人，使死代码扫描不再重复误报。
- 删除 `Plan/体检-2026-12-01.md`（结论已全部吸收进本 change 与账本）。

## Capabilities

无——纯账本口径修订与工具白名单登记，不改任何 capability spec 的行为。
`.openspec.yaml` 设 `skip_specs: true`。

## Impact

- 文档：`openspec/specs/lessons-learned/ci.md`（两行）、
  `Plan/体检-2026-12-01.md`（删除）。
- 工具配置：`scripts/dead_symbols_allowlist.txt`（加一行）。
- 不涉及产品代码、公开 API、数据布局；无破坏性变更。

## Non-goals

- 不装 shellcheck/yamllint 或任何专用 grep 闸——实测已证伪通用 linter 有效性，
  且低频模式养正则闸收益配不上维护成本。
- 不删除 `liveCount` 及三端内存生命周期测试——它是防绑定层（napi/PyO3/worker）
  升级静默破坏 Drop 的唯一证人。
- 不改 `lessons-learned/ci.md` L16「本地跑 shellcheck」的本地实践建议——
  那是开发习惯，非闸门承诺。

## Prior art

- 归档先例 `openspec/changes/archive/2026-12-01-fix-health-check-2026-12-01/proposal.md`
  （同样 `skip_specs: true`，仅 proposal + tasks）。
- 白名单机制本身：`scripts/find_dead_symbols.py` 文件头定义了"AST 看不见的引用"
  的登记用途（读取 `dead_symbols_allowlist.txt`），本 change 是其首个条目。

## 专家增补

- 白名单行须含可追溯理由（`liveCount # ...`），与 `scripts/check_verbs.py`
  中 `FREE_VERBS = {"frequencyUnits", "liveCount"}` 的三端公开动词登记口径
  保持一致，避免两处对同一符号的定性漂移。

## 已定裁决

- `linter-证伪`：通用 linter（shellcheck/yamllint）对 LL-011/LL-013 失败模式
  无检出能力，实测证伪；改判"留 review 三轴人工核对"，账本行不指向将删除的
  Plan 文件，只留自洽结论。
- `liveCount-保留`：三端 Drop 证人不能删（防 napi/PyO3/worker 升级静默破坏
  Drop）；登记进死代码白名单持久化结论。
- `Plan-清理`：`Plan/体检-2026-12-01.md` 结论吸收后作为收尾任务删除，
  终态 `Plan/` 仅剩 README。
