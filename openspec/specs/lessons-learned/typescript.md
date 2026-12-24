# LL ledger — scope: typescript

## Entries

### LL-017 napi/wasm 绑定实现细节

- 犯过：napi `Buffer::from(vec)` 内部 `mem::forget`，JS 侧重建须传满容量
  （`Complex<f64>` = `v.capacity()*16` 字节）否则 GC double-free；返回裸
  Vec 退化为逐元素 JS Array；napi CLI 旗标升级漂移（`--manifest-path` 非
  `--cargo-cwd`、`--format commonjs` 非 `cjs`）；wasm target 用 `web` 非
  `bundler`（bundler glue 在 node/vitest 加载不了）；wasm init 传
  `{ module_or_path: bytes }`（node 无 `fetch("file:...")`）；
  `js_sys::WebAssembly::Memory`（无 `js_sys::Memory`）；wasm 线性内存
  transfer 会 detach instance，须 `.slice()` 出新 ArrayBuffer 再 transfer；
  `src/` shell import `"../dist/..."`，`publish_shell.mjs` 复制进 `dist/`
  时改写为 `"./..."`——只改 `src/` 禁手改 `dist/`；平台分包
  （`netwave-{os}-{arch}`）发布时才创建，脚手架期禁列进
  `optionalDependencies`（未发布名破坏 frozen-lockfile）
- 规则：按上列约束实现；napi 升级后重查旗标
- 复发检测：`pnpm -C node build:debug && pnpm -C browser build` + vitest 双套件

### LL-024 改 core 后重建 node/wasm

- 犯过：未重建即测试/对拍，比到陈旧产物
- 规则：`pnpm -C node build:debug` + `pnpm -C browser build` 先于任何测试/对拍
- 复发检测：`pnpm test:cross` 前置重建
- 保留判定：`test:cross` 不重建，陈旧产物通过对拍，前置重建纪律仍靠 review

### LL-025 覆盖率豁免用 v8 ignore 且逐条附理由

- 犯过：无（预防性，铁律七落地）
- 规则：`/* v8 ignore start/stop */` + 每条理由注释；禁整文件豁免
- 复发检测：vitest coverage 配置 + review Standards 轴 grep

### LL-026 容器内 napi machine-id 坑

- 犯过：容器报 `Skipping cross-process filesystem reconciliation lock`
  （missing: machine）
- 规则：`/etc/machine-id` 须 `^[0-9a-f]{32}$`（带横线 UUID 校验失败）；
  无害仅跳锁；消音：
  `cat /proc/sys/kernel/random/uuid | tr -d '-' | sudo tee /etc/machine-id`
- 复发检测：文字规则（环境类，不可自动门禁）

### LL-051 napi `usize` 映射 bigint 破坏三端类型平价

- 犯过：node `Frequency::npoints()` 返回 `usize`，napi 映射成 JS `bigint`，
  而 wasm/Python 同方法返回 `number`/`int`，三端类型不一致（铁律九）
- 规则：跨端返回整数一律 `u32`（f64 精确可表示），MUST NOT 用 `usize`/
  `isize`（napi→bigint）；与 `live_count` 同因（见 frequency.rs 注释）
- 复发检测：review Standards 轴 grep napi 签名中的 `usize`/`isize`；
  `check_vocab_types.py` 扩类型断言时覆盖返回类型

### LL-123 wasm32 stable 下 panic 不可 catch，注册表 MUST NOT 持锁跨调用

- 犯过：设计"panic=unwind + catch_unwind 兜 worker 存活"并写进提案，实测
  整条路线物理不可能——stable rustc wasm32 只发 legacy EH（现代 Chromium
  已删支持），panic 直接 trap 成 `RuntimeError: unreachable`；预编译 std
  仅 abort 线（纯 cargo unwind 报 `core requires panic strategy abort`），
  wasm-pack 写死 `panic_abort`。连带发现：wasm 无 atomics 时 std mutex 是
  一个 bool（`sys/sync/mutex/no_threads.rs`），trap 跳过 `MutexGuard::drop`
  → 锁永久卡死，持锁调用让实例一次性报废（探针：trap 后下次 lock 即 trap）
- 规则：browser 注册表对 core 的调用 MUST 走 take-out（先取出资源、释放锁、
  再调用、成功后放回）——trap 只丢该句柄，表与其余句柄存活（探针实证）。
  MUST NOT 写"无限存活"：每次 trap 泄漏该调用栈段（`call` 导出 SP 只减不
  重置）与参数堆/externref 槽，浅 panic 数千次量级后栈耗尽。防线唯一真相
  = core 零可达 panic，take-out 只是最后保险；wasm panic 机制结论再引用
  以 change `nports-guard-simd-unwind` design.md 实测记录为准，禁重新调研
- 复发检测：`cargo test -p netwave-browser`（native panic 存活测试，
  `browser/scripts/test.sh` 执行）；review Standards 轴 grep `resources.rs` 出现持锁
  `resource.call`/持锁闭包即打回
