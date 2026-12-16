# Tasks

## 1. core：fetch_bytes 与参数继承（先 red 后 green）

- [x] 1.1 red：`core/tests/touchstone_url.rs` 加失败测试——`from_url` 新签名 `(url, nports?, encoding?)`：裸 latin-1 字节 body（含 `0xB5`）带 `charset` 为 `utf-8` 的响应头经缺省 `encoding` 猜测链解析成功且 `comments` 含 µ（钉死 `charset` 头不参与解码）；显式 `encoding` 为 `"ISO-8859-1"` 成功、显式 `"UTF-8"` 喂 latin-1 报 `EncodingDecode` 不兜底；显式 `nports` 优先于文件名推断；`trailing-slash` 用例拆两条（不传 `nports` 报错、显式传成功解析） 验证: `cargo test -p netwave from_url`
- [x] 1.2 green：core `fetch_text` 改名 `fetch_bytes`（`resp.bytes()` → `Vec<u8>`，保持私有），`from_url` 组装 `fetch_bytes` + `url_filename` + `from_bytes(bytes, nports, path, encoding)`；重写 `from_url`/`fetch_bytes` doc 注释为当前契约（不带 LL/spec 指针） 验证: `cargo test -p netwave from_url`
- [x] 1.3 red：`core/tests/` 加 `from_file` 失败测试——新签名 `(path, nports?, encoding?)`：显式 `encoding` 为 `"UTF-8"` 喂 latin-1 文件报错、缺省猜测成功、显式 `nports` 生效 验证: `cargo test -p netwave from_file`
- [x] 1.4 green：core `from_file` 加 `nports`/`encoding` 透传 `from_bytes` 验证: `cargo test -p netwave from_file`
- [x] 1.5 core 旧名清零：`fetch_text` 在 `core/src`、`core/tests` 中消失（grep 无残留） 验证: `pnpm check`

## 2. python 绑定

- [x] 2.1 red→green：python `from_url`/`from_file` 失败测试（latin-1 URL 经缺省猜测成功、`encoding`/`nports` 透传、显式 `"UTF-8"` 喂 latin-1 报错），看到 red 后签名同步透传 core（`block_on` 保持），`_netwave.pyi` 由构建重生成不手改 验证: `pnpm test:py`

## 3. node 绑定

- [x] 3.1 red→green：node `fromUrl`/`fromFile` 失败测试（同 python 断言集），看到 red 后签名同步透传 core（AsyncTask 保持），生成物 `.d.mts`/`.d.cts` 构建重生成不手改 验证: `pnpm test:node`

## 4. browser 绑定与覆盖率链

- [x] 4.1 red：browser `fromUrl`/`fromFile` 失败测试（latin-1 fixture 经缺省猜测成功、`encoding`/`nports` 透传、`fromFile(file, nports?, encoding?)` 签名） 验证: `pnpm test:browser`
- [x] 4.2 green：glue `fetch_text` 改名 `fetch_bytes`（`resp.arrayBuffer()` → `Vec<u8>` → `from_bytes`），`fromUrl` 臂解析 `nports`/`encoding` 后调 `from_bytes`；删除 `"non-utf8 body"` 分支；`drive_fetch_reject_arm` 改名 `drive_fetch_bytes_reject_arm`（`lib.rs` 调用点同步） 验证: `pnpm test:browser`
- [x] 4.3 桩改造：`installFetchStub` 删 `nonstring` 模式（其靶分支已退役），`textthrow`/`reject` 两模式改打 `arrayBuffer()` 的同步 Err 臂与 await reject 臂，`invalid` 不变；壳 `fromUrl`/`fromFile` 签名加两参（`fromFile` 透传 `fromBytes` 臂） 验证: `pnpm test:browser`
- [x] 4.4 browser 旧名清零：`fetch_text`、`nonstring`、`"non-utf8 body"` 在 `browser/src`、`browser/test` 中消失 验证: `pnpm check`

## 5. 跨绑定对拍

- [x] 5.1 cross-binding 对拍：`pnpm test:cross` 全绿；四端 `from_url`/`from_file` 对同一 latin-1 字节序列行为一致（各端测试断言同一 fixture：缺省猜测成功、显式指令同果） 验证: `pnpm test:cross`

## 6. spec 与文档同步

- [x] 6.1 `skip_specs` 核对：`.openspec.yaml` 已设 `skip_specs: true`，`openspec validate io-url-file-bytes-encoding --strict` 通过（本 change 零 spec delta，契约由红测试锁死） 验证: `openspec validate io-url-file-bytes-encoding --strict`
- [x] 6.2 `Plan/测试规划.md`：「`from_url` 现状与缺口」节与下期任务清单 I/O 延后项中的对应条目删除（结论已在本 change 工件），其余延后项保留 验证: `pnpm check:md`

## 7. 收尾闸门

- [x] 7.1 Plan/ 同步（apply guidance 锚点 `Plan/`）：本 change 完成的任务/定案结论在 Plan/ 的对应章节当场删除，未完成任务行保留或迁入待办段，删后跑 check:md 验证: `pnpm check:md`
- [x] 7.2 全量测试（apply guidance：review 之前 `pnpm test` 全绿）：四端 + 跨端对拍全过，先于 review 排除实现断裂 验证: `pnpm test`
- [x] 7.3 旧名清零（apply guidance 锚点 `旧名清零`）：改名/删除的符号（`fetch_text`、`nonstring` 桩模式、`"non-utf8 body"` 分支）退役残留由门禁从 diff 机器推导自判卷 验证: `pnpm check`
- [x] 7.4 引用归位（apply guidance 锚点 `引用归位`）：对每个改名/删除条目 grep 全仓 spec 与文档描述其位置/职责的散文，逐条确认已随改动更新（死引用即改） 验证: `pnpm check`
- [x] 7.5 三轴 review（apply guidance 锚点 `三轴`）：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，diff 文件集逐文件对上 tasks.md，硬伤清零才准入 check:outdated 验证: `pnpm check`
- [x] 7.6 迟到追加（apply guidance 锚点 `迟到追加`）：收尾复查 proposal.md「已定裁决」段每个关键词的载体任务已打勾，apply 中途新拍板已追加并补任务行 验证: `python3 scripts/check_proposal.py`
- [x] 7.7 跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化所报 LAG 至 SUMMARY 归零，复跑至退出码 0 验证: `pnpm check:outdated`
