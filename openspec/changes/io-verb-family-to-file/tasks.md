# Tasks

## 1. core：文件边界下沉与动词改名

- [ ] 1.1 red：core 新增 `from_file` 失败测试（latin-1 文件经 `from_file` 成功解析、UTF-8 文件成功、缺文件报错），看到 red 后实现 `from_file(path) -> Result<Self>`（`std::fs::read` → `from_bytes` 猜测链，cfg not wasm32）；验证: `cargo test -p netwave from_file`
- [ ] 1.2 red：core `to_file` 失败测试（写出字节与 `to_bytes` 一致、encoding 别名解析、超 U+00FF latin-1 报错），看到 red 后把 `write_file` 改名 `to_file` 并加可选 `encoding`（复用 `to_bytes`）；验证: `cargo test -p netwave to_file`
- [ ] 1.3 core 旧名清零：`write_file` 在 core/src、core/tests、benches 中消失（grep 无残留），`write_path` 保持不变；验证: `pnpm check`

## 2. python 绑定：删胶水透传

- [ ] 2.1 red：python `from_file`/`to_file` 失败测试（latin-1 文件经 `from_file` 成功、`to_file` encoding 别名），看到 red 后删绑定侧胶水透传 core（`from_file`/`to_file`），`.pyi` 同步改名与签名；验证: `pnpm test:py`
- [ ] 2.2 python 旧名清零：`write_file`/`read_to_string` 胶水在 python/src、python/tests、`_netwave.pyi` 中消失；验证: `pnpm check`

## 3. node 绑定：删胶水透传

- [ ] 3.1 red：node `fromFile`/`toFile` 失败测试（latin-1 文件经 `fromFile` 成功、`toFile` encoding 别名），看到 red 后删绑定侧胶水透传 core（AsyncTask 保留），`.d.mts` 同步改名与签名；验证: `pnpm test:native`
- [ ] 3.2 node 旧名清零：`writeFile`/`read_to_string` 胶水在 node/src、node/test、生成物 `.d.mts`/`.d.cts` 中消失；验证: `pnpm check`

## 4. browser：toFile 返回 File

- [ ] 4.1 red：browser `toFile` 失败测试（返回 `File` 对象、name = 纠错后文件名、bytes 与 `toBytes` 一致、不再自动触发下载），看到 red 后改壳 `writeFile`→`toFile(path?, parameter, format, encoding?) -> Promise<File>`；验证: `pnpm test:browser`
- [ ] 4.2 worker glue arm 改名：`touchstone_glue.rs` 的 `"writeFile"` arm → `"toFile"`，返回 `{filename, bytes}`（bytes 来自 `to_bytes`）；验证: `pnpm test:browser`
- [ ] 4.3 browser 旧名清零：`writeFile` 在 browser/src、browser/test、生成物 `.d.mts`/`.mjs` 中消失；验证: `pnpm check`

## 5. 闸门：输出动词 to_* 机器强制

- [ ] 5.1 red：`check_verbs.py` 单测加"用户面 `write*` 动词即红"失败用例，看到 red 后实现 FORBIDDEN 规则（实例 + 静态两集合同扫），名单 `writeFile`→`toFile`；验证: `python3 scripts/check_verbs.py`
- [ ] 5.2 闸门接进 CI：确认 `check_verbs.py` 已在 `pnpm check:meta` 或 node job `test:cross` 步骤中运行（现状已接，核对即可）；验证: `pnpm check:meta`

## 6. cross-binding 对拍

- [ ] 6.1 四端 `from_file`/`to_file` 跨绑定对拍：同一文件经四端读写结果一致（原生三端 bit 级、wasm `core_tol`），扩展 `oracle/compare_cross.py` 答卷或四端测试断言；验证: `pnpm test:cross`

## 7. 文档与 Plan 同步

- [ ] 7.1 各端 README 动词表更新：`write_file`→`to_file`、`writeFile`→`toFile`、新增 `from_file`（core/python/node/browser 四份 README）；验证: `pnpm check:md`
- [ ] 7.2 Plan/测试规划.md：「已按请求编码编好」措辞改"默认 UTF-8 编码（encoding 可选）"；本 change 落地后删除「文件边界动词设计决策」节已执行条目与下期任务清单对应行；验证: `pnpm check:md`

## 8. 引用归位与收尾

- [ ] 8.1 Plan/ 同步（apply guidance 锚点 `Plan/`）：本 change 完成的任务/定案结论在 Plan/测试规划.md 的对应章节当场删除，未完成任务行保留或迁入待办段，删后跑 check:md；验证: `pnpm check:md`
- [ ] 8.2 全量测试（apply guidance：review 之前 `pnpm test` 全绿）：四端对拍 + latin-1 路径全过，先于 review 排除实现断裂；验证: `pnpm test`
- [ ] 8.3 旧名清零（apply guidance 锚点 `旧名清零`）：改名/移动/删除的公开符号（`write_file`→`to_file`、`writeFile`→`toFile`）退役残留由门禁从 diff 机器推导并自判卷；验证: `pnpm check`
- [ ] 8.4 引用归位（apply guidance 锚点 `引用归位`）：对每个搬动/改名文件 grep 全仓 spec 与文档中描述其位置/职责的散文，逐条确认已随改动更新（死引用即改）；验证: `pnpm check`
- [ ] 8.5 三轴 review（apply guidance 锚点 `三轴`）：按 governance spec「元规则 review 三轴」（Standards/Spec/Lessons）对照本 change 工件审实现 diff，diff 文件集逐文件对上 tasks.md，硬伤清零才准入 check:outdated；验证: `pnpm check`
- [ ] 8.6 迟到追加复查（apply guidance 锚点 `迟到追加`）：收尾复查 proposal.md「已定裁决」段每个关键词的载体任务已打勾，未打勾即红；验证: `pnpm check`
- [ ] 8.7 apply 末尾体检：跑 `pnpm check:outdated`，按 dependency-upgrade spec「apply 末尾体检与升级预授权」消化所报 LAG 至 SUMMARY 归零；验证: `pnpm check:outdated`
