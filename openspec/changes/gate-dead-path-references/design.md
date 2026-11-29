# Design

## Context

See proposal.md - Why. 本节只交代决定做法的现状事实：

- `scripts/check_proposal.py` 现有 `renamed_or_deleted_files()`（读
  `git diff --name-status HEAD`）与 `check_reference_relocation()`（只查 R/D 路径是否
  出现在打勾的 `引用归位` 任务文本里）。它耦合 git 状态，故必须在 commit 前跑。
- `scripts/check_md.py` 已有链接级检查（BROKEN FILE / BAD ANCHOR / ARCHIVE PATH）与
  跳过目录口径；新闸门 MUST 复用同一套排除表，避免两套扫描域漂移。
- `scripts/check_comments.py` 已按后缀扫全行（CJK 闸门），其"扫描面 + 豁免目录"机制
  可直接照搬给路径 token 扫描。
- 实测数据（本 change 立项前跑过，证据见 proposal.md - 专家增补）：现行态 md 的死路径
  命中集中在个位数；代码注释加"扩展名结尾"过滤后从 173 降到 22，其中真死引用与合法项
  （生成物、包内相对路径、测试夹具）约各半；`git log --diff-filter=A --name-only`
  全量 695 条路径耗时 0.054s。
- 根 `pyproject.toml` 的 `[tool.coverage.run] source` 逐个点名治理脚本
  （`coverage_gate`、`check_comments`、`check_ci`、`check_proposal`、`check_py` 等），
  `[tool.coverage.report] fail_under = 100`——新脚本 MUST 被点名进该名单才受地板约束。

## Goals / Non-Goals

**Goals:**

- "完成"的判据从 agent 散文变成脚本 exit 0；agent 少报、漏报、不报都无法让闸门转绿。
- 死引用最迟在下一次 `pnpm check`（pre-commit hook + CI lint job）当场红，不靠事后体检。
- 误红率压到"人愿意读"的水平：宁可漏报也不制造噪声墙——但退役清单这一项例外（漏报比
  误报糟，见「唯一 basename 才查」裁决的适用边界）。

**Non-Goals:**

- 不做语义判定（"这句话是不是历史叙述"）——机器只判存在性与键存在性。
- 不改 `check_md.py` 的既有检查项，只复用其排除表口径。
- 不为 `Plan/` 里的未来文件建 allowlist（由 git 历史判据自动放行）。

## Decisions

### 退役清单从 diff 推导而非 agent 手写

`scripts/check_proposal.py` 新增 `retired_names(change_dir)`，返回四个来源的并集：
git R/D 路径、这些路径的 basename（仅唯一者）、diff 两侧 `package.json` 的 script 键差集、
diff 两侧 `Cargo.toml` 的 `[workspace] members` 与 `[features]` 键差集。打勾的
`旧名清零`/`引用归位` 任务存在时，脚本拿这份清单自己去全仓 grep。

替代方案：保留 agent 手写申报块、只加机器复核（初稿做法）。否决理由——
`node/test/memory-lifecycle.test.ts:6` 引用的 `vitest.native.config.ts` 既不在申报清单里、
也不是可匹配的全路径，手写清单本身就是漏洞源；复核一份可能漏报的清单等于复核 agent 的
注意力。

### 双规则判据：现行态用存在性，Plan 用 git 历史

`scripts/check_dead_paths.py` 按文件位置选判据。现行态文档与代码注释：token 指向的路径
不存在即红。`Plan/`：不存在且 `git log --diff-filter=A` 里出现过才红。

替代方案：全仓统一用存在性判据 + `Plan/` 逐条 allowlist。否决理由——`Plan/` 的语义就是
未执行任务，逐条登记等于给每个计划项加税；统一用历史判据则放过 `oracle/scripts/compare_cross.py`
这类"路径压根写错"的情形（实测该路径从未存在）。

历史全集一次 `git log` 取回内存做集合查询，不逐 token 调 git（实测全量 0.054s，
逐 token 调用会退化成秒级 × 命中数）。

### token 识别：仅扩展名结尾

路径 token 的识别条件收紧为"以已知文件扩展名结尾"（`.rs`/`.py`/`.ts`/`.mjs`/`.json`/
`.md`/`.toml`/`.yaml` 等）。实测两阶段：无过滤时代码注释里 `m/s`、`re/im`、`1/3` 这类
单位与分数全部误红（173 条）；曾考虑加"或 `/` 结尾表目录"分支，但 apply 期实测该分支
让现行态文档多出 30 条误红（`dist/`、`src/`、`tests/`、`archive/` 这类裸目录泛指只表
"某类目录"概念、不指向具体文件），故砍掉斜杠分支，只认扩展名结尾（人工裁决 2026-11-28）。
代价：`typescript/native/` 这类纯目录退役名常驻层抓不到——由 apply 层从 git R/D 推导清单覆盖，
不靠 token 识别。

替代方案：宽松匹配 + 大 allowlist。否决理由——allowlist 会膨胀成噪声收纳处，
且每加一条都要人判断，成本转嫁给 review。

