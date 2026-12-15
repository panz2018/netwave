# Tasks

## 1. core 源码去平台化

- [ ] 1.1 先写失败测试：向 `scripts/tests/test_check_vocab.py` 加用例，向 `core/src` 夹具注入 `#[cfg(target_arch = "wasm32")]` 断言 `check_vocab` 红报（red 先于 green） 验证: `uv run pytest scripts/tests/test_check_vocab.py`
- [ ] 1.2 `闸门`：`scripts/check_vocab.py` Rule 2 禁止 token 集加 `target_arch`/`target_os`，改"spare the legitimate wasm32 target cfg"注释为"平台 cfg 同属污染" 验证: `uv run pytest scripts/tests/test_check_vocab.py`
- [ ] 1.3 `去平台化`：删 `core/src/touchstone.rs` 中 `s_arc`/`s_mut`/`to_file`/`from_file` 4 处 `#[cfg(not(target_arch = "wasm32"))]`，函数变无条件（签名与行为不变） 验证: `cargo check -p netwave --target wasm32-unknown-unknown`
- [ ] 1.4 `去平台化`：`from_url`/`fetch_text` 2 处门 `all(not(target_arch = "wasm32"), feature = "native-http")` 退化为纯 `#[cfg(feature = "native-http")]` 验证: `cargo check -p netwave --target wasm32-unknown-unknown --features native-http`
- [ ] 1.5 `注释改写`：重写 `core/src/touchstone.rs` 中 4 条 "Native-only / excluded from the wasm artifact (and its coverage denominator)" 及 `from_url` "core never links a wasm HTTP stack" 注释为当前契约（不带 LL/spec 指针） 验证: `pnpm check:meta`

## 2. core 清单去平台化与清死重

- [ ] 2.1 `拆目标门`：`core/Cargo.toml` 删 `[target.'cfg(not(target_arch = "wasm32"))'.dependencies]` 段，reqwest 移入 `[dependencies]` 保持 optional 验证: `cargo tree -p netwave`
- [ ] 2.2 `清死重`：删主依赖 `tokio`（`core/src` 零引用）与 `test-http` feature（全仓无人开、现役 spec 零引用），`native-http = ["dep:reqwest"]` 验证: `cargo test -p netwave --features native-http`
- [ ] 2.3 `注释改写`：重写 `core/Cargo.toml` 中 "cfg-gated by target / CI asserts the wasm32 dependency tree" 清单注释为当前契约 验证: `pnpm check:meta`

## 3. CI 覆盖率缺口补充

- [ ] 3.1 `CI缺口` + `覆盖率纳入`：`scripts/run/test_rs.sh` 的 `cargo llvm-cov -p netwave` 加 `--features native-http`，合并为一步（httpmock 单测真跑 + `from_url`/`fetch_text` 进 core 100% 分母），不另加独立 cargo test 步骤 验证: `pnpm test:rs`

## 4. 门禁补回与 spec 落地

- [ ] 4.1 `门禁补回`：browser 覆盖率链（`browser/scripts/test.sh`）加 `cargo tree --offline -p netwave --target wasm32-unknown-unknown` 断言 wasm 依赖树无 reqwest（替代被拆的编译期目标门） 验证: `pnpm test:browser`
- [ ] 4.2 `change落点`：核对 `specs/workspace-layout/spec.md` delta 与主 spec 口径一致（MODIFIED requirement + 平台无关场景 + wasm 依赖树场景） 验证: `openspec validate core-deplatforming --strict`

## 5. 全量验证与收尾

- [ ] 5.1 全量测试全绿（四端 + 跨端对拍，先于 review 排除实现断裂） 验证: `pnpm test`
- [ ] 5.2 `旧名清零`：跑 `pnpm check` 至 exit 0，退役旧名（`test-http`、被删的 `cfg(not(wasm32))` 目标门）残留由门禁从 diff 机器推导自判卷 验证: `pnpm check`
- [ ] 5.3 `引用归位`：对每个被删/改的清单条目与函数，grep 全仓 spec 与文档描述其位置/职责的散文，逐条确认已随改动更新（死引用即改） 验证: `pnpm check:md`
- [ ] 5.4 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，diff 文件集逐文件对上 tasks.md，硬伤清零 验证: `pnpm check`
- [ ] 5.5 `迟到追加`：收尾复查每个 `已定裁决` 关键词的载体任务已打勾，apply 中途新拍板已追加进 proposal.md 并补任务行 验证: `python3 scripts/check_proposal.py`
- [ ] 5.6 `Plan/`：按 apply guidance 核对 `Plan/` 中本 change 相关章节，已完成/已定案章节删除，未完成任务行保留或迁入待办段 验证: `pnpm check:md`
- [ ] 5.7 跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化所报 LAG 至 SUMMARY 归零，复跑至退出码 0 验证: `pnpm check:outdated`
