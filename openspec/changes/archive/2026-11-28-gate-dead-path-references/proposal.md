# Proposal

## Why

`extract-node-package` 的 apply 收尾把 `旧名清零`/`引用归位` 打勾并声称"全仓 grep
确认零残留"，事后仍发现多处旧路径当现行事实陈述（`Plan/发布许可打包.md:12,23` 仍列
已退役的 `typescript/native`、`typescript/wasm`；`node/test/memory-lifecycle.test.ts:6`
注释引用已改名的 `vitest.native.config.ts`）。根因是两条锚点的"完成"由 agent 自报散文，
`scripts/check_proposal.py` 只校验锚点存在与 R/D 清单完整性，没有任何机器复核；且全仓
**没有任何常驻闸门会回头查文档里的路径是否还存在**，所以与改名无关的死引用
（`Plan/测试规划.md:5,264` 写 `oracle/scripts/compare_cross.py`，实际文件在
`oracle/compare_cross.py`）根本不在任何闸门视野内。文档一旦不能保持正确，spec 就失去
存在意义，故把"引用是否有效"变成每次 `pnpm check` 必跑的机器闸门。

## What Changes

- 新增常驻闸门 `scripts/check_dead_paths.py`（接进 `pnpm check:meta`）：扫现行态文档
  （`openspec/specs/`、各 README、`CONTRIBUTING.md`）与代码注释里的路径 token，
  不存在即红；`Plan/` 用另一条判据（历史上存在过 = 过时残留即红，从未存在 = 未来计划放行）。
- 改造 `scripts/check_proposal.py`：`旧名清零`/`引用归位` 的退役清单不再由 agent 手写，
  改由脚本从 git diff 推导（R/D 路径 + 唯一 basename + `package.json` script 键差集 +
  `Cargo.toml` features/members 键差集），并由脚本自己全仓 grep 判卷，命中即红给文件行号。
- 新增 `scripts/dead_paths_allowlist.txt`：只放外部仓库路径、构建生成物、spec 有意
  描述的未来文件三类真例外，一行一条带理由。
- governance spec 新增 Requirement「元规则 文档引用有效性机器闸门」，并在
  「元规则 review 三轴」补"审查结论须附命令证据"条款。
- `openspec/config.yaml` 的 `旧名清零`/`引用归位` 两条锚点措辞改为"完成 = 闸门 exit 0"。
- 修存量死引用与空 glob：`openspec/specs/ci-matrix/spec.md:21` 的 `typescript/*/src`、
  `:319` 的退役叙述 Scenario、`Plan/发布许可打包.md:12,23`、`Plan/测试规划.md:5,264`、
  `node/test/memory-lifecycle.test.ts:6`。
- 删除两份使命已尽的 Plan 文档（结论吸收进本 change 工件）：
  `Plan/收尾旧名残留机器闸门.md`、`Plan/归档体检-extract-node-package.md`。

## Capabilities

### New Capabilities

（无——本 change 的约束属文档/流程元约束，按「元规则 规则生命周期」归层路由进
governance 元规则段，不新造能力目录。）

### Modified Capabilities

- `project-governance`: 新增 Requirement「元规则 文档引用有效性机器闸门」（死路径判据、
  Plan/ 双规则、allowlist 须带理由、退役清单机器推导）；MODIFIED「元规则 review 三轴」
  增加"无命令证据的已审视为未审"。
- `ci-matrix`: MODIFIED「五格构建矩阵」修正 doctest 豁免条款的 grep 范围（`typescript/*/src`
  恒空 → 实际源码目录）；MODIFIED「CI 接线闸门根级口径」把两条退役叙述 Scenario 改写为
  正向断言。

## Impact

- 脚本：新增 `scripts/check_dead_paths.py`、`scripts/dead_paths_allowlist.txt`；
  改 `scripts/check_proposal.py`。
- 单测：新增 `scripts/tests/test_check_dead_paths.py`、扩 `scripts/tests/test_check_proposal.py`；
  并把 `check_dead_paths` 加进根 `pyproject.toml` 的 `[tool.coverage.run] source` 名单
  （该名单与 `fail_under = 100` 是治理脚本覆盖率地板的唯一真相源）。
