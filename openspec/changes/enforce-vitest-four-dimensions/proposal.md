# Proposal

## Why

vitest 覆盖率配置的 thresholds 维度不统一：node 只有 lines+branches，browser unit 缺 statements，e2e 已满四维。ci-matrix spec 当前只强制 `lines: 100`，functions/statements 无约束。绑定搬迁完成后布局已定形，需统一收紧到四维全 100 并写入 spec 成为强制地板。

## What Changes

- `node/vitest.config.ts`：thresholds 补 `functions: 100, statements: 100`
- `browser/vitest.unit.config.ts`：thresholds 补 `statements: 100`
- 为未覆盖的函数/语句补充测试（优先补测试，结构性不可达再讨论豁免）
- ci-matrix spec 覆盖率条款从"lines: 100"改为"所有带 coverage 的 vitest 配置 MUST thresholds 四维全 100"
- Plan/绑定放置重构.md 删除阶段 F 行与第 2 节（任务完成后）

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `ci-matrix`：覆盖率条款从"Node/wasm 用 vitest coverage `lines: 100`"改为"所有带 coverage 的 vitest 配置 MUST thresholds 四维（lines/branches/functions/statements）全 100"

## Impact

- `node/vitest.config.ts` — thresholds 字段
- `browser/vitest.unit.config.ts` — thresholds 字段
- `node/src/index.node.ts` — 可能需要补测试覆盖未命中的函数/语句
- `browser/src/index.browser.ts`、`browser/src/netwave.worker.ts` — 同上
- `openspec/specs/ci-matrix/spec.md` — 覆盖率条款措辞
- `Plan/绑定放置重构.md` — 删除已完成段落

## Non-goals

- 不改 `browser/vitest.e2e.config.ts`（已满四维）
- 不改 `typescript/vitest.config.ts`（发布壳测试，无 coverage，豁免）
- 不改 python/core/native 覆盖率工具链（已有独立地板机制）

## Prior art

- `browser/vitest.e2e.config.ts` 已是四维全 100 的参考实现
- `openspec/specs/ci-matrix/spec.md` 第 384 行当前口径

## 专家增补

- `scripts/check_ci.py` 应确认新阈值不破坏 CI wiring 检查（该脚本只验 `--coverage` flag 存在性，不验 thresholds 值，无需改动）

## 已定裁决

- `开change`：本任务以 OpenSpec change 承载，不直接改
- `补测试优先`：先全部补测试覆盖，实在覆盖不了的再讨论豁免
- `spec强制四维`：ci-matrix spec 改为四维全 100 强制地板
- `统一措辞`：spec 用"所有带 coverage 的 vitest 配置 MUST thresholds 四维全 100"，不逐端列举
- `Plan完成后删除`：任务完成后删除 Plan 阶段 F 行与第 2 节
- `跳过归档体检`：本 change 归档时跳过 health-check spec 的 archive 态只读体检；apply 态被触碰文件体检照常执行
