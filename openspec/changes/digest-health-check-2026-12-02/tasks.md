# Tasks

## 1. spec 铁律四改条件式

- [ ] 1.1 按 delta `specs/project-governance/spec.md` 修改
      `openspec/specs/project-governance/spec.md` 铁律四正文与 Scenario：加
      `铁律四条件式`（机制未落地声明 + 落地后约束）、路径去硬编码、新增
      「未落地机制禁写已交付」Scenario。验证: pnpm check:md

## 2. Plan/ 虚假口径改现状

- [ ] 2.1 `总体计划现状口径`：`Plan/总体计划.md:57-62` 已交付段改现状事实
      （oracle 布局+manifest+cross 阅卷=已交付；uv 环境/gen_golden/golden
      轴=未实施，指向 `Plan/测试规划.md` §golden），删"四端 golden 全绿"。
      验证: pnpm check:md
- [ ] 2.2 `功能覆盖规划同步`：`Plan/功能覆盖规划.md:145` 路线图表同口径改
      现状事实。验证: pnpm check:md

## 3. 规则去重（单一真相源）

- [ ] 3.1 `config.yaml指针化`：`openspec/config.yaml` apply guidance
      worker/reviewer 段删复述正文，只留一句指向 governance spec「元规则
      任务完成须独立核验」的指针。验证: pnpm check:meta
- [ ] 3.2 `archive措辞收紧`：`openspec/config.yaml` archive guidance
      「不阻塞归档」改「MUST 执行；其发现不追溯影响已完成的归档」。
      验证: pnpm check:meta
- [ ] 3.3 `AGENTS去重`：`AGENTS.md`「Plan/ 生命周期」节删三条正文复述，
      留指向 config.yaml 的指针 + "新改进想法先落 Plan/"一句。验证: pnpm check:md

## 4. Plan/ 过期章节删除

- [ ] 4.1 `I-O边界节删除`：删 `Plan/测试规划.md`「I/O 边界与编码契约」整节，
      先把 `:346` 指向该节的内部锚点改指 touchstone-core spec，再删节。
      验证: pnpm check:md
- [ ] 4.2 `公开面收敛段删除`：删 `Plan/总体计划.md`「公开面收敛（同期）」段。
      验证: pnpm check:md

## 5. 防复发 LL

- [ ] 5.1 `golden全绿记LL`：新增 LL 到
      `openspec/specs/lessons-learned/workflow.md`（交付声明 MUST 有可复跑命令
      背书，实例=凭空"四端 golden 全绿"）并登记 `INDEX.md`。验证: pnpm check:md

## 6. 收尾

- [ ] 6.1 `体检档删除`：全部发现吸收后删 `Plan/体检-2026-12-02.md`，
      `Plan/` 瘦身确认无本 change 残留条目（锚点 `Plan/`）。验证: pnpm check:md
- [ ] 6.2 扫 `openspec/specs/` 全目录做三态时效检查（更新/新增/退役），
      结论留痕本 tasks.md 完成记录（锚点 `三态时效`）。验证: pnpm check:md
- [ ] 6.3 退役旧名清零：本 change 无改名/移动/删除的公开符号或文件
      （仅删 Plan 章节与整档，无代码符号退役），`旧名清零` 闸门由
      `pnpm check` 兜底（锚点 `旧名清零`）。验证: pnpm check
- [ ] 6.4 引用归位：核对被删章节/被改段落的入站引用与锚点全部改指
      现状真相源（`引用归位`）。验证: pnpm check:md
- [ ] 6.5 `单change不造闸门`：确认本 change diff 不含
      `scripts/check_tasks.py`、pre-commit 钩子等新闸门文件（§四修法
      #2/#3/#4 留原档）。验证: git diff --name-only HEAD
- [ ] 6.6 三轴 review：按 governance spec「元规则 review 三轴」对照本
      change 工件审 diff，硬伤清零（锚点 `三轴`）。验证: pnpm check
- [ ] 6.7 apply 态被触碰文件全文只读体检，发现落 Plan/ 等点名
      （锚点 `体检`）。验证: pnpm check:md
- [ ] 6.8 迟到追加复查：`已定裁决` 每关键词载体任务已打勾（锚点
      `迟到追加`）。验证: pnpm check:tasks
- [ ] 6.9 最后一项：跑 `pnpm check:outdated` 并按 dependency-upgrade spec
      消化所报 LAG，复跑至退出码 0（锚点 `check:outdated`）。验证: pnpm check:outdated
