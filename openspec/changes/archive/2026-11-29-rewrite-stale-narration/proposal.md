# Proposal

## Why

机器闸门 `scripts/check_dead_paths.py` 只能判含路径 token 的死引用，一类**语义级
过时描述**不含路径、机器判不了——文档与配置仍在拿"迁移前的旧状态"作参照物说话
（"typescript 不再持有 X"、"pending the node extraction change"），读者不知道旧
状态就被绕晕，且布局复述已实际漂移（CONTRIBUTING 布局表缺 `browser/`、`node/`，
`typescript/` 行仍是双端发布旧口径）。本 change 把这些叙述改写为只陈述当前契约
（governance spec「元规则 代码只写使用信息」语义层）。

## What Changes

- `CONTRIBUTING.md` 仓库布局表整表删除，换成一句英文指针指向 workspace-layout spec
  （布局唯一真相源，复述必然再漂移——本次即漂移实证）。
- `Plan/总体计划.md` 布局列举补 `browser/`、`node/`（现缺两端）。
- `workspace-layout` spec：「平铺 monorepo 结构」「core 零绑定依赖」两 requirement
  内 "不再持有"→"不含"、node 测试入口 scenario 的旧 `test_ts.sh` 考古括号删除；
  scenario 标题「typescript 退化为纯发布壳」改名（apply 态 sync）。
- `ci-matrix` spec：「覆盖率门槛生效」requirement 内三处"不再真不可达/不再是地板
  降到 99 的理由/不再计入地板容差"历史对比删除；两 scenario 标题「ci.yml 不再手抄
  coverage flag」「ci.yml browser job 不再内联测试命令」改名（apply 态 sync）。
- `api-contract` spec：「显式数据入口」scenario "不再传 handle" 改正向断言。
- `core/Cargo.toml` 删 "pending the node extraction change" 考古注释句（napi 按设计
  留 core，拆分已完成，此句已是错误事实）。
- `lessons-learned` 账本 LL-032 措辞与 `scripts/check_md.py` 实现对齐。
- 收尾删除已被本 change 完全吸收的 `Plan/语义级过时描述清理.md` 与 `Plan/README.md`
  对应行。

行为契约不变，仅叙述口径与事实更正；无公开 API、数据布局、CI 步骤变更。

## Capabilities

### New Capabilities

（无新增 capability。）

### Modified Capabilities

- `workspace-layout`：「平铺 monorepo 结构」「core 零绑定依赖，browser 与 python
  各持全部绑定代码」两 requirement 的考古叙述改正向断言（行为契约不变）。scenario
  标题「typescript 退化为纯发布壳」改名经 apply 态 sync 直改主 spec，不进 delta。
- `ci-matrix`：「覆盖率门槛生效（铁律七）」requirement 内三处地板/可达性历史对比
  叙述改正向（行为契约不变）。scenario 标题「ci.yml 不再手抄 coverage flag」「ci.yml
  browser job 不再内联测试命令」改名经 apply 态 sync 直改主 spec，不进 delta。
- `api-contract`：「显式数据入口与显式内存回收」scenario "不再传 handle" 改正向
  （行为契约不变）。

## Impact

- 改动（spec delta）：`openspec/specs/workspace-layout/spec.md`、
  `openspec/specs/ci-matrix/spec.md`、`openspec/specs/api-contract/spec.md`。
- 改动（apply 态 sync 直改主 spec scenario 标题）：`workspace-layout/spec.md:66`、
  `ci-matrix/spec.md:164,212`。
- 改动（非 spec 文档/配置直改）：`CONTRIBUTING.md`、`Plan/总体计划.md`、
  `core/Cargo.toml`、`openspec/specs/lessons-learned/docs.md`（LL-032）。
- 删除：`Plan/语义级过时描述清理.md`、`Plan/README.md` 表格对应行。
- 不受影响（实证）：三 scenario 标题的 GitHub anchor slug 全仓零入链引用（活文档
  grep `#typescript-退化为纯发布壳`/`#ciyml-不再手抄-coverage-flag`/
  `#ciyml-browser-job-不再内联测试命令` 均零命中），改名不破坏链接；archive 内同名
  旧标题是冻结证据不受影响。

