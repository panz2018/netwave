# Tasks

## 0. 承载

- [x] 0.1 `change命名`：确认承载 change 名为 `enforce-cite-user-before-acting`，
      目录 `openspec/changes/enforce-cite-user-before-acting/` 已建且四工件齐备。

## 1. AGENTS.md 生效位

- [x] 1.1 在 `AGENTS.md`「动词=授权全集」段末尾新增 `引用即举证` 判据一条，落点为
      `落动词授权全集段`：执行写操作或转述用户指令前 MUST 加引号引用用户原话片段作依据，
      引不出 = 指令不存在 = 既不执行也不提问；核对措辞含 `逐字引原话`（加引号原话片段、
      禁意译）与 `覆盖执行与转述`（写操作 + 回复里转述/提问两处同条）；改后跑 `pnpm check:md`
      退出码 0。
- [x] 1.2 核对 `AGENTS.md`「不确定必须问」段「提问不需要口令——提问不改动任何东西」
      与 L92「提问不属执行、不涉授权」两处旧豁免，确认新条不留第二个挡箭牌；跑 `pnpm check:md`。

## 2. lessons-learned 账本

- [x] 2.1 `记LL-118`：在 `openspec/specs/lessons-learned/workflow.md` 新增 LL-118
      （复述/执行前须能引用用户原话，否则视为指令不存在；含犯过证据、根因、规则、复发检测=
      人工纠正即复发，诚实写明无法门禁化），并在 `INDEX.md` 补一行；跑 `pnpm check:md`。

## 3. Plan 生命周期

- [x] 3.1 `删Plan文件`：apply 时整篇删除 `Plan/提问预设下一步越权.md`（结论已被
      AGENTS.md + LL-118 吸收，追溯靠 git log），删后跑 `pnpm check:md`（锚点 `Plan/`）。

## 4. 收尾闸门

- [x] 4.1 三态时效：扫 `openspec/specs/` 全目录，对照本次改动产出"更新/新增/退役"
      三态时效结论留痕本 tasks.md（锚点 `三态时效`）。
      结论：更新=lessons-learned（workflow.md + INDEX.md 已加 LL-118，本 change 内完成）；
      新增=无（无新能力 spec）；退役=无（无 spec 失效）。AGENTS.md 属 agent 行为准则非
      openspec/specs 下 spec，不在三态扫描范围。
- [x] 4.2 旧名清零：删除 `Plan/提问预设下一步越权.md` 属文件删除，跑 `pnpm check`
      由 `check_proposal.py` 从本 change 首提交父起的 diff 机器推导退役清单并全仓 grep
      判卷，活文件残留旧名即红——完成 = 该闸门 exit 0（锚点 `旧名清零`）。
- [x] 4.3 引用归位：对搬动文件清单（本 change 删除的 `Plan/提问预设下一步越权.md`）
      grep 全仓 spec 与文档中描述其位置/职责的散文，逐条确认已随删除更新；完成 =
      `scripts/check_proposal.py` exit 0（锚点 `引用归位`）。
- [x] 4.4 三轴 review：按 governance spec「元规则 review 三轴」（Standards/Spec/
      Lessons）对照本 change 工件审实现 diff，diff 文件集逐文件对上 tasks.md，硬伤清零
      才准入后续（锚点 `三轴`）。
- [x] 4.5 体检：对触碰文件（`AGENTS.md`、`workflow.md`、`INDEX.md`）全文只读体检
      （health-check spec apply 态），发现附文件+行号+证据落 Plan/ 等点名，不阻塞（锚点 `体检`）。
      结论：已查，无适用发现——新增内容均为当前契约陈述，无考古措辞；LL-118「犯过」段
      系账本要求的证据格式非考古叙述。
- [x] 4.6 迟到追加：apply 中途若拍板新决定，当场追加进 `proposal.md` 的 `## 已定裁决`
      段并补对应任务行；收尾复查每个关键词载体任务已打勾（锚点 `迟到追加`）。
      结论：apply 中途无新拍板；已定裁决各关键词载体核对——`引用即举证`/`逐字引原话`/
      `覆盖执行与转述`/`落动词授权全集段`→1.1✓，`记LL-118`→2.1✓，`删Plan文件`→3.1✓，
      `change命名`→0.1✓，`跳过归档体检`→5.1✓（载体=裁决已记入 proposal.md，apply 期完成）。
- [x] 4.7 跑 `pnpm check:outdated` 并按 dependency-upgrade spec「apply 末尾体检与
      升级预授权」消化所报 LAG，消化后复跑至退出码 0（SUMMARY 归零）才算完成（锚点 `check:outdated`）。
      结论：SUMMARY: 0 LAG (all current)，退出码 0，无需升级。

## Workflow follow-up

- 三轴 review 硬伤清零后，提请人工点名 commit；归档为另一动作，亦需人工点名。
- [x] 5.1 `跳过归档体检`：本 change 归档时跳过 health-check spec 的 archive 态全项目
      存量体检（人工点名 2026-11-29）；apply 态体检（4.5）照常执行不受影响。本任务载体
      = 该裁决已记入 `proposal.md` 的 `## 已定裁决` 段（apply 期完成，commit bc43f90）；
      归档时据该裁决不跑 archive 态体检（非动作，无需 apply 期执行）。
