# Proposal

## Why

`scripts/check_dead_paths.py` 同日两次让 CI 红而本地绿：第一次把构建生成物判死
路径（已修），第二次因第 97 行 `if not path.is_file()` 只被 gitignored 的 vitest
残留（`typescript/.vitest/attachments/failure-screenshots/*.test.ts` 目录）触发，
干净检出无此残留 → 覆盖率掉到 99% → `fail_under=100` 红。两次同根：**治理脚本的
100% 覆盖率依赖了 gitignored 工作树残留**，本地绿是假绿。CI 已是干净检出闸门，
但只在 push 后才暴露；根因是写脚本时的纪律问题，需立规矩从源头拦。

## What Changes

- `openspec/specs/project-governance/spec.md` 新增元规则「治理脚本覆盖率确定性」：
  治理脚本的 100% 覆盖率 MUST 由 `tmp_path` fixture 确定性达成，MUST NOT 依赖
  gitignored 工作树残留凑覆盖率。纯语义约束，由 review Standards 轴人工核查。
- `openspec/specs/lessons-learned/ci.md` 新增 LL-116（同根陷阱的账本条目），
  `INDEX.md` 补对应行。

## Capabilities

### New Capabilities

（无。）

### Modified Capabilities

- `project-governance`：新增元规则「治理脚本覆盖率确定性」，约束治理脚本测试的
  覆盖率来源确定性。

## Impact

- 文档：`openspec/specs/project-governance/spec.md`、
  `openspec/specs/lessons-learned/ci.md`、`openspec/specs/lessons-learned/INDEX.md`。
- 无脚本、无 CI、无产品代码改动——本 change 只立规矩与记账，不改实现。

## Non-goals

- 不新增"克隆干净副本跑 `pnpm check`"的本地闸门（CI 已是干净检出闸门，再加只是
  把同一检查提前并拖慢每次提交）。
- 不给 `check_dead_paths.py` 加构建/测试输出目录排除白名单（`is_file()` 通用兜底
  - 确定性测试已足够，目录白名单是打补丁式漏防）。
- 不为这条元规则配机器闸门（"覆盖率是否依赖工作树残留"无法用固定词表判定）。
- 不改 `fail_under=100` 阈值本身。

## Prior art

- `openspec/specs/project-governance/spec.md`「元规则 文档引用有效性机器闸门」：
  同构的"把完成度变成可复核判定"元规则，本条沿用其形态。
- `openspec/specs/lessons-learned/ci.md` LL-105：同类"覆盖率数字掩盖真实范围/来源
  错"的账本先例，复发检测同样要求贴可复核证据。

## 专家增补

- 元规则正文附**反例锚点**：点名 `check_dead_paths.py:97` 与
  `typescript/.vitest/attachments/failure-screenshots/` 作具体案例，让 review 一眼
  认出违规形态，而非抽象原则。
- LL-116 复发检测方法写成可执行命令（`git clone --depth 1 --branch <br> . /tmp/x`
  后跑 `pnpm check`），而非"注意别依赖残留"式空话。

## 已定裁决

- `覆盖率确定性元规则`：治理脚本 100% 覆盖率 MUST 由 `tmp_path` fixture 确定性
  达成，MUST NOT 依赖 gitignored 工作树残留；纯语义、Standards 轴人工核查。
- `不加克隆闸门`：不新增本地"干净副本跑 check"闸门，CI 已是干净检出闸门。
- `不加目录排除`：`check_dead_paths.py` 保持 `is_file()` 兜底 + 确定性测试，不加
  构建/测试输出目录白名单。
- `不配机器闸门`：本元规则不配 exit 0 脚本，无法用固定词表判定覆盖率来源。
- `新增LL-116`：同根陷阱记入 `lessons-learned/ci.md` 分片 + INDEX，复发检测 =
  干净克隆跑 `pnpm check`。
- `skip-archive-health-check`：归档时跳过 health-check spec 的 archive 态全项目
  体检（人工裁决 2026-11-29）；apply 态被触碰文件体检（任务 2.4）照常执行，不受
  本条影响。
