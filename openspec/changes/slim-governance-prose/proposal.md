# Proposal

## Why

「代码为唯一真相源」立规后，文档抄代码这一类漂移源已消除，但**治理文件互抄**
仍在制造漂移：`openspec/config.yaml` 用散文复述 `scripts/check_proposal.py` 的
判定逻辑（"同口径判定"六处），governance spec 用正文复述各闸门脚本的行为，
lessons-learned 账本复述已落成闸门的规则。近十四天改动最频繁的文件仍是
`project-governance/spec.md`、`config.yaml`、`CONTRIBUTING.md`——整理规矩本身
成了主要工作量。同时账本只进不出（1562 行、判据已定两月未执行），每个新会话
都要重读一遍。

## What Changes

- `openspec/config.yaml`：rules/guidance 中所有对脚本判定逻辑的散文复述删除，
  每条只留一句意图 + "判定以 `scripts/check_proposal.py` 为准"；Plan/ 瘦身条款
  加逐条核对限定，未完成任务行不得随章节删除。
- **BREAKING** governance spec：已被闸门全量强制的元规则收缩为一行"X 由
  `scripts/check_Y.py` 强制"+ 存在理由，删除复述脚本行为的正文与 Scenario。
  该收缩删 Scenario，delta 不支持（见 design.md「delta 形态」），按既有先例
  `2026-11-29`「scenario 标题改名（apply 态 sync 直改主 spec，不进 delta）」
  以 sync 期直改主 spec 承载，不进 specs delta。
- governance spec「元规则 规则生命周期」并入净增预算：新增 Requirement MUST
  同时申报收缩或退役一条既有条目，或写明为何净增。该改动保留全部既有 Scenario
  仅新增一条，走 MODIFIED delta。
- **BREAKING** lessons-learned spec「账本条目退役」：退役执行由"人逐条确认"改为
  agent 按三判据自主执行 + 映射表留痕 design.md + 人工发现制；门禁化退役的证据
  可引用覆盖该规则的既有闸门单测用例名，免现场手造违规样例。该改动删旧 Scenario
  「未经确认不得退役」，同按先例以 sync 期直改主 spec 承载，不进 specs delta。
- lessons-learned 账本：按三判据执行一次全量退役，删除满足判据的条目正文与
  `INDEX.md` 对应行（不留墓碑行）。
- `AGENTS.md`「不确定必须问」加判据驱动豁免：既有 spec/账本已写明判据的批量
  动作 agent 直接执行并留痕，无判据覆盖的语义决策仍问人。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `project-governance`: 「规则生命周期」并入净增预算（MODIFIED delta，保留全部
  既有 Scenario 仅新增一条）。闸门类元规则收缩与 lessons-learned「账本条目退役」
  改写均删 Scenario，delta 无法表达，按先例走 sync 期直改主 spec（见 design.md），
  故不在本段列 delta。

## Impact

- 文档：`openspec/config.yaml`、`openspec/specs/project-governance/spec.md`、
  `openspec/specs/lessons-learned/spec.md` 与其各 scope 分片及 `INDEX.md`、
  `AGENTS.md`。
- 闸门：`scripts/check_proposal.py`、`scripts/check_tasks.py`、
  `scripts/check_md.py`、`scripts/check_dead_paths.py`、`scripts/check_comments.py`
  等**不改代码**——收缩后 spec 以它们为唯一正文，脚本行为即验收标准。
- 无产品代码、无公开 API、无数据布局改动。

## Non-goals

- 不改任何闸门脚本的实现与判定口径（只删文档对它们的复述）。
- 不动铁律一~十五：那是代码里读不出来的产品契约，不是复述。
- 不放宽 proposal 四节必填税（Non-goals/Prior art/专家增补/已定裁决）与任务行
  `验证:` 要求。
- 不删 `Plan/` 任何未完成任务，不以行数或比例作为退役/收缩指标。
- 不新增闸门、不新增常驻文档、不引入分档流程。

