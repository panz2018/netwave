# Tasks

## 1. AGENTS.md 两处修正

- [x] `原话即授权范围`：AGENTS.md:31 "（见授权范围判）"改为"（点名原话即授权
      范围，不得外延）"；改后全仓 grep "授权范围判"确认无残留悬空引用
- [x] `拍板记录收敛`：AGENTS.md:98-105 收敛为一行原则 + governance spec
      「元规则 决定捕获进 change」指针；逐句核对 spec 确有被删正文对应条款
      （内容不蒸发，去向=spec 既有条款），跑 `pnpm check` 确认门禁绿

## 2. Plan/ 与配置修正

- [x] `路线图拆分已交付`：Plan/总体计划.md:61 拆"解析/域访问/写出 ✅（归档
      `2026-10-11-touchstone-core`）+ 流式解析（memmap2+rayon）待办"
- [x] `归因修正`：Plan/发布许可打包.md:10/:24 `publish_shell.mjs` 改为
      `typescript/scripts/build-package.mjs`；跑 `pnpm check:md` 确认链接闸门绿
- [x] `孤儿块删除`：pnpm-workspace.yaml 删 `minimumReleaseAgeExclude` 块；
      跑 `pnpm check` 确认绿
- [x] 体检⑤更正：Plan/体检-2026-12-01.md 维度⑤改写为"部分误报——解析/写出
      已交付，memmap2+rayon 流式解析未做"；跑 `pnpm check:md`

## 3. LL-011/LL-013 前置实测

- [x] `先实测后立项`：构造 LL-011 失败样本（unix 路径写 GITHUB_PATH 的 CI
      步骤片段）与 LL-013 失败样本（不带 token 的 API 调用步骤），分别跑
      `pnpm check` 与本地 act/手工审查口径验证现有闸门是否拦截；结论与证据
      写入本 change 目录 `measure-first-gate-evidence.md`——拦不住则登记
      "另开 change 装闸门"结论，拦住则在证据文件记"假想威胁"销案
- [x] `change承载`：核对本 change proposal.md 已定裁决七条与上述任务一一对应，
      缺载体即补

## 4. apply 收尾（按 config.yaml operations.apply 八锚点）

- [x] `Plan/`：本次定案结论在 Plan/ 中的对应条目（体检①②③⑤已修项）当场
      删除或标注已处置，只留未执行项；删后跑 `pnpm check:md`
- [x] `三态时效`：扫 openspec/specs/ 全目录，对本 change 改动产出
      更新/新增/退役三态时效结论留痕于本文件（预期：无 spec 需改——纯合规修正）。
      结论=三态皆空：本 change 只改 AGENTS.md（非 spec）、三个 Plan md（非 spec）、
      pnpm-workspace.yaml（配置）；governance spec「决定捕获进 change」「优先级与
      单一真相源」条款本已存在，本次是把 AGENTS.md 修到其合规态，不改任何
      Requirement——无更新/新增/退役。
- [x] `pnpm test`：全部修复任务完成后跑 `pnpm test` 全绿（先于 review）
- [x] `旧名清零`：跑 `pnpm check`——本 change 无改名/移动/删除文件，退役清单
      预期为空，闸门放行即完成
- [x] `引用归位`：本 change 无搬动文件（纯内容修改），门禁
      scripts/check_proposal.py 预期放行；跑 `pnpm check` 留证
- [x] `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审
      实现 diff，逐文件对上本 tasks.md，硬伤清零才准入后续。结论：diff 七文件
      逐一映射任务无越权；Standards/Spec/Lessons 三轴硬伤清零。
- [x] `体检`：对触碰文件（AGENTS.md、三个 Plan md、pnpm-workspace.yaml）全文
      只读体检（health-check spec apply 态），发现附文件+行号落 Plan/ 等点名。
      结论：已查，无适用违规——内联判据与收敛段均为当前契约无历史归因；引用的
      build-package.mjs、core 无 memmap2/rayon 均已实测；无新增孤儿/规则重复。
- [x] `迟到追加`：apply 中途新拍板当场追加进 proposal.md「已定裁决」并补载体
      任务行，收尾复查各关键词载体已打勾。结论：本 apply 无新拍板决定（task 7
      的 (a)/(b) 系提请人工拍板非已定裁决）；七条已定裁决载体任务复查全部已打勾。
- [x] `check:outdated`：最后一项跑 `pnpm check:outdated`，按 dependency-upgrade
      spec「apply 末尾体检与升级预授权」消化所报 LAG（升级+全闸门+四端对拍，
      含全局 CLI 机器级升级；登记回退不阻塞），消化后复跑至退出码 0。结论：
      SUMMARY 0 LAG（全 current），退出码 0，无需升级。
