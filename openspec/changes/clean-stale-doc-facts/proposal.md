# Proposal

## Why

change `gate-dead-path-references` 把"引用是否有效"变成机器闸门，但有一类
**语义级过时描述**不含路径 token、机器判不了，只能留人工 review 修：布局表复述、
"不再手抄/旧规则已退役"式考古叙述、缺目录的布局列举、`Cargo.toml` 里的考古注释。
本 change 承载这些 B 类待修项（清单从 `gate-dead-path-references` 的 tasks.md
迁入，防随 Plan 删除蒸发），逐条改写为只陈述当前契约。

## What Changes

- `CONTRIBUTING.md:14` 布局表复述改写为指向 workspace-layout spec 的指针。
- `Plan/总体计划.md:25` 布局列举补 `browser/`、`node/`（现缺两端）。
- `openspec/specs/workspace-layout/spec.md:54,63,84,227,235` 历史对比叙述改写为正向断言。
- `openspec/specs/ci-matrix/spec.md:164,212` 等剩余"不再手抄/不再内联"叙述改写为正向。
- `core/Cargo.toml:17-18` 考古注释删除，只留当前契约。
- LL-032 措辞与 `scripts/check_md.py:56` 实现对齐（二选一）。

## Capabilities

### New Capabilities

（无——纯文档事实修复，不改能力契约。）

### Modified Capabilities

- `workspace-layout`：把历史对比叙述改写为只陈述当前布局（若 review 认定需改 spec 正文）。

## Impact

- 文档：`CONTRIBUTING.md`、`Plan/总体计划.md`、`workspace-layout` spec、`ci-matrix` spec。
- 代码注释：`core/Cargo.toml`、`scripts/check_md.py`（或 LL-032 措辞，二选一）。
- 无脚本、无 CI、无产品代码改动。

## Non-goals

- 不改产品代码、公开 API、数据布局与四端绑定行为。
- 不动 `openspec/changes/archive/`（冻结历史）。
- 不引入新闸门——本 change 只修机器判不了的语义残留，机械判定已由
  `gate-dead-path-references` 的闸门承载。

## Prior art

- `openspec/specs/project-governance/spec.md`「元规则 代码只写使用信息」：注释/文档
  只陈述当前契约，历史归因走 git log。
- 同生态：Linux 内核 `Documentation/process/` 的"no archaeology in comments"约定。

## 专家增补

- 每条改写附**改前/改后行号对照**，让 review 一眼看出删的是考古、留的是契约，
  防止把"当前事实陈述"误当考古删掉（见 `workspace-layout/spec.md:54` 等具体行）。

## 已定裁决

- `B类残留语义修`：不含路径 token 的过时描述（布局复述、考古叙述）由本 change
  逐条人工改写为正向断言，机器闸门不覆盖此类。
