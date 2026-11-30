# Tasks

## 1. core 去 node 绑定（保留 native-http）

- [x] 1.1 `core/src/frequency.rs`：删所有 `#[cfg_attr(feature = "node", napi)]` 属性与
      `#[cfg(feature = "node")] use napi_derive::napi` 导入；`FrequencyUnit`/`WavelengthUnit`
      变纯 Rust enum，`frequency_units()`/`live_count()` 变纯 `pub fn`（逻辑留 core，见
      `frequency_units/live_count 留 core`）。
- [x] 1.2 `core/src/frequency.rs`、`core/src/touchstone.rs`：提 napi 的注释改写为当前契约
      （core 是词汇真相源，各端 pyclass/napi enum 由 build.rs/gen_values 机械生成），不留
      考古叙述。
- [x] 1.3 `core/Cargo.toml`：删 `napi`、`napi-derive` optional 依赖与 `node` feature；保留
      `native-http`（见 `native-http 保留`）。
- [x] 1.4 验证：`cargo tree -p netwave`（默认 feature）只剩 num-complex/strum/thiserror，
      无 napi；`cargo check -p netwave` 通过。

## 2. node crate 自持绑定（codegen + wrapper）

- [x] 2.1 扩 `node/build.rs`：保留 `napi_build::setup()`，新增构建期读
      `../core/src/frequency.rs`、正则提取 `FrequencyUnit`/`WavelengthUnit` 变体名、生成
      `OUT_DIR/enums.rs`（带 `#[napi]`/derive），实现 `node build.rs 生成 napi enum`
      （复用 `python/build.rs` 模式，见 `build.rs 各写一份`）。
- [x] 2.2 新增 `node/src/enums.rs`：`include!` 生成的枚举；`node/src/lib.rs` 改用本地生成
      枚举，newtype `Frequency`/方法签名处经 core 已有 `from_ordinal()`/`FromStr` 做
      core↔node 枚举转换（JS 公开面 `FrequencyUnit.GHz` 不变）。
- [x] 2.3 `node/src/lib.rs`：加 `#[napi] fn frequency_units()`/`live_count()` wrapper 调用
      core 纯函数（见 `frequency_units/live_count 留 core`）。
- [x] 2.4 `node/Cargo.toml`：删对 core 的 `features=["node"]`（保留 `native-http`）。
- [x] 2.5 先写失败测试再补实现：`node/test/` 逐 variant 加 `FrequencyUnit`/`WavelengthUnit`
      传入用例，使生成枚举进 node 覆盖率分母后仍达地板。
- [x] 2.6 验证：`pnpm -C node build:debug` 重新生成 `.d.ts` 成员集合与现状一致；
      `pnpm -C node test:unit` 全绿。

## 3. 防漂移闸门（check_vocab.py 扩规则）

- [x] 3.1 `scripts/check_vocab.py`：新增「core 绑定符号禁用」规则，扫描范围含 `core/src/`
      与 `core/Cargo.toml`（见 `闸门扫 Cargo.toml`），命中 napi/napi-derive/napi_derive/
      pyo3/pyclass/wasm_bindgen/js_sys/web_sys 任一子串即红（见 `闸门覆盖三端`），纯子串
      匹配连注释一起拦（见 `闸门连注释拦`）。挂点即 `check_vocab.py`（见 `闸门挂 check_vocab`）。
- [x] 3.2 `scripts/check_vocab.py` docstring：说明脚本管「绑定边界污染」两族（词汇手抄 +
      core 含绑定符号），保留现名不改名不动接线（见 `check_vocab 保留现名`）。
- [x] 3.3 新规则不补单测（见 `闸门不配单测`）：确认 `scripts/check_vocab.py` 不在
      `pyproject.toml` `[tool.coverage.run].source` 评分清单内。
- [x] 3.4 验证：向 `core/src/frequency.rs` 临时注入 `napi` 子串，`pnpm check` 红报行号；
      还原后 `pnpm check` 绿。

## 4. spec 与文档同步

- [x] 4.1 `openspec/specs/workspace-layout/spec.md`：把「core 零绑定依赖」不变式从
      browser/python 扩到 node（见 `不变式写 workspace-layout`），与本 change delta 一致。
- [x] 4.2 `openspec/specs/frequency-unit/spec.md`：「跨端零手抄暴露」Node 侧机制改为
      build.rs 生成，与 delta 一致。
- [x] 4.3 本 change 单 change 全包不拆（见 `单 change 不拆`）。

## 5. 收尾闸门与打勾（逐锚点）

- [x] 5.1 `pnpm test` 全绿（全量含四端对拍，先于 review）。
- [x] 5.2 `Plan/`：删除 `Plan/绑定放置重构.md` §1 问题与 §6 待拍板项已完成章节、收窄为只留
      阶段 F，跑 `pnpm check:md`（锚点 `Plan/`）。
- [x] 5.3 三态时效：扫 `openspec/specs/` 全目录，对照本次产出更新/新增/退役结论留痕
      （锚点 `三态时效`）。更新：workspace-layout（requirement 改名扩 node）、frequency-unit
      （Node 机制改 build.rs 生成）、project-governance（铁律十一修复位置去「core 绑定宏段」）。
- [x] 5.4 旧名清零：从 git diff 列消失的旧标识符/feature（core `node` feature 等），全仓 grep
      确认活文件引用已同步、零残留（锚点 `旧名清零`）。core `node` feature 全仓无残留引用。
- [x] 5.5 引用归位：对 git diff --name-status HEAD 报出的 R/D 文件，grep 全仓描述其位置/
      职责的散文（含铁律十一「core 绑定宏段」）逐条更新，列 R/D 清单（锚点 `引用归位`）。
      无 R/D 文件；散文更新：project-governance 铁律十一「修复位置」改指 core 本身。
- [x] 5.6 三轴 review：按 governance spec「元规则 review 三轴」对照本 change 工件审实现
      diff，diff 文件集逐文件对上 tasks.md，硬伤清零（锚点 `三轴`）。实现 13 文件对 tasks 1-4，
      收尾 5 文件对 tasks 5；pnpm check/test 全绿。
- [x] 5.7 体检：对触碰文件全文只读体检（health-check spec apply 态），发现落 Plan/
      等点名，不阻塞（锚点 `体检`）。coverage_gate.py 豁免逻辑与 docstring 已对账一致，无发现。
- [x] 5.8 迟到追加：复查 proposal.md `## 已定裁决` 每个关键词载体任务已打勾，未打勾即红
      （锚点 `迟到追加`）。13 条裁决关键词均有对应已打勾载体任务。
- [x] 5.9 `pnpm check:md` 全绿（改任何 .md 后必跑）。
- [x] 5.10 最后一项：跑 `pnpm check:outdated` 并按 dependency-upgrade spec「apply 末尾
      体检与升级预授权」消化所报 LAG（升级 + 全闸门 + 四端对拍），复跑至退出码 0
      （SUMMARY 归零）（锚点 `check:outdated`）。SUMMARY: 0 LAG，无需升级。
- [x] 5.11 `跳过归档体检`：本 change 归档时跳过 health-check spec archive 态体检（全项目
      存量扫描）；apply 态体检已做见 5.7，不受本裁决影响。
