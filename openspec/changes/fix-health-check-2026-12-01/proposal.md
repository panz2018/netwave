# Proposal

## Why

`Plan/体检-2026-12-01.md`（archive 态体检）报出的存量发现经逐条实测后形成处置
结论：两条"硬"是 `AGENTS.md` 自身缺陷（悬空指针、重述 spec 正文，违反
governance spec「元规则 优先级与单一真相源」的 AGENTS.md 只放准则+指针分层），
其余是文档死引用、孤儿配置块与一条误报。不修则 AI 必读区继续携带无定义豁免
与重复正文，下次体检还会复报。

## What Changes

- `AGENTS.md:31`：悬空指针"（见授权范围判）"改为内联判据"（点名原话即授权
  范围，不得外延）"——定义取自本仓硬护栏「动词=授权全集」的语义，一行自洽。
- `AGENTS.md:98-105`："拍板即记、提案先对齐"整段重述了 governance spec
  「元规则 决定捕获进 change」的机制正文（在途 change 路径、反引号关键词
  格式、tasks.md 载体要求、门禁脚本名），收敛为一行原则 + spec 指针；
  收敛前逐句核对 spec 确有对应正文，内容不蒸发。
- `Plan/总体计划.md:61`：Touchstone 核心路线图行按实测拆分——解析/域访问/
  写出已交付（归档 change `2026-10-11-touchstone-core`，
  `core/src/touchstone.rs`）标 ✅；"流式解析（memmap2+rayon）"未引入
  （`core/Cargo.toml` 无此二依赖）保持待办。
- `Plan/体检-2026-12-01.md` 维度⑤：更正为部分误报（原称"实际已交付"，
  实测流式解析未做）。
- `Plan/发布许可打包.md:10/:24`：npm 许可拷贝归因由已删除的
  `publish_shell.mjs` 改为现承载脚本 `typescript/scripts/build-package.mjs`。
- `pnpm-workspace.yaml:7-8`：删除孤儿 `minimumReleaseAgeExclude` 块——全仓无
  `minimumReleaseAge` 基键，豁免名单无消费方。
- LL-011/LL-013 闸门立项前置实测：构造两条 LL 的失败样本（unix 路径写
  GITHUB_PATH、API 步骤不带 token），实测现有 `pnpm check`/CI 是否拦截；
  拦不住才另开 change 装 shellcheck/yamllint，实测证据留本 change 目录。

无产品代码、公开 API、数据布局变更；不引用受影响铁律（纯文档/配置修正，
受影响的均为元规则分层条款）。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无——全部改动是把 `AGENTS.md`/Plan/配置修正到 governance spec 既有要求的
合规态，无 Requirement 级行为变化，故本 change 以 `skip_specs: true` 退出
delta。

## Impact

- `AGENTS.md`（AI 必读区两处）
- `Plan/总体计划.md`、`Plan/发布许可打包.md`、`Plan/体检-2026-12-01.md`
- `pnpm-workspace.yaml`
- 实测证据文件落于本 change 目录（`measure-first-gate-evidence.md`）

## Non-goals

- 不在本 change 装 shellcheck/yamllint 闸门——先实测，立项与否由实测结果定。
- 不启用 `minimumReleaseAge` 开关——供应链冷却期是独立流程决策，将来启用
  时开关与豁免名单一起加。
- 不给"见 X"式悬空指针新增机器闸门（见专家增补，如采纳另立 change）。
- 不动 `browser/src/index.browser.ts` 的 `liveCount`（rule15 故意保留的
  公开 API，体检已定只报不删）。

## Prior art

- `Plan/体检-2026-12-01.md`——全部发现的原始登记处（含行号与证据）。
- `openspec/specs/project-governance/spec.md:373`——"AGENTS.md 只放通用行为
  准则与指针，不得重述铁律正文"分层条款即 Q2 收敛的判据来源。
- `openspec/specs/lessons-learned/ci.md` LL-011/LL-013——"可门禁化"备注即
  实测项的原始出处。

## 专家增补

- 顶尖专家会要求给"（见 X）"式悬空指针建机器闸门防复发：`scripts/check_md.py`
  可加一条"AGENTS.md/CONTRIBUTING.md 中『见 <名>』必须能解析到同文件或
  governance spec 的标题/锚点"检查——本 change 不做（见 Non-goals），
  如采纳按会话卫生另立 change。

## 已定裁决

- `原话即授权范围`：AGENTS.md:31 悬空指针改内联判据"点名原话即授权范围，
  不得外延"；模糊指令不得外延执行，极端指令不得盲从（grilling Q1/Q8）。
- `拍板记录收敛`：AGENTS.md:98-105 收敛为一行原则+governance spec 指针，
  机制正文以 spec 为唯一真相源（grilling Q2）。
- `路线图拆分已交付`：总体计划.md:61 拆已交付✅/未交付（memmap2+rayon），
  体检⑤同步更正为部分误报（grilling Q3，实测 core/Cargo.toml 无该依赖）。
- `归因修正`：发布许可打包.md 两处 publish_shell.mjs 死引用改为
  typescript/scripts/build-package.mjs（grilling Q4）。
- `孤儿块删除`：pnpm-workspace.yaml 删 minimumReleaseAgeExclude，不启用开关
  （grilling Q5）。
- `先实测后立项`：LL-011/LL-013 先构造失败样本实测现有闸门，拦不住才另开
  change 装闸门（grilling Q6）。
- `change承载`：Q1-Q5 全部修复由本 change 承载，Q6 实测证据留档、立项另开
  （grilling Q7）。