## Non-goals

- `宪法scenario不动`：`project-governance/spec.md:776`「已有门禁不再重述」、
  `:870`「漏报不再可能」属现行契约断言（"条件满足后自然不再 X"），非历史对比，不改。
- 不动 B 类当前行为描述：`dependency-upgrade:146,420`「对端升版后精确匹配不再命中」、
  `touchstone-core:443`「BOM 不剥首行不再是合法选项行」等——"不再 X"本身即契约事实，
  删了反丢信息。
- 不动误伤项：`dependency-upgrade:260`「`--reinstall-packages-from=<旧版>`」是参数说明、
  `frequency-unit:112,117`「还**原为**」是子串误匹配，均非考古叙述。
- 不给 `scripts/check_md.py` 补"方案[一二三]"/日期戳检测（见已定裁决 `LL-032对齐现实`）。
- 不动 `openspec/changes/archive/**`（归档目录是历史快照，不改）。

## Prior art

- 仓库内先例：`openspec/changes/archive/2026-11-24-browser-build-rename-cleanup/proposal.md`
  ——确立 scenario 标题改名经 apply 态 agent-driven sync 直改主 spec、delta 不碰该
  requirement 的模式（openspec delta 无 scenario 改名机制，MODIFIED 删旧 scenario
  触发 scenario-loss ERROR）；本 change 复用该裁决处理三个 scenario 标题。
- 语义层规则出处：`openspec/specs/project-governance/spec.md`「元规则 代码只写使用信息」
  ——固定形态层由 `check_comments.py` 门禁强制，语义考古归 review Standards 轴与
  apply 态体检；本 change 即执行该语义层清理。

## 专家增补

- 资深工程师会在改写前逐条实测"当前事实"再落笔，防止把"当前事实陈述"误当考古删掉：
  napi 留 core 已实测（`core/src/frequency.rs` 带 `#[cfg_attr(feature = "node", napi)]`），
  `check_md.py` 的 `STAGE_WORDS` 只匹配 `阶段N/stage N/phase-N` 且全仓扫描已实测
  （`scripts/check_md.py:56`），三 scenario 标题 anchor 零入链已实测——逐条结论留痕于
  tasks。
- 顶尖专家会区分"delta 承载正文改写"与"sync 承载标题改名"两条通道，避免把 scenario
  改名塞进 MODIFIED delta 触发 scenario-loss ERROR（`openspec/specs/ci-matrix/spec.md`
  两标题、`workspace-layout/spec.md` 一标题走 sync）。

## 已定裁决

- `范围只改历史对比类`：只改拿旧状态作参照的叙述（workspace-layout 5 处正文 +
  ci-matrix:408/425/474 + api-contract:74 + CONTRIBUTING 布局表 + 总体计划布局行 +
  core/Cargo.toml 注释 + LL-032）；"条件满足后自然不再 X"式当前行为描述与误伤项不碰。
- `scenario标题直改主spec`：workspace-layout:66、ci-matrix:164/212 三个 scenario 标题
  改名复用既有裁决（archive `2026-11-24-browser-build-rename-cleanup` 实证 delta 无
  scenario 改名机制），apply 态 sync 直改主 spec，delta 不碰；正文改写走 MODIFIED delta。
- `LL-032对齐现实`：改 `lessons-learned/docs.md` LL-032 措辞承认真实闸门（STAGE WORD
  全仓扫描），"方案代号/日期戳"如实标注未门禁化、靠 review Standards 轴兜底；不给
  `check_md.py` 补检测。
- `布局表删表换指针`：`CONTRIBUTING.md` 布局表整表删除，换一句英文指针指向
  workspace-layout spec。
- `删已吸收Plan`：本 change 执行完毕后删除整个 `Plan/语义级过时描述清理.md` 与
  `Plan/README.md` 表格对应行——内容被完全吸收后留着即双真相源。
- `跳过归档体检`：本 change 归档阶段跳过 health-check spec 的 **archive 态**只读体检
  （全项目存量扫描）——本 change 是纯叙述改写、行为契约不变，archive 态全项目存量
  扫描无新增风险面；apply 态体检（被触碰文件全文语义考古复查）仍照常执行。
