# project-governance Specification Delta

## MODIFIED Requirements

### Requirement: 元规则 文档引用有效性机器闸门

文档与代码注释里的路径/命令引用 MUST 由机器判定有效性，MUST NOT 采信 agent 的
"已 grep 确认"散文。闸门分两层，均接进 `pnpm check:meta`（命令唯一定义处为根
`package.json`）：

- **常驻层** `scripts/check_dead_paths.py`：与任何 change 无关，每次 `pnpm check`
  必跑。扫描域为现行态文档（`openspec/specs/`、各 README、`CONTRIBUTING.md`）与
  代码注释中的路径 token。被检 token MUST 以真实文件扩展名结尾（`.rs`/`.py`/`.ts`/
  `.mjs`/`.json`/`.md`/`.toml`/`.yaml` 等）——裸目录泛指（`dist/`、`src/`、`tests/`
  这类只表"某类目录"概念、不指向具体文件者）MUST NOT 被检，否则误红。判据按文档
  性质二分：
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
  MUST 由脚本从本次 diff 推导——改名/移动/删除的文件路径、这些路径的 basename（仅当该
  basename 在全仓历史中唯一对应被改名者）、`package.json` script 键差集、`Cargo.toml`
  features/members 键差集。MUST NOT 由 agent 手写清单。打勾项由脚本自己全仓 grep
  判卷（扫描域含 `Plan/` 与代码注释，排除 `openspec/changes/archive/`、
  `target*`、`dist`、`node_modules`、`.venv`、`coverage`），命中即红并报文件+行号。

  该 diff 的基线 MUST 是「本 change 首次提交的前一个 commit」，MUST NOT 是 `HEAD`——
  基线取 `HEAD` 时改动一旦 commit，工作区变干净、diff 报空，已提交的改名/删除全部漏检
  （门禁"看不见却显示通过"）。基线由脚本机器推导：取本 change 目录
  （`openspec/changes/<name>/*`）首次提交的前一个 commit；改名识别 MUST 显式开启
  （`-M`），不依赖各人 git 配置。change 目录尚无任何提交（纯起草期）或基线推导失败
  （如 CI 浅克隆取不到历史、目录已归档移入 `archive/`）时 MUST 回退 `HEAD`，且回退
  MUST 向 stderr 出声说明「已提交改动不在核对范围内」，MUST NOT 静默。

  清单 MUST 先由脚本算出再判卷：清单非空时，收尾任务申报「不适用」MUST 即红——
  MUST NOT 存在"写一句不适用就让门禁闭嘴"的自报出口；清单为空时该任务无需申报即放行。

容差：存在性与退出码闸门，无数值阈值；扫描域排除表与 `scripts/check_md.py` 的
跳过目录口径一致，不另立一套。

#### Scenario: 已提交的改名删除仍被核对

- **WHEN** 某 change 在 apply 期已 commit 了文件改名/删除，工作区干净，收尾跑
  `scripts/check_proposal.py`
- **THEN** 闸门仍以「本 change 首提交父」为基线推导出该改名/删除路径并核对清单——
  改动 commit 后门禁不失效

#### Scenario: 清单非空却申报不适用即红

- **WHEN** 机器清单非空（本 change 确有改名/移动/删除的文件），而收尾任务行申报「不适用」
- **THEN** `pnpm check:meta` 非零退出——不存在"写不适用即放行"的自报出口

#### Scenario: 基线推不出时回退并出声

- **WHEN** 脚本无法定位本 change 首提交（纯起草期无提交、CI 浅克隆取不到历史、或目录
  已归档）
- **THEN** 回退以 `HEAD` 为基线，且向 stderr 打印一行说明已提交改动不在核对范围内——
  回退不静默，避免把失明重新放回而无人知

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
- **THEN** `pnpm check:meta` 不因此报错——被检 token MUST 以文件扩展名结尾，目录泛指
  无具体指向不作判定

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
