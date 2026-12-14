# Design

## Context

I/O 动词家族现状（四端核实）：读侧 `from_text`/`from_bytes` 已落地且编码契约
（白名单 + UTF-8→latin-1 猜测链）以 core `from_bytes` 为唯一实现；写侧
`to_text`/`to_bytes` 已落地，但落盘动词叫 `write_file`（core，cfg not wasm32），
且 core **没有** `from_file`——原生绑定的文件读取是绑定侧胶水用
`std::fs::read_to_string`（UTF-8 严格）+ `from_text` 拼的，latin-1 文件直接
报错，绕开了猜测链。浏览器壳 `writeFile` 返回 void（worker glue 返
`{text, filename}`，壳做 Blob + `<a download>` 自动下载）。

约束：governance spec 受 doc-budget 管控（行数只降不增），新规矩不能靠散文；
`check_verbs.py` 已有三端动词集合相等断言 + `free`/`release` FORBIDDEN 习语。

## Goals / Non-Goals

**Goals:**

- 输出动词家族改齐 `to_*`（`write_file`→`to_file`、`writeFile`→`toFile`）。
- 文件边界下沉 core：新增 `from_file`，原生绑定删胶水透传。
- latin-1 缺口随透传自然修复（`from_file` 走 `from_bytes` 猜测链）。
- "输出动词 MUST `to_*`" 由 `check_verbs.py` FORBIDDEN 规则机器强制。

**Non-Goals:**

- `from_url` bytes 修复（change B）、proptest、`comments.txt` 答卷字段。
- core `write_path` 改名（内部辅助函数，不在用户面）。

## Decisions

### D1：`to_file` 复用 `to_bytes`，暴露可选 `encoding`

`to_file(path, parameter, format, encoding?) -> Result<()>` 内部调
`to_bytes(p, f, enc)` 拿字节再 `std::fs::write`。encoding 与 `to_bytes` 逐字
一致（缺省 UTF-8，可传 `"UTF-8"`/`"ISO-8859-1"` 及别名，超 U+00FF 报错不截断）。
**备选**：不暴露 encoding（内部恒 UTF-8）——否，用户已定与 `to_bytes` 一致；
且 latin-1 解析的文件能按原编码落盘。

### D2：`from_file(path) -> Result<Self>`，读字节→猜测链

core 新增 `from_file`：`std::fs::read(path)`（字节，非 `read_to_string`）→
`from_bytes(&bytes, None, Some(path), None)`。nports 从文件名推断、stem 作 name
（与 `from_text` 的 path 语义一致）。cfg `not(target_arch="wasm32")`。
**备选**：保留绑定侧胶水——否，用户已定删胶水透传；且胶水是 latin-1 缺口的根因。

### D3：浏览器 `toFile` 返回 `Promise<File>`，worker arm 返 `{filename, bytes}`

浏览器无文件系统、wasm 只在 worker：壳 `toFile(path?, parameter, format, encoding?)`
→ postMessage → worker arm 调 `to_bytes` + `write_path` 返 `{filename, bytes}`
→ 壳包 `File`（name = filename，bytes）返回调用方。
**不再自动下载**——下载/剪贴板/另存由调用方决定（File 是 Blob 子类，三用途
全覆盖）。**备选 A/B**（worker 留薄 arm vs 暴露 `write_path` 壳内组合）：
选 A（留 arm），因 `write_path` 是 `&self` 实例方法、壳内调用仍要 postMessage，
拆掉 arm 只多一次往返无收益。

### D4：`path` 参数四端保留

`write_path` 四形状（空/目录/目录+名/目录+名+错扩展名→重建正确扩展名）的
"改名 + 纠错扩展名"逻辑是 core 公开函数，浏览器下载文件名同样需要（nports
必须准确）。**备选**：浏览器删 path——否，用户已定保留（下载文件名可改、
扩展名须纠错）。

### D5：闸门纯机器强制，spec 零增字

`check_verbs.py`：名单 `writeFile`→`toFile`；新增 FORBIDDEN 规则"用户面任何
`write*` 动词即红"（实例 + 静态两集合同扫，与 `free`/`release` 同一习语）。
governance spec 铁律十二只加一个 Scenario（指向闸门，不重述名单）。
**备选**：spec 正文加一句——否，doc-budget 管控 + 用户已定"写了不遵守=无意义"。

### D6：偏离 skrf 的理由（铁律十）

skrf 用 `from_file`/`write_touchstone`（家族自身不统一）。netwave 取 `to_*`
是有意偏离：`from_*`/`to_*` 成对押韵、Rust clippy `wrong_self_convention`
站在 `to_*` 一边（`&self`→owned 形状）、serde_json/pandas 同生态惯例。
偏离理由记录于此（铁律十要求 design.md 写明更强收获）。

## Risks / Trade-offs

- [BREAKING：`write_file`→`to_file`、`writeFile`→`toFile`] → 铁律十二"改名不留
  旧别名"：同一 PR 内旧名在全部端、测试、文档与生成物中消失，闸门机器核对。
- [浏览器 `toFile` 不再自动下载] → 行为变化：调用方须自己触发下载（拿 `File`
  后建 `<a download>`）。这是有意为之——投递方式（下载/剪贴板/另存）属调用方
  决策，库不替用户决定。测试断言同步改。
- [latin-1 文件从报错变成功解析] → 行为变化（修复）：`from_file` 走猜测链后
  latin-1 文件能读。这是 bug 修复，非回归；测试覆盖 latin-1 路径。
- [worker arm 返 bytes 而非 text] → structuredClone 传 `Uint8Array` 无开销；
  latin-1 编码正确投递（text 路径会坏非 UTF-8 字符）。

## Migration Plan

1. core：`write_file`→`to_file`（+encoding）、新增 `from_file`。
2. python/node：删胶水，透传 core；`.pyi`/`.d.mts` 同步。
3. browser：壳 `writeFile`→`toFile`（返 File）、worker arm 改名 + 返 bytes。
4. `check_verbs.py`：名单 + FORBIDDEN。
5. 测试：四端 from_file/to_file（含 latin-1）、浏览器 File 断言。
6. 文档：各端 README 动词表、Plan/测试规划.md 措辞 + 删已执行条目。

回滚：单 change 单 PR，revert 即全量回退（无数据迁移、无持久化格式变更）。
