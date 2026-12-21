# Proposal

## Why

worker 回复当前没有 transfer，结果缓冲区会被 structured clone 复制。本次要消除这次复制，并研究 `toFile` 的额外 `slice()` 是否抵消收益。

## What Changes

- worker 成功回复时，只 transfer 独立结果缓冲区，不 transfer wasm 线性内存或 core 正在使用的缓冲区。
- 覆盖 `Float64Array`、`{ values, shape }`、`Uint8Array`、`{ filename, bytes }` 四种结果形态；错误回复保持原行为。
- 研究并消除 `toFile` 的额外 `bytes.slice()`。
- 用大缓冲区基准比较纯计算、worker 传输、主线程重建视图和峰值内存。
- 将 `Plan/属性读写规则统一研究.md` 并入 `Plan/性能修复与并行架构.md`，加入实施任务清单，合并后删除重复原文档。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无。铁律八已覆盖结果 buffer 的 transfer 契约，本次不修改 spec 级行为。

## Impact

影响 browser worker 回复、浏览器 shell 的结果重建、`toFile` 的缓冲区处理、测试 harness 和大缓冲区基准。不改变公开 API 返回类型，不引入新依赖。

## Non-goals

- 不实施 SAB、worker 池、wasm64/memory64 或公开 API 迁移。
- 不研究 1GB/3GiB、内部分块、owned-buffer、派生域缓存或 drop 视图生命周期等后续大文件/接口决策。
- 不把 transfer 当作浏览器活视图或 GB 文件全量缓冲问题的解决方案。
- 本次规划不修改项目代码、Plan 文档或主 spec。

## Prior art

- MDN `Worker.postMessage`：<https://developer.mozilla.org/en-US/docs/Web/API/Worker/postMessage>
- MDN `ArrayBuffer`：<https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/ArrayBuffer>
- MDN `WebAssembly.Memory`：<https://developer.mozilla.org/en-US/docs/WebAssembly/Reference/JavaScript_interface/Memory>
- 本仓 `browser/src/netwave.worker.ts`、`browser/src/index.browser.ts` 和 `Plan/性能修复与并行架构.md`。

## 专家增补

- `browser/src/index.browser.ts`：`toFile` 的 `bytes.slice()` 必须纳入收益比较，否则 transfer 的收益可能被抵消。
- `browser/test/unit/harness.ts`：Node harness 的 `structuredClone(..., { transfer })` 能验证 detach，真浏览器仍需验证平台行为。
- `browser/src/netwave.worker.ts`：重复读取、多个结果同时在途和 `drop` 后的结果缓冲区生命周期必须纳入边界测试。

## 已定裁决

- `transfer 目标`：消除 worker 到主线程的一次 structured clone 复制。
- `缓冲区所有权`：只 transfer worker 新分配的独立结果缓冲区，绝不 transfer wasm 线性内存或 core 正在使用的缓冲区。
- `结果形态`：覆盖 `Float64Array`、`{ values, shape }`、`Uint8Array`、`{ filename, bytes }` 四种结果形态，不引入通用递归扫描或新 worker 协议。
- `活视图边界`：transfer 不解决浏览器直接修改数组并写回 core 的活视图要求。
- `收益验收`：用大缓冲区基准比较耗时和峰值内存，不只靠小样本断言收益。
- `实现范围`：先研究 worker 回复 transfer，不同时研究 SAB、worker 池、wasm64 或公开 API 迁移。
- `测试范围`：Node harness 和真浏览器都验证 transfer，覆盖 detach、结果正确性和非缓冲区结果。
- `toFile 复制`：把 `bytes.slice()` 的删除或替代作为 transfer 研究的一部分。
- `错误路径`：transfer 只在成功回复时执行，错误回复不 transfer，并保持现有错误文本。
- `基准指标`：分别记录纯计算、worker 传输、主线程重建视图和峰值内存。
- `边界测试`：重复读取同一个对象、多个结果同时在途和 `drop` 后结果缓冲区的生命周期纳入研究。
- `文档合并`：把 `Plan/属性读写规则统一研究.md` 并入 `Plan/性能修复与并行架构.md`，加入实施任务清单，合并后删除重复原文档。

## 机器化判定

无。
