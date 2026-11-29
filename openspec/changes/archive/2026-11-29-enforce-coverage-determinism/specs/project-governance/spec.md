# Spec Delta

## ADDED Requirements

### Requirement: 元规则 治理脚本覆盖率确定性

治理脚本（`scripts/` 下被 `pnpm check:meta` 调用的闸门）的 100% 测试覆盖率 MUST
由 `tmp_path` fixture 确定性达成——每一行可执行代码的存在性测试 MUST 在 `tmp_path`
里自建所需输入（文件、目录、git 状态），MUST NOT 依赖仓库工作树里 gitignored 的
构建产物或测试输出残留（如 `coverage/`、各包 `dist/`、`typescript/.vitest/`）来
触发某行。本地绿而干净检出红即违规：覆盖率是 `pytest` 全量跑出来的，单脚本本地跑
绿不能证明干净检出也绿。

- 容差：纯语义约束，由 review Standards 轴人工核查（见「元规则 review 三轴」），
  无机器阈值——"覆盖率是否依赖工作树残留"无法用固定词表判定，唯一可靠的机器检测
  是干净克隆跑 `pnpm check`，本仓库以 CI（`actions/checkout` 全新检出）承担该检测。
- 反例锚点：`scripts/check_dead_paths.py` 的 `if not path.is_file()` 兜底行曾只被
  gitignored 的 vitest 残留目录（`typescript/.vitest/attachments/failure-screenshots/`
  下名为 `*.test.ts` 的目录）触发，干净检出无此残留致覆盖率掉到 99%。

#### Scenario: 兜底行由 fixture 覆盖不靠残留

- **WHEN** 治理脚本有一行只在"扫到名字像代码实为目录"等边缘输入下才执行
- **THEN** 该行 MUST 由 `tmp_path` 里自建的目录/文件触发，MUST NOT 依赖工作树里
  gitignored 残留——干净检出跑 `pnpm check` 覆盖率仍为 100%

#### Scenario: 本地绿不等于干净检出绿

- **WHEN** 某治理脚本改动后本地 `pnpm check` 全绿
- **AND** 其覆盖率依赖了仅本地存在的 gitignored 产物
- **THEN** 该改动视为未完成——CI 全新检出会因覆盖率不足 `fail_under` 而红，
  Standards 轴 MUST 打回并要求把触发条件移入 `tmp_path` fixture
