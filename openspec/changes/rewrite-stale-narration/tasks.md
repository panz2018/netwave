# Tasks

## 1. spec delta 正文改写（MODIFIED，行为契约不变）

- [x] `范围只改历史对比类`：按 proposal 已定裁决范围，改写
      `openspec/specs/workspace-layout/spec.md`「平铺 monorepo 结构」「core 零绑定依赖」
      两 requirement 正文——"不再持有"→"不含"、node 测试入口 scenario 删旧 `test_ts.sh`
      考古括号（delta 已备，sync 时落主 spec）。验证：`pnpm check:md`
- [x] `范围只改历史对比类`：改写 `openspec/specs/ci-matrix/spec.md`「覆盖率门槛生效
      （铁律七）」requirement 内三处历史对比（:408「不再真不可达」、:425「不再是地板降到
      99 的理由」、:474「不再计入地板容差」）为正向断言。验证：`pnpm check:md`
- [x] `范围只改历史对比类`：改写 `openspec/specs/api-contract/spec.md`「显式数据入口」
      scenario "不再传 handle"→正向断言。sync 落主 spec 时把正文「见 memory-lifecycle
      spec」恢复为指向该 spec 的相对链接（delta 内用纯文本避 check_md 跨目录断链，
      主 spec 内该相对链接可解析）。验证：`pnpm check:md`

## 2. scenario 标题改名（apply 态 sync 直改主 spec，不进 delta）

- [x] `scenario标题直改主spec`：sync 时把 `workspace-layout/spec.md` scenario 标题
      「typescript 退化为纯发布壳」改为「typescript 为纯发布壳」（复用 archive
      `2026-11-24-browser-build-rename-cleanup` 裁决，delta 不碰该 requirement）。
      验证：改前 grep 全仓活文档确认 `#typescript-退化为纯发布壳` 零入链，改后 `pnpm check:md`
- [x] `scenario标题直改主spec`：sync 时把 `ci-matrix/spec.md` scenario 标题
      「ci.yml 不再手抄 coverage flag」改为「coverage flag 只在 package.json 定义一处」、
      「ci.yml browser job 不再内联测试命令」改为「browser job 测试步骤单行委托」。
      验证：改前 grep 全仓活文档确认两旧 anchor 零入链，改后 `pnpm check:md`

## 3. 非 spec 文档/配置直改

- [x] `布局表删表换指针`：删除 `CONTRIBUTING.md` 仓库布局表整表，换成一句英文指针
      指向 workspace-layout spec。验证：`pnpm check:md`
- [x] `范围只改历史对比类`：`Plan/总体计划.md` 布局列举补 `browser/`、`node/`。
      验证：`pnpm check:md`
- [x] `范围只改历史对比类`：删 `core/Cargo.toml` 中 "pending the node extraction
      change" 考古注释句，只留当前契约（napi 按设计留 core，已实测
      `core/src/frequency.rs`）。验证：`pnpm check`
- [x] `LL-032对齐现实`：改写 `openspec/specs/lessons-learned/docs.md` LL-032 措辞，
      承认 `check_md.py` 真实闸门（STAGE WORD 全仓扫描），"方案代号/日期戳"如实标注
      未门禁化、靠 review Standards 轴兜底；INDEX.md 摘要行同步。验证：`pnpm check:md`

## 4. apply 收尾（八锚点）

- [x] `删已吸收Plan`：删除整个 `Plan/语义级过时描述清理.md` 与 `Plan/README.md`
      表格对应行（内容已被本 change 完全吸收）。验证：`pnpm check:md`（锚点 `Plan/`）
- [x] 三态时效：扫 `openspec/specs/` 全目录，对照本次改写产出"更新/新增/退役"
      三态时效结论留痕于本条完成记录（预期：仅 workspace-layout/ci-matrix/api-contract/
      lessons-learned 四 spec 属"更新已改"，无新增无退役）。验证：`pnpm check:md`
      （锚点 `三态时效`）
- [x] 旧名清零：本 change 含 scenario 标题改名，跑 `pnpm check`——退役清单由
      `scripts/check_proposal.py` 从 git diff 推导并全仓 grep 判卷，活文件残留旧名即红。
      验证：`pnpm check` exit 0（锚点 `旧名清零`）
- [x] 引用归位：grep 全仓活文档确认无文档仍以旧布局口径（"typescript 双端发布"/
      缺 browser/node 的布局列举）描述结构，指针统一指向 workspace-layout spec；
      本 change 删除文件 `Plan/语义级过时描述清理.md`（被完全吸收，无活文档引用）。
      验证：`pnpm check:md`（锚点 `引用归位`）
- [x] 三轴 review：按 governance spec「元规则 review 三轴」（Standards/Spec/Lessons）
      对照本 change 工件审实现 diff，硬伤清零才准入 check:outdated。验证：review 记录
      （锚点 `三轴`）
- [x] 体检：跑 apply 态 health-check（被触碰文件全文语义考古复查），确认无把
      "当前事实陈述"误当考古删掉。验证：体检记录（锚点 `体检`）
- [x] `跳过归档体检`：本 change 归档阶段跳过 health-check spec 的 archive 态只读体检
      （纯叙述改写、行为契约不变，全项目存量扫描无新增风险面）；apply 态体检仍执行。
      验证：归档记录注明跳过 + ISO 日期
- [x] 迟到追加：核对本次改写未遗漏同类历史对比（全仓 grep `不再|退化为|pending the`
      活文件逐条归属），迟到发现者补入并留痕。验证：grep 记录（锚点 `迟到追加`）
- [x] check:outdated：跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化
      所报 LAG（升级 + 全闸门 + 四端对拍），复跑至退出码 0（SUMMARY 归零）。
      消化：coverage 7.17.5→7.18.0（python/ + 根两 lockfile，预授权上限升级），
      复跑 check/test/对拍/check:outdated 全绿。验证：`pnpm check:outdated` exit 0
      （锚点 `check:outdated`）