- 闸门接线：根 `package.json` 的 `check:meta`（命令唯一定义处）；`ci.yml` 无需改——
  lint job 跑同一个 `pnpm check`，新脚本自动获得 pre-commit + CI 双重执行。
- 文档：governance spec、ci-matrix spec、`openspec/config.yaml`、上述存量修复文件、
  两份 Plan 删除。
- 受影响铁律/元规则：「元规则 优先级与单一真相源」「元规则 代码只写使用信息」
  「元规则 review 三轴」「元规则 apply guidance 收尾覆盖门禁」。

## Non-goals

- 不改产品代码、公开 API、数据布局与四端绑定行为——纯治理闸门与文档事实修复。
- 不做语义级考古改写的机器化：`CONTRIBUTING.md:14` 布局表复述、`Plan/总体计划.md:25`
  缺目录列举、`workspace-layout/spec.md` 与 `ci-matrix` 其余"不再持有/旧规则已退役"
  叙述、`core/Cargo.toml:17-18` 考古注释——这些不含路径 token，机器判不了，
  留给后续独立的文档清理 change（其待修清单由本 change `tasks.md` 承载，防随 Plan 删除蒸发）。
- 不查非唯一 basename（`spec.md`、`test.sh` 这类通用名）——命中同名活文件必假红。
- 不引入 subagent 分工：机械判定交脚本，语义审查靠 review 证据纪律。
- 不动 `openspec/changes/archive/`（冻结历史，新闸门扫描域排除）。

## Prior art

- Linux 内核 `tools/docs/documentation-file-ref-check`：文档内文件路径引用的存在性
  检查，随 `make refcheckdocs` 跑——与本 change 第 3 层同机制，已查证其在用
  （`Documentation/Makefile` 的 `refcheckdocs` 目标）。