### 账本整体豁免扫描

`openspec/specs/lessons-learned/` 不纳入常驻层扫描域。账本条目按设计引用违规旧路径作
反面证据（实测 9 条命中，如 `docs.md:67` 引用已退役的 `typescript/test/global-drain-profraw.ts`、
`workflow.md:333` 引用已删的 `Plan/体检-2026-11-15.md`），扫描即逼人或改（销毁证据）或
逐条 allowlist。与 `check_md.py` 的 DECISION TAG 账本豁免、review 三轴的账本考古豁免同口径
（人工裁决 2026-11-28）。

### 相对路径按所在包根/crate 根解析

`browser/scripts/gen_values.mjs` 注释里的 `dist/values.generated.mjs` 指包内路径，
`core/scripts/dump.rs` 注释里的 `scripts/dump.rs` 指 crate 内路径。判存在时依次尝试：
仓库根、该文件所在目录、其最近的含 `package.json` 或 `Cargo.toml` 的祖先目录。
四者都不存在才算死（人工裁决 2026-11-28：补 `Cargo.toml` 祖先，否则 rust crate
注释里的 crate 内相对路径全误红）。

### allowlist 只收三类且必须带理由

`scripts/dead_paths_allowlist.txt` 一行一条 `<glob> # <类别>: <理由>`。加载时校验：理由非空，
且类别属于 `external`（外部仓库路径）、`generated`（构建生成物）、`planned`（spec 有意
描述的未来文件）三类之一，否则红。第三类专供 live spec 引用尚未立项/未生成的路径
（`oracle/gen_golden.py` 另行立项、`oracle/*uv.lock` 环境未建），区别于"过时残留"——
前者是 spec 明确标注的未来态，后者是把退役名当现行事实（人工裁决 2026-11-28）。

替代方案：写在脚本里的常量。否决理由——例外是给未来人读的"为什么这行合法"，
塞进代码容易被当实现细节随手删。

### 常驻层不做 script/成员名复述比对

初稿曾让 `check_dead_paths.py` 校验文档提到的 script 名/成员名在 manifest 中存在。
apply 期实测：8 命中全为误红——`pypi:python`/`cargo:rustc`/`pypi:numpy`/`npm:tsdown`
是版本登记前缀（非 pnpm script），`test:rs:cov` 是举例文本，`test:package` 出现在
"不再单设 test:package"的否定句里；零真命中。退役 script 名已由 apply 层
`check_proposal.py` 从 git diff 的 manifest 键差集覆盖，常驻层重复只会制造噪声墙
（人工裁决 2026-11-28，砍除该子检查）。

### 接线位次与 ci.yml 零改动

`check_dead_paths.py` 插在根 `package.json` 的 `check:meta` 里 `check_comments.py` 之后、
`check_proposal.py` 之前。CI lint job 跑同一个 `pnpm check`，故 ci.yml 无需改；
apply 时核对这一事实（读 `.github/workflows/ci.yml` 的 lint job 步骤）。

### Scenario 改名走"保留旧标题 + 归档后手改主 spec"

`openspec/specs/ci-matrix/spec.md:316` 的 Scenario「旧 typescript 级规则退役不误报」
要改写为正向断言。openspec 的 MODIFIED Requirement 是整块替换且不支持 Scenario 改名
（validate 报 omits scenario），故 delta 保留旧标题、正文写新内容，改名动作记进
tasks.md 的归档后步骤。实测该标题在活文件里无入站锚点引用（grep 只命中定义处本身），
改名零爆炸半径。

## Risks / Trade-offs

- 新闸门上线当天必红（存量死引用）→ 先写注入负例单测证明闸门真会红，再跑真实仓取存量
  命中集，逐条修完转绿；不用 allowlist 放行存量。
- 代码注释里的生成物路径（`netwave/_netwave.pyi`、`OUT_DIR/enums.rs`）会被判死 →
  进 allowlist 的"构建生成物"类，apply 时一次登记齐。
- `git log --diff-filter=A` 判据对 squash/浅克隆仓库可能失真 → 本仓为完整历史；
  脚本在 git 不可用时降级为"跳过 Plan/ 判据并打印一行提示"，不静默当绿。
- basename 唯一性判定依赖 git 历史全集 → 与上一条共用同一次 `git log` 结果，
  不额外增加成本。
- 退役清单依赖未提交 diff（`git diff HEAD`）→ 沿用现有 `引用归位` 的"必须在 commit 前跑"
  纪律，锚点措辞里写明；漏跑由 `check_proposal.py` 的锚点覆盖检查兜底存在性。
- 常驻层扫代码注释可能拖慢 `check:meta` → 扫描面按后缀过滤（`.rs`/`.py`/`.ts`/`.mjs`/
  `.sh`/`.md`），且只扫注释行与 md 正文；实测全仓该量级在亚秒级。

## Migration Plan

无部署与数据迁移：闸门脚本随 commit 生效，pre-commit hook 与 CI 自动执行。
回滚 = revert 该 commit（新脚本从 `check:meta` 链里消失）。

## Open Questions

无。
