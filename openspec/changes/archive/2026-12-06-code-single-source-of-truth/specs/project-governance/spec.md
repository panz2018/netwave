# Spec Delta

## ADDED Requirements

### Requirement: 元规则 代码为唯一真相源

代码、配置与测试是全部事实的唯一真相源。任何常驻文档（spec、README、
CONTRIBUTING、AGENTS.md、Plan/）MUST NOT 复述代码/配置的内容——包括清单、
函数/类型签名、内存布局、参数取值、文件位置与职责；亦 MUST NOT 以"见某文件
某节"式指针替代读代码。要查事实直接读代码/配置本身。豁免：执行所需的命令
与其内嵌路径不算复述；描述性列举文件位置/职责/清单/签名算复述。README 与
CONTRIBUTING MUST NOT 列文件清单或 `## Layout` 式结构段，只留一行简介与
可执行命令。本条为治理约束，无数值容差；文件列表禁令由 `scripts/check_md.py`
门禁强制，复述判定由 review Standards 轴承担（语义判断不可门禁化，同 LL-121）。

#### Scenario: 文档复述代码清单即违规

- **WHEN** review Standards 轴发现某常驻文档复述了代码/配置拥有的清单、签名、
  布局或参数取值
- **THEN** 该复述判违规，删除并改为"以代码/配置为准"或直接删除，不留指针

#### Scenario: README 文件列表即红

- **WHEN** `scripts/check_md.py` 扫到 README/CONTRIBUTING/specs 的代码块外列表项
  以带扩展名的反引号文件路径开头，或出现 `## Layout` 式结构标题
- **THEN** `pnpm check:md` 失败并指明文件行号；`Plan/`、`openspec/changes/archive/`
  与 lessons-learned 账本豁免；散文列表行中部提及路径（规则/复发检测句）不算枚举

#### Scenario: 命令内嵌路径不算复述

- **WHEN** README 命令块含 `cargo run -p netwave --example dump` 这类执行路径
- **THEN** 不判违规——执行所需的命令与路径属豁免

### Requirement: 元规则 打勾须机器证据

每个 OpenSpec 任务的"打勾"（`tasks.md` 里 `- [x]`）MUST 由确定性命令的退出码
承担核验，使"声称完成"与"实际完成"分离；核验链 MUST NOT 终止于任何 LLM 的自报。
`tasks.md` 每个任务行 MUST 带 `验证:` 字段且值为可复跑命令，`验证: none` 不被接受。
本规则 MUST 门禁化于 `scripts/check_tasks.py`（pre-commit 与 apply 末尾跑，
MUST NOT 进 CI）：复跑每个已勾任务的极大验证命令，退出码非零即红；并检查 change
目录无孤儿文件。核验 MUST NOT 要求 worker/reviewer 双代理或 findings 文件——
裁判是脚本而非子代理。门禁只查在途 change，MUST NOT 回溯 `archive/`。

#### Scenario: 复跑退出码非零即红

- **WHEN** `check_tasks.py` 复跑某 `- [x]` 任务的极大验证命令，退出码非零
- **THEN** 该闸门失败——打勾不成立，任务须回退为 `- [ ]` 并修复

#### Scenario: 验证命令为 none 即红

- **WHEN** 在途 change 的 `tasks.md` 某任务行写 `验证: none`
- **THEN** `check_tasks.py` 与 `check_proposal.py` 失败并指明任务行——判定型
  任务须改写为可复跑的产物存在性/逐维计数命令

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
- **THEN** `check_tasks.py` 从待跑列表中去重跳过该命令，不报错、不复跑自己

#### Scenario: 不回溯已归档 change

- **WHEN** `check_tasks.py` 扫描 change 目录
- **THEN** 只判 `openspec/changes/` 下在途 change，`archive/` 内历史任务的
  `验证: none` 与旧口径 MUST NOT 使闸门变红

## REMOVED Requirements

### Requirement: 元规则 任务完成须独立核验

**Reason**: 双代理（worker/reviewer 子代理）+ findings 判卷是文本仪式，维护成本
高于其防漏收益；核验改由 `scripts/check_tasks.py` 的确定性退出码承担（见 ADDED
「元规则 打勾须机器证据」）。

**Migration**: `scripts/check_tasks.py` 摘除 findings 判卷与 reviewer 越界检查，
保留极大命令复跑与孤儿文件检查；`.githooks/pre-commit` 删 `check_archive_findings.py`
行；`git rm .github/agents/{worker,reviewer}.agent.md`。

### Requirement: 元规则 spec 路由单入口

**Reason**: `openspec/specs/README.md` 路由表本身是"专门维护清单的文件 + 专门盯它
的 SPECS ROUTER 闸门"，正是本 change 要消灭的漂移本体；能力 spec 大幅删除后已无
清单可路由。

**Migration**: 删除 `openspec/specs/README.md` 与 `scripts/check_md.py` 的 SPECS
ROUTER 规则；文档入口只留 `AGENTS.md` 指向 governance 与 lessons-learned 两条。
