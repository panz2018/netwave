# Design

## Context

worker 回复当前没有 transfer，结果缓冲区会被 structured clone 复制。`toFile` 的 shell 还会执行 `bytes.slice()`。现有公开 API 返回类型必须保持不变。

## Goals / Non-Goals

**Goals:**

- 消除 worker 到主线程的一次 structured clone 复制。
- 只 transfer 独立结果缓冲区，保持单点所有权。
- 研究并消除 `toFile` 的额外 `bytes.slice()`。

**Non-Goals:**

- 不实施 SAB、worker 池、wasm64/memory64 或公开 API 迁移。
- 不研究后续大文件/接口决策。
- 不把 transfer 当作活视图或 GB 文件全量缓冲问题的解决方案。

## Decisions

- 只 transfer worker 新分配的独立结果缓冲区，绝不 transfer wasm 线性内存或 core 正在使用的缓冲区。
- 覆盖 `Float64Array`、`{ values, shape }`、`Uint8Array`、`{ filename, bytes }` 四种结果形态，不引入通用递归扫描或新 worker 协议。
- transfer 只在成功回复时执行，错误回复不 transfer，并保持现有错误文本。
- 主线程从返回的 `ArrayBuffer` 重建 `Float64Array` 或 `Uint8Array` 视图。
- `toFile` 的 `bytes.slice()` 删除或替代，避免抵消 transfer 的收益。
- 用大缓冲区基准分别记录纯计算、worker 传输、主线程重建视图和峰值内存。
- 重复读取、多个结果同时在途和 `drop` 后的结果缓冲区生命周期纳入边界测试。
- 将 `Plan/属性读写规则统一研究.md` 并入 `Plan/性能修复与并行架构.md`，加入实施任务清单，合并后删除重复原文档。

## Risks / Trade-offs

- [transfer 后 worker 端原缓冲区失效] → 只 transfer 独立结果缓冲区，并验证 worker 不再使用它。
- [transfer 不能解决活视图] → 不把 transfer 当作共享内存或写回 core 的方案。
- [toFile 的额外复制可能抵消收益] → 删除或替代 `bytes.slice()`，并用大缓冲区基准比较。
- [错误路径可能改变所有权语义] → 错误回复不 transfer，保持现有错误文本。
- [小样本无法证明收益] → 用大缓冲区基准比较耗时和峰值内存。

## Migration Plan

先建立失败测试和大缓冲区基准，再修改 worker 回复和 shell 的结果重建；跨端改动同步测试、类型声明和对拍。文档合并单独执行，合并后删除重复文档并运行 Markdown 门禁。

## Open Questions

无。
