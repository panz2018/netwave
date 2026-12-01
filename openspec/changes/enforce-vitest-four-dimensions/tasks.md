# Tasks

## 0. 提案承载

- [x] 0.1 `开change`：以 OpenSpec change `enforce-vitest-four-dimensions` 承载本任务（proposal/specs delta/design/tasks 四件齐备并过 `scripts/check_proposal.py`）

## 1. 配置补齐

- [x] 1.1 `node/vitest.config.ts` thresholds 补 `functions: 100, statements: 100`（四维全 100）
- [x] 1.2 `browser/vitest.unit.config.ts` thresholds 补 `statements: 100`（四维全 100）

## 2. 覆盖率达标（red 先于 green）

- [x] 2.1 跑 `pnpm -C node test:unit` 列出 functions/statements 未达 100% 的函数/语句清单（red）——实测已四维全 100，无缺项
- [x] 2.2 `补测试优先`：对 2.1 清单逐条补单元测试至达标；结构性不可达者按 LL-020 标 `/* v8 ignore */` 附理由，无法覆盖的停下与人讨论——清单为空，无需补
- [x] 2.3 跑 `pnpm -C browser test:unit` 列出 statements 未达 100% 的语句清单（red）——实测已四维全 100，无缺项
- [x] 2.4 `补测试优先`：对 2.3 清单逐条补单元测试至达标；结构性不可达者按 LL-020 标 `/* v8 ignore */` 附理由，无法覆盖的停下与人讨论——清单为空，无需补
- [x] 2.5 复跑 `pnpm -C node test:unit` 与 `pnpm -C browser test:unit` 四维全 100（green）

## 3. spec 与文档同步

- [x] 3.1 `spec强制四维` + `统一措辞`：改 `openspec/specs/ci-matrix/spec.md` 覆盖率条款为"所有带 coverage 的 vitest 配置 MUST thresholds 四维全 100"，不逐端列举
- [x] 3.2 `Plan完成后删除`：删 `Plan/绑定放置重构.md`（全文仅含阶段 F 行与第 2 节，整文件删除）+ 同步 `Plan/README.md` 路由行（锚点 `Plan/`）
- [x] 3.3 跑 `pnpm check:md` 至退出码 0

## 4. apply 收尾（按 config.yaml operations.apply 八锚点）

- [x] 4.1 `pnpm test` 全绿（全量测试含四端对拍，先于 review）——EXIT=0，FREQ/TOUCHSTONE/SELF-CHECK 全 PASS
- [x] 4.2 `旧名清零`：跑 `pnpm check`，门禁推导退役清单判卷——退役项为删除文件 `Plan/绑定放置重构.md`，其 basename 无活文件残留（README 路由行已删），门禁放行——EXIT=0
- [x] 4.3 `引用归位`：搬动文件清单含删除文件 `Plan/绑定放置重构.md`，其位置/职责散文引用（`Plan/README.md` 路由行）已随删除更新；门禁 `scripts/check_proposal.py` exit 0 即放行
- [x] 4.4 `三态时效`：扫 `openspec/specs/` 全目录，对照本 change 产出更新/新增/退役三态结论留痕——更新：ci-matrix（已改）；新增：无；退役：无。活文档 grep 无旧口径残留（archive 引用属冻结历史不动）
- [x] 4.5 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，硬伤清零——Standards/Spec/Lessons 三轴均过，diff 文件集逐文件对上 tasks.md
- [x] 4.6 `体检`：对触碰文件全文只读体检（health-check spec apply 态）——已查，无适用代码文件（仅配置/spec/Plan 文档，无注释考古与陈旧事实）
- [x] 4.7 `迟到追加`：复查 `proposal.md` 每个已定裁决关键词的载体任务已打勾——六关键词均有已打勾载体任务
- [x] 4.8 `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化 LAG，复跑至退出码 0——升级 node v26.13.1→26.14.0、pnpm CLI+packageManager 12.23.0→12.25.1、npm 11.21.3→12.2.3；升级后复跑 pnpm check EXIT=0、pnpm test 四端对拍 EXIT=0、check:outdated SUMMARY 0 LAG EXIT=0
- [x] 4.9 `跳过归档体检`：本 change 归档时跳过 health-check spec 的 archive 态只读体检（apply 态 4.6 照常执行，不受本条影响）——裁决已记录于 proposal.md 已定裁决段，归档时执行
