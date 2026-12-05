# Tasks

## 1. spec 铁律四改条件式

- [x] 1.1 按 delta `specs/project-governance/spec.md` 修改 `openspec/specs/project-governance/spec.md` 铁律四正文与 Scenario：加 `铁律四条件式`（机制未落地声明 + 落地后约束）、路径去硬编码、新增「未落地机制禁写已交付」Scenario。验证: `pnpm check:md`

## 2. Plan/ 虚假口径改现状

- [x] 2.1 `总体计划现状口径`：`Plan/总体计划.md` 已交付段改现状事实（oracle 布局+manifest+cross 阅卷=已交付；uv 环境/gen_golden/golden 轴=未实施，指向 `Plan/测试规划.md` §golden），删"四端 golden 全绿"。验证: `pnpm check:md`
- [x] 2.2 `功能覆盖规划同步`：`Plan/功能覆盖规划.md` 路线图表同口径改现状事实。验证: `pnpm check:md`

## 3. 规则去重（单一真相源）

- [x] 3.1 `config.yaml指针化`：`openspec/config.yaml` apply guidance worker/reviewer 段删复述正文，只留一句指向 governance spec「元规则 任务完成须独立核验」的指针。验证: `pnpm check:meta`
- [x] 3.2 `archive措辞收紧`：`openspec/config.yaml` archive guidance「不阻塞归档」改「MUST 执行；其发现不追溯影响已完成的归档」。验证: `pnpm check:meta`
- [x] 3.3 `AGENTS去重`：`AGENTS.md`「Plan/ 生命周期」节删三条正文复述，留指向 config.yaml 的指针 + "新改进想法先落 Plan/"一句。验证: `pnpm check:md`

## 4. Plan/ 过期章节删除

- [x] 4.1 `I-O边界节删除`：`Plan/测试规划.md`「I/O 边界与编码契约」节按人工改判只删已落地部分（字符串/字节边界与编码契约，已进 touchstone-core spec），未落地的文件边界设计决策（`to_*` 命名、`to_file` 歧义、cfg 门控、浏览器 `toFile`）保留为「文件边界动词设计决策（未落地）」节；指向原节的内部锚点已改指 spec。验证: `pnpm check:md`
- [x] 4.2 `公开面收敛段删除`：删 `Plan/总体计划.md`「公开面收敛（同期）」段。验证: `pnpm check:md`

## 5. 防复发 LL

- [x] 5.1 `golden全绿记LL`：新增 LL 到 `openspec/specs/lessons-learned/workflow.md`（交付声明 MUST 有可复跑命令背书，实例=凭空"四端 golden 全绿"）并登记 `INDEX.md`。验证: `pnpm check:md`

## 6. 收尾

- [x] 6.1 `体检档删除`：全部发现吸收后删 `Plan/体检-2026-12-02.md`，`Plan/` 瘦身确认无本 change 残留条目（锚点 `Plan/`）。验证: `pnpm check:md`
- [x] 6.2 扫 `openspec/specs/` 全目录做三态时效检查（更新/新增/退役），结论留痕本 tasks.md 完成记录（锚点 `三态时效`）。验证: `pnpm check:md`
      完成记录：更新=`project-governance`（铁律四条件式，本 change 已改）、
      `lessons-learned`（workflow.md 新增 LL-119 + INDEX 登记，append-only）；
      新增=无（无新机制需新 spec）；退役=无——`ci-matrix:543` 本就写
      gen_golden"另行立项不在本变更"与现状一致，`project-governance:960`
      是许可豁免路径示例与本 change 无关。
- [x] 6.3 退役旧名清零：本 change 无改名/移动/删除的公开符号或文件（仅删 Plan 章节与整档，无代码符号退役），`旧名清零` 闸门由 `pnpm check` 兜底（锚点 `旧名清零`）。验证: `pnpm check`
- [x] 6.4 引用归位：核对被删章节/被改段落的入站引用与锚点全部改指现状真相源；删除文件 `Plan/体检-2026-12-02.md` 的四处引用（根治虚假完成声明-2026-12-03.md 三处反引号 + 框架选型档一处纯文本）已改溯源措辞（`引用归位`）。验证: `pnpm check:md`
- [x] 6.5 `单change不造闸门`：确认本 change diff 不含 `scripts/check_tasks.py`、`.githooks` 等新闸门文件（§四修法 #2/#3/#4 留原档）。验证: `! git diff --name-only HEAD | grep -E 'check_tasks\.py|\.githooks'`
- [x] 6.6 三轴 review：按 governance spec「元规则 review 三轴」对照本 change 工件审 diff，硬伤清零（锚点 `三轴`）。验证: `pnpm check`
- [x] 6.7 apply 态被触碰文件全文只读体检，发现落 Plan/ 等点名（锚点 `体检`）。验证: `pnpm check:md`
- [x] 6.8 迟到追加复查：`已定裁决` 每关键词载体任务已打勾（锚点 `迟到追加`）。验证: `pnpm check:meta`
- [ ] 6.9 最后一项：跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化所报 LAG，复跑至退出码 0（锚点 `check:outdated`）。验证: `pnpm check:outdated`
