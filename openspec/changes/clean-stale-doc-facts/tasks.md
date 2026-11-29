# Tasks

## 1. B 类语义残留改写

- [ ] 1.1 落地 `B类残留语义修`：把 `CONTRIBUTING.md:14` 布局表复述改写为指向
      workspace-layout spec 的指针。验证: `pnpm check:md` 绿
- [ ] 1.2 补 `Plan/总体计划.md:25` 布局列举缺的 `browser/`、`node/`。
      验证: `pnpm check:md` 绿
- [ ] 1.3 把 `openspec/specs/workspace-layout/spec.md:54,63,84,227,235` 历史对比
      叙述改写为正向断言。验证: `pnpm check:md` 绿
- [ ] 1.4 把 `openspec/specs/ci-matrix/spec.md:164,212` 等剩余"不再手抄/不再内联"
      叙述改写为正向。验证: `pnpm check:md` 绿
- [ ] 1.5 删 `core/Cargo.toml:17-18` 考古注释，只留当前契约。验证: `pnpm check` 绿
- [ ] 1.6 LL-032 措辞与 `scripts/check_md.py:56` 实现对齐（二选一）。
      验证: `pnpm check:md` 绿

## 2. 收尾

- [ ] 2.1 `旧名清零`：本 change 无改名/删除/移动文件，记「不适用」（闸门见
      「不适用」即放行）。验证: `pnpm check` 绿
- [ ] 2.2 `引用归位`：本 change 无 R/D 文件，记「不适用」。验证: `pnpm check` 绿
- [ ] 2.3 `三轴`：按 governance spec「元规则 review 三轴」审本 change diff，
      每轴结论附命令原文与原始输出。验证: 三轴结论表 + 证据贴入完成记录
- [ ] 2.4 `体检`：对 diff 触碰文件全文只读体检（health-check spec apply 态）。
      验证: 体检记录写入完成记录
- [ ] 2.5 `迟到追加`：复查 proposal.md 的 `## 已定裁决` 每个关键词载体任务均已打勾。
      验证: `pnpm check` 绿
- [ ] 2.6 `check:outdated`：跑 `pnpm check:outdated` 并消化所报 LAG。
      验证: `pnpm check:outdated` 绿
- [ ] 2.7 `三态时效`：扫 `openspec/specs/` 全目录，产出更新/新增/退役结论留痕。
      验证: `pnpm check:md` 绿
- [ ] 2.8 `Plan/`：本 change 结论若涉及 `Plan/` 对应章节则当场删除。
      验证: `pnpm check:md` 绿