- Sphinx `nitpicky` 模式与 `linkcheck` builder：把"引用是否可解析"变成构建期强制
  检查，配 `nitpick_ignore` 例外清单——对应本 change 的 allowlist 设计
  （[Sphinx 配置文档](https://www.sphinx-doc.org/en/master/usage/configuration.html)）。
- 仓内同构先例：`scripts/versions/restrictions.json`（例外清单外置为数据文件）、
  `scripts/check_comments.py`（英文区 CJK 机器闸门，见「元规则 语言分区机器闸门」）。

## 专家增补

- 退役清单里加 `package.json` **script 键差集**与 `Cargo.toml` **features/members 键差集**：
  裸符号改名不在 git name-status 里，只查路径会漏掉 `build:native` 这类消失的命令名；
  键差集由 `scripts/check_proposal.py` 从 diff 两侧 manifest 直接算出，agent 无从漏报。
- basename 匹配前先算**全仓唯一性**：`scripts/check_proposal.py` 只在旧 basename 于
  git 历史中只对应被改名文件时才查短名，否则 `spec.md`/`test.sh` 必假红——
  假红会让人开始怀疑闸门，比漏报更致命。
- `git log --diff-filter=A --name-only` 取"历史上存在过的路径全集"实测 0.054s/695 条
  （`scripts/check_dead_paths.py` 缓存一次即可），用它区分"过时残留"与"从未存在的
  未来计划/外部路径"，使 `Plan/` 不需要逐条 allowlist。
- 新闸门上线当天必然红：先在 `scripts/tests/test_check_dead_paths.py` 写注入死路径的
  负例（断言红并指名文件行号），再跑真实仓看存量命中集与体检发现逐条对上——
  负例先于正例，防"闸门从没生效却显示绿"。
- `check_md.py` 已有 BROKEN FILE/ARCHIVE PATH 两条链接级检查，新闸门 MUST 复用其
  跳过目录与代码块豁免口径（`scripts/check_md.py` 的 SKIP 逻辑），否则两套扫描域漂移。

## 已定裁决

- `退役清单机器推导`：`旧名清零`/`引用归位` 的旧名清单由脚本从 git diff 与 manifest
  键差集推导，agent 不再手写申报块；打勾项由脚本自己全仓 grep 判卷。
- `唯一 basename 才查`：短名匹配仅对全仓唯一的旧 basename 生效，通用名不查。
- `双规则判据`：现行态文档与代码注释用「路径不存在即红」；`Plan/` 用「历史上存在过
  且现已消失即红，从未存在放行」——豁免未来计划、不豁免过时残留。
- `仅扩展名 token 才检`：被检路径 token MUST 以真实文件扩展名结尾；裸目录泛指
  （`dist/`、`src/`、`tests/`）不检——实测「或 `/` 结尾」分支产生 30 条误红（人工裁决
  2026-11-28，取代原「目录前缀判据」；纯目录退役名由 apply 层从 git R/D 推导覆盖）。
- `账本证据豁免`：`openspec/specs/lessons-learned/` 整体不扫——账本按设计引用违规旧路径
  作反面证据，扫描即销毁证据（与 `check_md.py` DECISION TAG 账本豁免、review 三轴账本
  考古豁免同口径；人工裁决 2026-11-28）。
- `常驻死引用闸门`：新增 `scripts/check_dead_paths.py`，接进 `pnpm check:meta`，
  与任何 change 无关、每次提交必跑。
- `脚本名大白话`：新脚本命名 `check_dead_paths.py`（dead path 为 Linux/Sphinx 生态
  通用说法），例外清单 `scripts/dead_paths_allowlist.txt`。
- `扫描域含代码注释`：两层闸门的扫描域都含代码注释（`node/test/memory-lifecycle.test.ts:6`
  的漏网正发生在注释里）。
- `审查附证据入三轴`：review 每个"通过"结论 MUST 附实际跑过的命令与原始输出，
  无证据的"已审"视为未审。
- `禁止复述机器比对砍除`：常驻层不做 script/成员名复述比对——实测 8 命中全为误红
  （`pypi:python`/`cargo:rustc` 是版本登记前缀、`test:rs:cov` 是举例文本、`test:package`
  是否定句），零真命中；退役 script 名已由 apply 层从 git diff 的 manifest 键差集覆盖，
  常驻层不重复（人工裁决 2026-11-28，取代原「禁止复述机器比对」）。
- `crate 相对路径解析`：判存在时除 `package.json` 祖先外，MUST 也回溯含 `Cargo.toml` 的
  最近祖先——rust crate 注释里的 crate 内相对路径（`scripts/dump.rs`、`src/bin/stub_gen.rs`）
  真实存在，不解析即误红（人工裁决 2026-11-28）。
- `allowlist 三类`：例外清单收外部仓库路径、构建生成物、spec 有意描述的未来文件
  （`planned`）三类，各带理由；第三类专供 live spec 引用尚未立项/未生成的路径
  （`oracle/gen_golden.py`、`oracle/*uv.lock`），区别于"过时残留"（人工裁决 2026-11-28）。
- `Plan 已完成段删除`：`Plan/` 里"已完成"小节引用退役路径属如实历史叙述，处置=删除该
  已完成段（使命已尽），不给 Plan/ 加豁免——Plan/ git 历史判据保留不变（人工裁决 2026-11-28）。
- `存量死引用随闸门修`：新闸门上线前把已实证的存量死引用一次修完，不用 allowlist 放行。
- `两份体检 Plan 删除`：`Plan/收尾旧名残留机器闸门.md` 与 `Plan/归档体检-extract-node-package.md`
  随本 change 删除，其未执行待修项先迁入后续文档清理 change 的 tasks.md（信息不蒸发）。
- `锚点措辞改闸门判卷`：`openspec/config.yaml` 两条锚点措辞改为"完成 = 闸门 exit 0"。
- `check:meta 接线位次`：`check_dead_paths.py` 接在 `check_comments.py` 之后、
  `check_proposal.py` 之前（同族检查相邻）。
- `skip-archive-health-check`：本 change 归档时跳过 health-check spec 的 archive 态全项目
  体检（人工裁决 2026-11-28）；apply 态被触碰文件体检照常执行，不受本裁决影响。
