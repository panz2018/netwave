# Proposal

## Why

agent 反复把用户没说过的话当成用户指令：用户只点名"提交"，agent 却复述成"用户说继续"
再去追问"继续什么任务"，或在干完后擅自追加"下一步做哪个"。跨多个 session 复发
（bdf0e156、bdbe5bda、本会话）。这是凭空给用户加指令——今天能把没说过的"继续"安到
用户头上，明天就能把没说过的破坏性动作安上去并执行，直接摧毁信任。AGENTS.md 现有
「动词=授权全集」只列写操作禁止项、「不确定必须问」又把提问豁免成无害，二者之间的缝
隙放行了"提问/复述里预设未点名动作"。

## What Changes

- AGENTS.md 硬护栏「动词=授权全集」段新增一条**引用即举证**判据：执行写操作、或在
  回复中转述用户指令（"用户说X / 你要我X"）前，MUST 能加引号引用用户原话片段作依据；
  引不出原话 = 该指令不存在 = 既不执行也不提问。禁止把未点名的动作（继续/下一步/归档）
  当成用户说过的话。
- lessons-learned workflow 分片 + INDEX 新增 LL-118，记录该行为类防复发条；诚实写明
  本病无法 `pnpm check` 门禁化（臆造指令不进仓库），属准则层约束，兜底为人工当场纠正。
- 删除 `Plan/提问预设下一步越权.md`（结论被 AGENTS.md + LL-118 吸收，追溯靠 git log）。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无——本 change 只改 AGENTS.md（agent 行为准则）与 lessons-learned 账本，不改任何
spec 级可观测行为，故 `.openspec.yaml` 设 `skip_specs: true`。

## Impact

- `AGENTS.md`「动词=授权全集」段（新增一条）。
- `openspec/specs/lessons-learned/workflow.md` + `INDEX.md`（新增 LL-118）。
- 删除 `Plan/提问预设下一步越权.md`。
- 全部为 `.md`，收尾必跑 `pnpm check:md`。

## Non-goals

- 不实现任何机器门禁：臆造指令是对话输出、不进仓库，无脚本可扫；本 change 只做准则层
  约束（AGENTS.md + LL），不假装能 `pnpm check` 拦住。
- 不改 governance spec：agent 对话纪律非工程硬约束，spec 装不下"扫描 agent 输出"。
- 不重写 `Plan/提问预设下一步越权.md` 的措辞：按 Plan 生命周期整篇删除，不留改写版。

## Prior art

- 仓库内 `Plan/提问预设下一步越权.md`：本 change 的问题陈述与根因分析来源。
- 仓库内 `AGENTS.md`「动词=授权全集」「不确定必须问」两段：被堵缝隙的现有规则。
- 仓库内 `openspec/specs/lessons-learned/workflow.md` LL-061/LL-073/LL-089：行为类
  错误进 workflow 分片的既有先例。

## 专家增补

- 顶尖专家会把"举证"做成**可被人工/review 当场抓的形式**：要求执行写操作前回复里先
  出现加引号的用户原话片段，漏引用即视为越权——落点在 `AGENTS.md`「动词=授权全集」段，
  使"凭空执行"变成"没举证就不许动手"。
- 专家会同时堵住**转述/提问**这条缝（不只是写操作），否则"用户说继续"这类复述仍可从
  `AGENTS.md`「不确定必须问」段的提问豁免溜过。

## 已定裁决

- `引用即举证`：核心机制——执行写操作或转述用户指令前，MUST 加引号引用用户原话片段作
  依据；引不出 = 指令不存在 = 既不执行也不提问。
- `逐字引原话`：举证形式为加引号的用户原话片段，禁意译（意译正是本次病根）。
- `覆盖执行与转述`：举证同时覆盖"执行写操作"与"在回复里转述/提问用户指令"两处。
- `落动词授权全集段`：规则落 AGENTS.md 硬护栏「动词=授权全集」段末尾，作为其可执行判据。
- `记LL-118`：在 lessons-learned workflow 分片 + INDEX 新增 LL-118 作行为类防复发条。
- `删Plan文件`：apply 时整篇删除 `Plan/提问预设下一步越权.md`，不改写宽。
- `change命名`：承载 change 名为 `enforce-cite-user-before-acting`。
- `跳过归档体检`：本 change 归档时跳过 health-check spec 的 archive 态全项目存量体检
  （人工点名，2026-11-29）；apply 态被触碰文件体检（tasks.md 4.5）不受影响照常执行。
