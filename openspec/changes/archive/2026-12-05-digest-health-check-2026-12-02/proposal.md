# Proposal

## Why

`Plan/体检-2026-12-02.md` 的 archive 态体检报出五条硬伤，复核至今全部成立：
governance spec 铁律四把一套**从未进过 git 的机制**（`oracle/uv.lock`、
`gen_golden.py`、CI golden 现算）写成 MUST 既成事实；`Plan/总体计划.md:62`
更声称"四端 golden 全绿"，而四端测试目录零 golden 引用、`gen_golden.py`
在 `git log --all` 中从未出现——这是"虚假完成声明"病灶的活实例。另有两处
规则正文重复违反单一真相源、两处 Plan/ 章节结论已吸收未删。本 change 一次性
消化这些文档级发现，使常驻文档断言与环境实测一致。

## What Changes

- 铁律四（`openspec/specs/project-governance/spec.md:74-95`）改为**条件式**：
  golden 机制落地后 MUST 由 uv lock 钉版、MUST CI 现算不入库；写明现状机制
  未落地，路径去硬编码（让 `Plan/测试规划.md` §golden 独占精确路径）。
- `Plan/总体计划.md:57-62`、`Plan/功能覆盖规划.md:145` 的"已交付"口径改为
  现状事实：oracle 布局 + manifest + cross 阅卷 = 已交付；uv 环境 /
  gen_golden / golden 轴 = 未实施，指向 `Plan/测试规划.md` §golden。
- `openspec/config.yaml:65-74` worker/reviewer 段删复述正文，只留指向
  governance spec「元规则 任务完成须独立核验」的一句指针。
- `openspec/config.yaml` archive guidance「不阻塞归档」改为「MUST 执行；
  其发现不追溯影响已完成的归档」（即 `根治虚假完成声明-2026-12-03.md` §六）。
- `AGENTS.md:160-162`「Plan/ 生命周期」删三条正文复述，留指向 config.yaml
  的指针 + "新改进想法先落 Plan/"一句（非复述，删则丢规则）。
- `Plan/测试规划.md`「I/O 边界与编码契约」节只删已落地部分（字符串/字节
  边界与编码契约，契约已进 touchstone-core spec），未落地的文件边界设计
  决策保留为「文件边界动词设计决策（未落地）」节；指向原节的内部锚点改指
  该 spec。
- 删 `Plan/总体计划.md:65-68`「公开面收敛（同期）」段（已交付）。
- 新增一条 LL 到 `lessons-learned/workflow.md` + INDEX：交付声明 MUST 有
  可复跑命令背书（"四端 golden 全绿"凭空声明的防复发）。
- 收尾删 `Plan/体检-2026-12-02.md` 自身（发现全部吸收）。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `project-governance`: 铁律四由"机制已存在的既成事实断言"改为"机制落地后
  生效的条件式约束 + 现状未落地声明"，消除 spec 与环境的口径冲突。

## Impact

- 文档/规则：`openspec/specs/project-governance/spec.md`（铁律四）、
  `openspec/config.yaml`（apply guidance + archive guidance）、`AGENTS.md`、
  `Plan/总体计划.md`、`Plan/功能覆盖规划.md`、`Plan/测试规划.md`、
  `Plan/体检-2026-12-02.md`（删）、`openspec/specs/lessons-learned/workflow.md`
  - `INDEX.md`。
- 不触碰任何产品代码、CI 步骤、依赖版本；golden 机制的实施仍是独立里程碑，
  另立 change。

## Non-goals

- 不实施 golden 机制（`oracle/golden/`、`gen_golden.py`、CI golden job、
  uv 环境）——按 `Plan/总体计划.md` 作为独立里程碑另立 change。
- 不做 `根治虚假完成声明-2026-12-03.md` §四修法 #2/#3/#4（禁 `验证: none`、
  findings 正文校验、归档 commit 前置闸门）——那是造新工具，留原档等点名。
- 不改任何产品代码、API、CI 构建顺序或依赖版本。

## Prior art

- `Plan/测试规划.md:181-284`：golden 生成链的完整既有设计（`oracle/golden/`
  - `gen_golden.py` + `uv.lock` + CI golden job），本 change 引用其路径设计
    而不重述。
- `openspec/specs/ci-matrix/spec.md:542-543`：已声明 gen_golden "另行立项，
  不在本变更"——佐证机制是规划未落地，铁律四应改条件式。
- `openspec/specs/project-governance/spec.md:580-629`「元规则 文档受众分层」：
  config.yaml/AGENTS.md 去重的判据正文。

## 专家增补

- **路径单一归属**：铁律四去硬编码 `oracle/uv.lock`，精确路径由
  `Plan/测试规划.md:184` 独占——避免本 change 自身制造 spec 与设计文档的
  第二份路径真相源。
- **锚点断链防护**：删 `Plan/测试规划.md:66` 节前，先改 `:346` 指向
  `#io-边界与编码契约读写动词矩阵` 的内部锚点，防 `pnpm check:md` 链接门禁
  当场报断链。
- **LL 落点对口**：凭空"全绿"属流程纪律而非 oracle 数值，落
  `lessons-learned/workflow.md` 分片 + `INDEX.md`，与病灶同类条目同处。

## 已定裁决

- `铁律四条件式`：铁律四改"机制落地后 MUST"条件式并写明现状未落地，机制实施另立 change（Q1=A）。
- `总体计划现状口径`：`Plan/总体计划.md:57-62` 虚假"已交付/四端 golden 全绿"改现状事实（Q3=A）。
- `功能覆盖规划同步`：`Plan/功能覆盖规划.md:145` 同病灶一起改（Q9=A）。
- `config.yaml指针化`：worker/reviewer 段只留一句指针，机制细节全删（Q6=A）。
- `archive措辞收紧`：archive guidance「不阻塞归档」改「MUST 执行；发现不追溯影响归档」（Q4=A）。
- `AGENTS去重`：Plan/ 生命周期节删三条正文复述，留指针 + "新想法先落 Plan/"（Q5=A）。
- `I-O边界节删除`：`Plan/测试规划.md` 该节只删已落地部分（字符串/字节边界与编码契约已进 touchstone-core spec），未落地的文件边界设计决策保留为「未落地」节——人工改判 2026-12-04：体检档"整节已完成"结论未经逐条实证，`to_file`/`from_file` 实际未落地（LL-119 教训适用）。
- `公开面收敛段删除`：删 `Plan/总体计划.md:65-68` 段（⑤-2）。
- `golden全绿记LL`：新增 LL 到 workflow 分片 + INDEX，交付声明须命令背书（Q10=A）。
- `体检档删除`：发现全部吸收后删 `Plan/体检-2026-12-02.md`（Q7=A）。
- `单change不造闸门`：本 change 只改文档/规则，§四修法 #2/#3/#4 留原档（Q2/Q8=A）。
