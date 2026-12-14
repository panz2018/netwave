# Proposal

## Why

I/O 动词家族名不押韵：读侧是 `from_text`/`from_bytes`/`from_file`，写侧却混着
`to_text`/`to_bytes` 与 `write_file`——`write_*` 是另起的家族名、与读侧不押韵，
且 core 根本没有 `from_file`（原生绑定的文件读取是绑定侧胶水用 UTF-8 严格的
`read_to_string` 实现的，latin-1 文件直接报错，绕开了 `from_bytes` 已定的
UTF-8→latin-1 猜测链）。本 change 把家族改齐（`to_*`）并把文件边界下沉 core，
顺带用闸门钉死"输出动词 MUST `to_*`"，不靠散文。

## What Changes

- **BREAKING** core `write_file` → `to_file`，签名加可选 `encoding`（与
  `to_bytes` 一致：缺省 UTF-8，可传 `"UTF-8"`/`"ISO-8859-1"` 及别名），
  实现复用 `to_bytes`；cfg `not(target_arch="wasm32")` 门控不变。
- core 新增 `from_file(path) -> Result<Self>`（cfg not wasm32）：读字节 →
  `from_bytes` 猜测链；nports 从文件名推断、stem 作 name。
- python/node **删绑定侧文件胶水**，透传 core `from_file`/`to_file`——latin-1
  缺口随透传自然修复（行为变化：latin-1 文件从报错变为成功解析）。
- **BREAKING** 浏览器 `writeFile` → `toFile(path?, parameter, format, encoding?) -> Promise<File>`：worker glue arm 改名 `toFile`、返回 `{filename, bytes}`
  （bytes 来自 `to_bytes`，latin-1 编码正确投递）；壳包成 `File` 返回调用方，
  **不再自动触发下载**——下载/剪贴板/另存由调用方决定（File 是 Blob 子类）。
- `scripts/check_verbs.py`：名单 `writeFile`→`toFile`，新增 FORBIDDEN 规则
  "用户面任何 `write*` 动词即红"（与现有 `free`/`release` FORBIDDEN 同一习语）
  ——这是"输出动词 MUST `to_*`"的纯闸门形态，governance spec 零新增文字。
- `Plan/测试规划.md`：「已按请求编码编好」措辞改"默认 UTF-8 编码（encoding
  可选）"消歧；本 change 落地后删除对应已执行条目。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `project-governance`: 铁律十二「API 名字单源，禁别名壳」新增一个 Scenario
  ——输出动词家族 `to_*` 由 `check_verbs.py` FORBIDDEN 规则机器强制（正文零
  新增，只加 Scenario；doc-budget 管控下文字只降不增）。

## Impact

- **代码**：`core/src/touchstone.rs`（`write_file`→`to_file` + `from_file`
  新增）、`python/src/lib.rs` + `_netwave.pyi`、`node/src/lib.rs`（删胶水透传）、
  `browser/src/index.browser.ts` + `touchstone_glue.rs`（arm 改名与返回值）。
- **测试**：core `tests/touchstone_write.rs`/`touchstone_parse.rs`、四端
  from_file/to_file 测试、`scripts/check_verbs.py` 单测。
- **闸门**：`check_verbs.py`（名单 + FORBIDDEN）。
- **文档**：各端 README 的动词表、`Plan/测试规划.md`。
- **受影响铁律**：铁律十（API 对齐 skrf——skrf 用 `from_file`/无 to_file，
  本改名是 netwave 自有家族决策，design.md 记偏离理由）、铁律十二（名字单源
  ——改名不留旧别名，闸门强制）。

## Non-goals

- `from_url` 改 bytes + 猜测链（缺口与修法已留档 Plan，另开 change B）。
- proptest 随机字节不 panic（core 尚无 proptest 依赖，独立 change）。
- oracle 答卷 `comments.txt` 字段（归 oracle 布局迁移批次）。
- core `write_path` 不改名（内部辅助函数，不在用户面暴露，闸门不管辖）。
- governance spec 正文新增"输出动词 MUST `to_*`"散文（纯闸门实现，spec 零增字）。

## Prior art

- serde_json `to_string`/`to_vec`/`to_writer` ↔ `from_str`/`from_slice`/
  `from_reader`：输出动词取 `to_*`、与读侧成对的生态惯例
  （`core/src/touchstone.rs` 的 `to_text`/`to_bytes` 已循此例）。
- pandas `to_csv`/`to_json`/`to_numpy`：同上，输出侧统一 `to_*` 前缀。
- Rust clippy `wrong_self_convention`：`to_*` = 借 `&self` 造新值（分配、
  非廉价），`write_*` = 往 sink 写（`io::Write::write(&mut self)`）；本仓三个
  输出动词全是 `&self`→owned，形状属 `to_*`。
- scikit-rf `Network.from_file`/`write_touchstone`（skrf 自身家族也不统一，
  netwave 取 `to_*` 是有意偏离，理由见 design.md）。

## 专家增补

- `check_verbs.py` 的 FORBIDDEN 规则须同时覆盖**实例动词与静态动词**两个集合
  （`TOUCHSTONE_VERBS` 与 `FREQUENCY_VERBS`），防将来 Frequency 加 `write*`
  动词漏网（现状名单已分两集合，规则须同扫）。
- 浏览器 `toFile` 返回 `File` 后，现状 `writeFile` 测试里 stub `<a download>`
  的断言（`browser/test/unit/touchstone.test.ts`、`coverage-gaps.test.ts`）
  须改为断言返回的 `File` 对象（name/bytes），下载触发逻辑移出库、归调用方。
- core `from_file` 读字节须用 `std::fs::read`（非 `read_to_string`），错误
  类型沿用 `TouchstoneError`，与 `from_bytes` 的 I/O 错误臂一致。

## 已定裁决

- `from_file`：core 新增，读字节→`from_bytes` 猜测链（latin-1 缺口随透传修复），
  签名 `(path) -> Result<Self>`，nports 从文件名推断。
- `to_file`：core `write_file` 改名，签名 `(path, parameter, format, encoding?) -> Result<()>`，复用 `to_bytes`；返回 `()`（纯落盘副作用）。
- 绑定侧：python/node **删胶水透传** core `from_file`/`to_file`（零胶水）。
- 浏览器：`toFile(path?, parameter, format, encoding?) -> Promise<File>`；
  worker arm 返 `{filename, bytes}`（bytes 来自 `to_bytes`）；壳包 `File`，
  不自动下载。
- `path` 参数四端保留（改名 + 扩展名纠错逻辑在 core `write_path`，浏览器
  下载文件名同样需要）。
- `encoding` 参数与 `to_bytes` 一致（缺省 UTF-8，可传字符串走同一别名解析）。
- "输出动词 MUST `to_*`" **纯闸门**：扩 `check_verbs.py` FORBIDDEN 规则，
  governance spec 零新增文字（doc-budget 管控）。
- change 切分：本 change A（改名 + from_file/to_file + latin-1 修复）；
  `from_url` bytes 修复另开 change B（本批不做）。
- proptest、`comments.txt` 答卷字段不归本 change。
- DoD：`pnpm check` 全绿 + 四端测试（含新 from_file/to_file）+
  `check_verbs.py` 名单更新后绿。
