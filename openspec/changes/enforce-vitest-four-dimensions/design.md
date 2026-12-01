# Design

## Context

See proposal.md - Why. 绑定搬迁后布局定形，三处 vitest coverage 配置阈值维度不齐：
`node/vitest.config.ts`（lines+branches）、`browser/vitest.unit.config.ts`
（lines+branches+functions）、`browser/vitest.e2e.config.ts`（已四维全）。
ci-matrix spec 当前只强制 `lines: 100`。

## Goals / Non-Goals

**Goals:**

- 两处配置补齐到四维全 100，与 e2e 对齐
- ci-matrix spec 覆盖率条款改为四维强制地板
- 未覆盖的函数/语句优先补测试达标

**Non-Goals:**

- 不改 e2e 配置与 typescript 发布壳配置
- 不动 rust/python/native 覆盖率链

## Decisions

- **补测试优先于豁免**：未达 100% 的函数/语句先尝试补测试，结构性不可达才按
  LL-020 标 `/* v8 ignore */` 并附理由。替代方案（直接豁免）被否——用户裁决
  "基本都是可以覆盖的"。
- **spec 统一措辞不逐端列举**：用"所有带 coverage 的 vitest 配置 MUST thresholds
  四维全 100"，避免未来新增配置时再改 spec。替代方案（逐端列举 node/browser/wasm）
  被否——维护成本高且易漏。

## Risks / Trade-offs

- [node/browser 源文件存在防御性 throw 或仅覆盖链激活才走的分支，补测试也命中不到]
  → 按 LL-020 逐条 `/* v8 ignore */` 标注并附理由，禁硬编码行号；实在无法覆盖的
  停下与人讨论（用户裁决）。
- [补测试可能引入脆弱断言] → 测试只验证可观察行为，不断言实现细节。
