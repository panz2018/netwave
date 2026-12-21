# Tasks

## 1. worker 回复 transfer

- [x] 1.1 `transfer 目标`：先建立失败测试，验证 worker 成功回复的独立结果缓冲区被 transfer，worker 端原缓冲区 detached。验证: `pnpm test`
- [x] 1.2 `缓冲区所有权`：只 transfer worker 新分配的独立结果缓冲区，绝不 transfer wasm 线性内存或 core 正在使用的缓冲区。验证: `pnpm test`
- [x] 1.3 `结果形态`：覆盖 `Float64Array`、`{ values, shape }`、`Uint8Array`、`{ filename, bytes }` 四种结果形态，不引入通用递归扫描或新 worker 协议。验证: `pnpm test`
- [x] 1.4 `错误路径`：transfer 只在成功回复时执行，错误回复不 transfer，并保持现有错误文本。验证: `pnpm test`
- [x] 1.5 `测试范围`：Node harness 和真浏览器都验证 transfer，覆盖 detach、结果正确性和非缓冲区结果。验证: `pnpm test`
- [x] 1.6 `边界测试`：重复读取同一个对象、多个结果同时在途和 `drop` 后结果缓冲区的生命周期纳入研究。验证: `pnpm test`

## 2. shell 与基准

- [x] 2.1 `toFile 复制`：把 `bytes.slice()` 的删除或替代作为 transfer 研究的一部分，避免抵消收益。验证: `pnpm test`
- [x] 2.2 `基准指标`、`收益验收`：用大缓冲区基准分别记录纯计算、worker 传输、主线程重建视图和峰值内存，不只靠小样本断言收益。验证: `pnpm test`
- [x] 2.3 `活视图边界`：不把 transfer 当作浏览器直接修改数组并写回 core 的活视图方案。验证: `pnpm check`
- [x] 2.4 `实现范围`：不同时研究 SAB、worker 池、wasm64 或公开 API 迁移。验证: `pnpm check`

## 3. 跨端验证与文档

- [x] 3.1 执行 cross-binding 跨绑定对拍，验证浏览器改动后四端数值一致性。验证: `pnpm test:cross`
- [x] 3.2 `文档合并`：将 `Plan/属性读写规则统一研究.md` 并入 `Plan/性能修复与并行架构.md`，加入实施任务清单，合并后删除重复原文档；执行 `Plan/` 瘦身检查并保留未完成任务。验证: `pnpm check:md`
- [x] 3.3 本次删除文件 `Plan/属性读写规则统一研究.md`（并入 `Plan/性能修复与并行架构.md`），执行 `引用归位` 并逐条更新散文引用；执行 `旧名清零` 检查退役名称残留。验证: `pnpm check`
- [x] 3.4 apply 中途新增决定时执行 `迟到追加`，把决定写入 proposal 并补对应任务载体。验证: `pnpm check:meta`

## 4. 收尾闸门

- [x] 4.1 执行全量测试，确认四端测试和对拍全绿。验证: `pnpm test`
- [x] 4.2 执行 `三轴` review，按 Standards/Spec/Lessons 对照本 change 工件审实现 diff，硬伤清零。验证: `pnpm check`
- [x] 4.3 最后执行 `check:outdated`，按依赖升级 spec 消化所报 LAG 并复跑至 SUMMARY 归零。验证: `pnpm check:outdated`