## Prior art

- `openspec/specs/project-governance/spec.md`「元规则 代码为唯一真相源」——本
  change 把该条从"文档不得复述代码"延伸到"治理文件不得互抄"，判据沿用不另立。
- `openspec/specs/project-governance/spec.md`「元规则 最小规则原则」Scenario
  「已有门禁不再重述」——收缩动作的既有判据，本 change 是它的一次批量执行。
- `openspec/specs/lessons-learned/spec.md`「账本条目退役」三条判据——退役范围的
  既有定义，本 change 只改执行主体与证据形式，不改判据。
- `scripts/check_proposal.py` 模块 docstring——判定逻辑的唯一真相源，config.yaml
  的散文复述以此为替代对象。

## 专家增补

- 收缩前先跑 `python3 scripts/check_dead_paths.py`，确认被删散文里出现的脚本名
  与路径在收缩后仍被别处引用；否则收缩会制造新的死引用（该闸门现行态文档域
  会当场红，属可机检前提）。
- 退役清单里凡 `INDEX.md` 有行、分片正文已被此前 change 删过的条目（孤儿索引行），
  按同一判据一并清掉，避免留下"索引指向空文件段"的半退役态。
- 净增预算落点选既有「元规则 规则生命周期」（`openspec/specs/project-governance/spec.md`）
  而非新增 Requirement——这条规则第一次生效就靠合并而非净增，自证其可行性。

## 已定裁决

- `单change承载`：全部治理瘦身事项装一个 change，不拆多个（用户原话"Q7选B一个大的change"）。
- `Plan只删已完成`：Plan/ 承载未完成任务，删除前 MUST 逐条核对，未完成任务行保留或迁"待办"段；只删已完成/已定案条目（用户原话"plan文档都是没有完成的，随意删除就把未来的任务也给删除啦"）。
- `config删判定复述`：config.yaml 保留一句意图描述，判定细节全删，统一以"判定以 `scripts/check_proposal.py` 为准"收尾。
- `闸门元规则收缩一行`：已被闸门全量强制的元规则收缩为一行"X 由 `scripts/check_Y.py` 强制"+ 存在理由，Scenario 段删除。
- `账本按判据退役`：LL 退役由三判据驱动，无行数指标，目标是删除没用的部分（用户原话"Q4目标是删除没用的部分，不是砍一半，目的不能搞错啦"）；正文删除的同一 change 同步删 `INDEX.md` 对应行，不留墓碑。
- `退役agent操刀`：退役由 agent 按判据自主执行并留痕，人工发现问题才回滚；废除"人逐条确认""批量标签不构成确认"（用户原话"不能啥都依赖人类……必须由你来操刀，人类只有发现有问题才会提醒"）。
- `单测即退役证据`：门禁化退役的证据可引用覆盖该规则的既有闸门单测用例名，免现场手造违规样例。
- `一进一出预算`：新增 Requirement MUST 同时申报收缩或退役一条既有条目或写明净增理由；落点并入「元规则 规则生命周期」，范围限 governance spec 与 lessons-learned 账本新增。
- `判据驱动豁免`：有明文判据的批量治理动作 agent 直接执行不问人；无判据覆盖的语义决策（改铁律、改公开 API、改数据布局、许可变更、删未完成任务）仍问人。
- `proposal税不动`：proposal 四节必填与任务行 `验证:` 要求本轮不放宽。
- `delta形态入账本`：openspec delta 的 Scenario 限制与"sync 直改主 spec"处理法
  写入 lessons-learned 账本（workflow 分片新条目 + INDEX 同步），使后续 change
  起草时先扫 INDEX 即知，不再每次靠对话口头重申"不支持改名/删场景"（用户原话
  "补充一个任务就是把openspec的修改方式写入spec或者文档中的方案，省得每次都说不支持"）。
