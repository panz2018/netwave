# Tasks

## 0. 提案承载

- [ ] 0.1 `开change`：以 OpenSpec change `enforce-vitest-four-dimensions` 承载本任务（proposal/specs delta/design/tasks 四件齐备并过 `scripts/check_proposal.py`）

## 1. 配置补齐

- [ ] 1.1 `node/vitest.config.ts` thresholds 补 `functions: 100, statements: 100`（四维全 100）
- [ ] 1.2 `browser/vitest.unit.config.ts` thresholds 补 `statements: 100`（四维全 100）

## 2. 覆盖率达标（red 先于 green）

- [ ] 2.1 跑 `pnpm -C node test:unit` 列出 functions/statements 未达 100% 的函数/语句清单（red）
- [ ] 2.2 `补测试优先`：对 2.1 清单逐条补单元测试至达标；结构性不可达者按 LL-020 标 `/* v8 ignore */` 附理由，无法覆盖的停下与人讨论
- [ ] 2.3 跑 `pnpm -C browser test:unit` 列出 statements 未达 100% 的语句清单（red）
- [ ] 2.4 `补测试优先`：对 2.3 清单逐条补单元测试至达标；结构性不可达者按 LL-020 标 `/* v8 ignore */` 附理由，无法覆盖的停下与人讨论
- [ ] 2.5 复跑 `pnpm -C node test:unit` 与 `pnpm -C browser test:unit` 四维全 100（green）

## 3. spec 与文档同步

- [ ] 3.1 `spec强制四维` + `统一措辞`：改 `openspec/specs/ci-matrix/spec.md` 覆盖率条款为"所有带 coverage 的 vitest 配置 MUST thresholds 四维全 100"，不逐端列举
- [ ] 3.2 `Plan完成后删除`：删 `Plan/绑定放置重构.md` 阶段 F 行与第 2 节（锚点 `Plan/`）
- [ ] 3.3 跑 `pnpm check:md` 至退出码 0

## 4. apply 收尾（按 config.yaml operations.apply 八锚点）

- [ ] 4.1 `pnpm test` 全绿（全量测试含四端对拍，先于 review）
- [ ] 4.2 `旧名清零`：跑 `pnpm check`，门禁推导退役清单判卷（本 change 纯内容修改，清单为空即放行）
- [ ] 4.3 `引用归位`：搬动文件清单为空（纯内容修改），门禁 `scripts/check_proposal.py` exit 0 即放行
- [ ] 4.4 `三态时效`：扫 `openspec/specs/` 全目录，对照本 change 产出更新/新增/退役三态结论留痕（ci-matrix 需改已改，无新增/退役）
- [ ] 4.5 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，硬伤清零
- [ ] 4.6 `体检`：对触碰文件全文只读体检（health-check spec apply 态），发现落 `Plan/` 等点名
- [ ] 4.7 `迟到追加`：复查 `proposal.md` 每个已定裁决关键词的载体任务已打勾
- [ ] 4.8 `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化 LAG，复跑至退出码 0
- [ ] 4.9 `跳过归档体检`：本 change 归档时跳过 health-check spec 的 archive 态只读体检（apply 态 4.6 照常执行，不受本条影响）
