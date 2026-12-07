# Design

## Context

见 proposal.md - Why。本 change 删除大量 spec/README 复述并停用三仪式。约束：多个
门禁脚本把 markdown 当输入判卷，删 spec 会让 `pnpm check` 当场红——必须先改脚本
再删文档，否则提交被 pre-commit 拦死。实测依赖（子代理逐脚本核对）：

- `scripts/tests/test_check_tasks.py:302-314` 直读 `openspec/specs/health-check/spec.md`
  → 删该 spec 则 pytest 红（check:py）。
- `scripts/check_comments.py:239-250` 的 CJK 豁免依赖 `dependency-upgrade/spec.md`
  存在 → 删该 spec 则 `scripts/versions/*.py` 中文注释红（check:meta）。
- `scripts/check_dead_paths.py:82-93` 把所有指向被删 spec 的反引号路径判死引用
  → 残留链接即红（check:meta）。
- `scripts/check_md.py:204-230` SPECS ROUTER 规则 → 删 spec 未同步 router 即红（check:md）。
- `scripts/check_vocab*.py`/`check_verbs.py`/`check_ci.py`/`coverage_gate.py` 等
  **不读 markdown**，词表是脚本内硬编码绊线 → 删 spec 不影响。

## Goals / Non-Goals

**Goals:**

- 删除后 `pnpm check` + `pnpm test` 全绿，不留必红闸门。
- 确立"代码唯一真相源"元规则并落 README 文件列表闸门。

**Non-Goals:**

- 不改产品代码逻辑、不补"失去兜底"的测试（见 proposal Non-goals）。
- 不动账本正文、check:outdated、三轴 review。

## Decisions

### D1 删除顺序：先摘脚本依赖，再删文档，最后清悬空引用

按"被依赖者先改"排序，使每一步后 `pnpm check` 仍可绿：①改 `check_md.py`（删 SPECS
ROUTER、加 README 列表禁令）、`check_comments.py`（删 CJK spec 豁免）、
`check_tasks.py`（摘 findings/DIMENSIONS）、删 `check_archive_findings.py` 与
`test_check_tasks.py` 读 spec 的测试；②`scripts/versions/*.py` 中文注释译英；
③删 spec/README/router/agent 定义/Plan 死文档；④清 AGENTS.md/CONTRIBUTING/活
Plan/账本里的悬空引用。备选：先删文档再修脚本——否决，pre-commit 会在第一笔提交
就拦死，无法分步验证。

### D2 铁律段复述用"直接编辑主 spec"而非 delta REMOVED

铁律 Requirement 多数是"决策规则 + 复述描述"混合体（如铁律一既规定布局契约又抄
字节布局）。整条 REMOVED 会误删决策；delta 难表达"只删描述留决策"。裁决：delta
只声明可整条判定的 REMOVED（spec 路由单入口）与 ADDED/MODIFIED；铁律段的描述裁剪
在 apply 期直接编辑 `openspec/specs/project-governance/spec.md`，由 review Standards
轴核对"决策留、复述删"。备选：每条铁律写 MODIFIED 全块——否决，等于把整份 spec
抄进 delta，违背减文本。

### D3 check_tasks.py 保留机械裁判、摘 findings 判卷

删 `_grade_findings*`、reviewer 越界检查、`DIMENSIONS`/`APPLY_DIMENSIONS` 及对应
测试；保留"已勾任务极大验证命令实跑 exit 0"+孤儿文件检查。`.githooks/pre-commit`
删 `check_archive_findings.py` 行、留 `pnpm check:tasks`。

### D4 本 change apply 自身按新机制跑

禁用任务排最前；后续任务只跑 `pnpm check`/`pnpm test`+三轴 review；worker/reviewer
与体检在 tasks.md 写成含锚点+"跳过"+ISO 日期的合法打勾行（现行 check_proposal 认此格式）。

## Risks / Trade-offs

- [删 spec 后某行为失去文档兜底] → 接受：代码没测的行为本就不算契约，真出问题按
  正常流程写复现测试再修（Q1）。
- [停双代理后虚假完成复发] → 机械裁判 `check_tasks.py` 仍在；恢复双代理只是改回
  config.yaml 几行，git log 可寻。
- [README 列表闸门误伤命令块] → D1 中闸门只扫代码块外列表行 + Layout 标题，
  Plan/archive 豁免。
