# project-governance Specification Delta

## ADDED Requirements

### Requirement: 元规则 文档引用有效性机器闸门

文档与代码注释里的路径/命令引用 MUST 由机器判定有效性，MUST NOT 采信 agent 的
"已 grep 确认"散文。闸门分两层，均接进 `pnpm check:meta`（命令唯一定义处为根
`package.json`）：

- **常驻层** `scripts/check_dead_paths.py`：与任何 change 无关，每次 `pnpm check`
  必跑。扫描域为现行态文档（`openspec/specs/`、各 README、`CONTRIBUTING.md`）与
  代码注释中的路径 token。被检 token MUST 以真实文件扩展名结尾（`.rs`/`.py`/`.ts`/
  `.mjs`/`.json`/`.md`/`.toml`/`.yaml` 等）——裸目录泛指（`dist/`、`src/`、`tests/`
  这类只表"某类目录"概念、不指向具体文件者）MUST NOT 被检，否则误红。判据按文档性质二分：
  - **现行态文档与代码注释**：路径不存在即红——这些文本陈述当前现实。
  - **`Plan/`**：路径不存在且 git 历史（`git log --diff-filter=A`）里出现过即红
    （过时残留）；从未出现过则放行（未来计划文件）。
  - **lessons-learned 账本**（`openspec/specs/lessons-learned/`）MUST NOT 被检——
    账本按设计引用违规旧路径作反面证据，扫描等于销毁证据（与 `check_md.py` DECISION TAG
    的账本豁免、review 三轴的账本考古豁免同口径）。
  - 例外只收三类：外部仓库路径、构建生成物、spec 有意描述的未来文件（`planned`）。
    MUST 登记在 `scripts/dead_paths_allowlist.txt`，一行一条附理由；缺理由即红。
  - 相对路径判存在时 MUST 依次尝试仓库根、文件所在目录、最近的含 `package.json` 或
    `Cargo.toml` 的祖先目录——包内/crate 内相对路径（如 `browser/dist/values.generated.mjs`、
    `core/scripts/dump.rs`）真实存在，不解析即误红。
- **apply 层** `scripts/check_proposal.py`：`旧名清零`/`引用归位` 两条锚点的退役清单
  MUST 由脚本从本次 diff 推导——git R/D 路径、这些路径的 basename（仅当该 basename
  在全仓历史中唯一对应被改名者）、`package.json` script 键差集、`Cargo.toml`
  features/members 键差集。MUST NOT 由 agent 手写清单。打勾项由脚本自己全仓 grep
  判卷（扫描域含 `Plan/` 与代码注释，排除 `openspec/changes/archive/`、
  `target*`、`dist`、`node_modules`、`.venv`、`coverage`），命中即红并报文件+行号。

容差：存在性与退出码闸门，无数值阈值；扫描域排除表与 `scripts/check_md.py` 的
跳过目录口径一致，不另立一套。

#### Scenario: 现行态文档死路径即红

- **WHEN** `openspec/specs/` 或某 README 的正文出现一个以真实扩展名结尾、当前不存在
  且从未在 git 历史出现过的路径 token
- **THEN** `pnpm check:meta` 非零退出并报该文件与行号——写错的路径不因"从未存在"而放行

#### Scenario: Plan 里的未来路径放行

- **WHEN** `Plan/` 某文档提到一个当前不存在、git 历史里也从未出现过的路径
- **THEN** `pnpm check:meta` 通过——计划中待创建的文件不是死引用

#### Scenario: Plan 里的过时路径即红

- **WHEN** `Plan/` 某文档把一个 git 历史里存在过、现已消失的路径当现行事实提及
- **THEN** `pnpm check:meta` 非零退出并报该文件与行号——计划文档不豁免过时残留

#### Scenario: 账本证据引用豁免

- **WHEN** `openspec/specs/lessons-learned/` 某账本条目引用一个已退役的旧路径作反面证据
- **THEN** `pnpm check:meta` 不报错——账本扫描域整体豁免，改了等于销毁违规证据

#### Scenario: 裸目录泛指不检

- **WHEN** 现行态文档出现 `dist/`、`src/`、`tests/` 这类只表目录类别概念、不以真实
  文件扩展名结尾的裸目录 token
- **THEN** `pnpm check:meta` 不因此报错——被检 token MUST 以文件扩展名结尾，
  目录泛指无具体指向不作判定

#### Scenario: 同名活文件不误红

- **WHEN** 某退役路径的 basename 在仓库里仍有同名活文件（如 `publish_shell.mjs`
  住在 `browser/scripts/`）
- **THEN** 闸门不因该同名活文件报错——只有全路径或唯一 basename 才是有效信号

#### Scenario: 非唯一 basename 不查短名

- **WHEN** 某被改名文件的旧 basename 是通用名（`spec.md`、`test.sh` 这类在历史上
  对应过多个不同文件者）
- **THEN** apply 层不查该短名——避免同名活文件造成假红

#### Scenario: 消失的 script 键被机器列出

- **WHEN** 本次 diff 从某 `package.json` 删除了一个 script 键，而某活文件仍提及该键名
- **THEN** `pnpm check:meta` 非零退出并报该文件行号——裸符号退役不依赖 agent 申报

#### Scenario: 漏报不再可能

