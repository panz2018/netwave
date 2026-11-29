# Tasks

## 1. 落地元规则与账本

- [ ] 1.1 落地 `覆盖率确定性元规则`：把「元规则 治理脚本覆盖率确定性」整条 Requirement
      （含两个 Scenario 与反例锚点）写入 `openspec/specs/project-governance/spec.md`
      元规则段。验证: `pnpm check` 绿
- [ ] 1.2 落地 `新增LL-116`：在 `openspec/specs/lessons-learned/ci.md` 新增 LL-116
      （犯过/规则/复发检测四要素，复发检测 = 干净克隆跑 `pnpm check`），并在
      `openspec/specs/lessons-learned/INDEX.md` 补对应行。验证: `pnpm check` 绿
- [ ] 1.3 记录 `不加克隆闸门`：确认本 change 未新增本地"干净副本跑 check"闸门，
      结论写入元规则容差段（CI 承担该检测）。验证: `pnpm check` 绿
- [ ] 1.4 记录 `不加目录排除`：确认 `scripts/check_dead_paths.py` 保持 `is_file()`
      兜底 + 确定性测试，未加构建/测试输出目录白名单。验证: `pnpm check` 绿
- [ ] 1.5 记录 `不配机器闸门`：确认元规则容差为 Standards 轴人工核查、无 exit 0
      脚本。验证: `pnpm check` 绿

## 2. 收尾

- [ ] 2.1 `旧名清零`：本 change 无改名/删除/移动文件，记「不适用」。验证: `pnpm check` 绿
- [ ] 2.2 `引用归位`：本 change 无 R/D 文件，记「不适用」。验证: `pnpm check` 绿
- [ ] 2.3 `三轴`：按 governance spec「元规则 review 三轴」审本 change diff，
      每轴结论附命令原文与原始输出。验证: 三轴结论表 + 证据贴入完成记录
- [ ] 2.4 `体检`：对 diff 触碰文件全文只读体检（health-check spec apply 态）。
      验证: 体检记录写入完成记录
- [ ] 2.5 `迟到追加`：复查 proposal.md 的 `## 已定裁决` 每个关键词载体任务均已打勾。
      验证: `pnpm check` 绿
- [ ] 2.6 `三态时效`：扫 `openspec/specs/` 全目录，产出更新/新增/退役结论留痕。
      验证: `pnpm check` 绿
- [ ] 2.7 `Plan/`：本 change 结论不涉及 `Plan/`，记「不适用」。验证: `pnpm check` 绿
- [ ] 2.8 `skip-archive-health-check`：归档时跳过 health-check spec 的 archive 态
      全项目体检（人工裁决 2026-11-29）；apply 态被触碰文件体检（2.4）照常执行。
      验证: 归档时确认未执行 archive 态体检且 apply 态体检记录在案
- [ ] 2.9 `check:outdated`：跑 `pnpm check:outdated` 并消化所报 LAG。
      验证: `pnpm check:outdated` 绿