- **WHEN** agent 在 tasks.md 的 `旧名清零` 项里少写或漏写退役路径，随后打勾
- **THEN** `pnpm check:meta` 仍非零退出——退役清单由脚本从 diff 推导，与 agent 写了
  什么无关

#### Scenario: allowlist 缺理由即红

- **WHEN** `scripts/dead_paths_allowlist.txt` 某行没有理由说明，或所登记项不属于
  外部仓库路径/构建生成物/spec 有意描述的未来文件三类
- **THEN** `pnpm check:meta` 非零退出——例外清单不是"暂时不想修"的收纳处

#### Scenario: crate 内相对路径不误红

- **WHEN** 某 rust 代码注释引用一个 crate 内相对路径（如 `core/scripts/dump.rs` 的
  注释以 crate 内相对形式 scripts/dump.rs 引用），该文件相对其 `Cargo.toml` 祖先真实存在
- **THEN** `pnpm check:meta` 不报错——相对路径按最近的 `package.json`/`Cargo.toml` 祖先解析

#### Scenario: spec 描述的未来文件经 allowlist 放行

- **WHEN** live spec 引用一个尚未立项或尚未生成、但已在 allowlist 登记为 `planned`/
  `generated` 并附理由的路径（如 `oracle/gen_golden.py`）
- **THEN** `pnpm check:meta` 不报错——有意描述的未来态不是过时残留

#### Scenario: 归档历史不追溯

- **WHEN** `openspec/changes/archive/` 内的文档含已退役路径
- **THEN** 两层闸门均不报错——冻结历史是既成证据，扫描域排除该目录

## MODIFIED Requirements

### Requirement: 元规则 review 三轴

合并前 review MUST 三轴并行，逐轴给出结论：

- **Standards**：对照本 spec 全部铁律与元规则 + 代码坏味道；其中
  「元规则 代码只写使用信息」的**语义层考古**（历史归因、口径变更叙述、
  契约声明与历史归因的区分）由本轴 AI 审查承担——门禁只拦固定形态标记，
  需理解上下文才能判定的考古文字在本轴逐行核查本次 diff；`openspec/`
  下的 archive、lessons-learned 账本与 `Plan/` 不在本轴考古审查范围
  （冻结历史与临时笔记）。diff 之外的全文考古由「diff 审后专职全文考古
  步骤」收口（见下方 Scenario 与 health-check spec）。
- **Spec**：对照本 change 的 `specs/` delta 逐条核实现是否落地；
- **Lessons**：对照 lessons-learned 账本 INDEX 逐条核对，命中即打回，
  并按该条目的复发检测方法复验。

任一轴命中违规即打回，不得以"其余轴通过"抵销。跨绑定改动另跑
`pnpm test:cross`；CI 全绿是合并前置条件。三轴的执行者是 agent，
人只看结论表。

**结论须附证据**：任一轴给出"通过"结论时 MUST 附该结论所依据的**实际执行记录**
——跑过的命令原文与其原始输出（含退出码）、或核对过的文件+行号清单。无执行记录的
"已审/已核对/确认无误"视为该轴未执行，等同打回。本条把"agent 自报完成"与
"机器/命令可复核的完成"分开：机械判定 MUST 由闸门脚本承担，语义判断 MAY 由 agent
承担但 MUST 留可复跑的证据。

#### Scenario: 命中账本即打回

- **WHEN** Lessons 轴发现改动命中 INDEX 某条目的情形
- **THEN** 打回该改动，按该条目登记的检测方法复验后重新 review

#### Scenario: 轴间不可抵销

- **WHEN** 某轴判违规而其余轴通过
- **THEN** 仍打回——三轴是并列闸门，不是加权评分

#### Scenario: spec 与实现脱节即打回

- **WHEN** Spec 轴发现 delta 中某 Requirement 在代码无对应落地
- **THEN** 判不完成，要求补实现或撤该 Requirement

#### Scenario: 语义考古由 Standards 轴打回

- **WHEN** Standards 轴发现本次 diff 改动的行内含门禁词表未覆盖的语义考古
  （历史归因、口径变更叙述）
- **THEN** 该轴判违规打回，要求改写为只陈述当前契约——不因"门禁未报"而放行

#### Scenario: diff 审后专职全文考古步骤

- **WHEN** 三轴 review（审 diff）完成
- **THEN** MUST 另有一道专职步骤对 diff 触碰文件的**全文**做语义考古审查
  （机制与只读纪律见 health-check spec 的 apply 态体检）——三轴审 diff
  确认本次变更准确有效，专职步骤收口"被触碰但不在 diff 内"的旧考古，
  两步分工不可互相替代

#### Scenario: 冻结历史与临时笔记不入考古审查

- **WHEN** Standards 轴审查范围涉及 `openspec/changes/archive/`、
  lessons-learned 账本或 `Plan/`
- **THEN** 不对这些位置做语义考古打回——冻结历史证据与在途临时笔记豁免

#### Scenario: 无执行记录的通过结论视为未审

- **WHEN** 某轴给出"通过"但未附实际执行记录（命令原文 + 原始输出/退出码，
  或核对过的文件+行号清单）
- **THEN** 该轴判未执行并打回——散文式"已核对确认"不构成审查证据
