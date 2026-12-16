# Proposal

## Why

`from_url` 现走 `resp.text()`（core reqwest / browser fetch 同病）：按响应头
charset 解码、无 charset 默认 UTF-8，有损且不可逆，latin-1 字节流永远到不了
`from_bytes` 已定的 UTF-8→latin-1 猜测链——同一份文件经 URL 取回可能报错、经
文件读入却成功，解码契约在 URL 边界断裂。`from_file` 虽已走 `from_bytes`，但
签名写死 `(bytes, None, path, None)`，与 `from_url` 一样无法继承 `from_bytes`
的 `nports`/`encoding` 参数。本 change 把 URL/文件两个边界动词统一到
`from_bytes` 的解码契约与参数形状上。

## What Changes

- core `from_url(url)` → `from_url(url, nports?, encoding?)`：取
  `resp.bytes()` → 复用 `from_bytes` 猜测链；私有 `fetch_text` 改名
  `fetch_bytes` 返回 `Vec<u8>`（纯传输层，不退役）。
- core `from_file(path)` → `from_file(path, nports?, encoding?)`：透传
  `from_bytes`。
- python/node 绑定签名同步透传（零胶水）。
- browser：glue `fetch_text` → `fetch_bytes`（`resp.arrayBuffer()` →
  `Vec<u8>` → `from_bytes`）；`fromUrl`/`fromFile` 壳签名加两参；删除
  `"non-utf8 body"` 分支（bytes 化后无此失败模式）与 `installFetchStub` 的
  `nonstring` 桩模式；`drive_fetch_reject_arm` 随改名。
- HTTP 响应头 charset 彻底不参与解码：解码权威只有显式 `encoding`（指令）或
  猜测链（缺省），与文件/字节边界逐字同一契约。
- `Plan/测试规划.md`：`from_url` 缺口节与下期清单对应延后项删除。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

（无——本 change 设 `skip_specs: true`：解码契约与参数形状按已定裁决
`skip_specs` 不进 spec 正文，由代码 + doc 注释 + 红测试承载；全仓现役 spec
无承载该契约的 Requirement，见已定裁决。）

## Impact

- **代码**：`core/src/touchstone.rs`、`browser/src/touchstone_glue.rs`、
  `browser/src/index.browser.ts`、`python/src/lib.rs`、`node/src/lib.rs`。
- **测试**：`core/tests/touchstone_url.rs`（latin-1 裸字节 fixture，httpmock
  `Then::body` 收 `AsRef<[u8]>`）、`python/tests/`、`node/test/`、
  `browser/test/`（`coverage-dump.ts` 桩、e2e fromUrl 用例）。
- **生成物**：`.pyi`/`typescript/dist/*` 自动重生成，不手改。
- **闸门**：`check_verbs.py` 只比动词名集合，签名变化不触发，不改。
- **受影响铁律**：铁律二（red 先于 green）、铁律七（`"non-utf8 body"` 分支
  退役改变 browser 覆盖率分母）、铁律十一（绑定薄壳——python/node 仅透传）、
  铁律十二（`fetch_text`→`fetch_bytes` 私有改名不留旧名，`旧名清零` 闸门自判卷）。

## Non-goals

- 不改 `from_bytes`/`to_bytes`/`to_file` 的签名与行为。
- 不给 `from_url` 加 `path`/name 覆盖口——name 恒从 URL 推。
- 不动 oracle 答卷布局与 cross-binding dump（现走文件，不经 URL）。
- 不做 proptest 随机字节、`comments.txt` 答卷字段、`hfss_19.2.s10p` 冒烟
  （各归各批，见《测试规划》下期清单其余条目）。
- 不新增 spec Requirement（已定裁决 `skip_specs`）。

## Prior art

- reqwest `Response::bytes()` vs `Response::text()`：官方文档明确 `text()`
  按 `Content-Type` charset 解码、缺省 UTF-8（有损），`bytes()` 原样交付
  （`https://docs.rs/reqwest/latest/reqwest/struct.Response.html`）。
- fetch `Response::arrayBuffer()` vs `Response::text()`：MDN 同构语义，
  `arrayBuffer()` 不经任何解码（`https://developer.mozilla.org/en-US/docs/Web/API/Response/arrayBuffer`）。
- 本仓 `from_file`（`core/src/touchstone.rs`）已是目标形态：`std::fs::read`
  → `from_bytes` 猜测链——本 change 把 URL 边界拉齐到既有文件边界，非新发明。

## 专家增补

- latin-1 红测试 MUST 同时带 `Content-Type: text/plain; charset=utf-8` 响应头
  发裸 latin-1 字节——钉死"`charset` 头不参与解码"裁决，防将来有人"聪明地"
  把响应头接回解码链。
- `from_url` 显式 `nports` 与 URL 文件名推断冲突时以显式为准（照抄
  `from_bytes` 既有优先级语义，不另定规则），红测试钉一例。
- browser 覆盖率链：`fetch_bytes` 的 `arrayBuffer()` 两个错误臂（同步 Err 与
  await reject）都要有桩打点，否则 100% 分母（铁律七）当场缺臂。

## 已定裁决

- `from_url`：改取 bytes 走 `from_bytes` 猜测链，签名 `(url, nports?, encoding?)`；name 恒从 URL 推，不加 path 覆盖口。
- `from_file`：同病同治，签名 `(path, nports?, encoding?)` 透传 `from_bytes`；browser `fromFile(file, nports?, encoding?)` 透传 `fromBytes` 臂。
- `nports`：可选参数继承，显式优先于文件名推断（照抄 `from_bytes` 语义）。
- `encoding`：可选参数继承，白名单/别名/缺省猜测语义与 `from_bytes` 完全一致，不另定。
- `charset`：HTTP 响应头 charset 彻底不参与解码；解码权威 = 显式 `encoding` 或猜测链。
- `fetch_bytes`：`fetch_text` 改名，返回 `Vec<u8>`，保持私有传输层，不退役不合并（browser 覆盖率链依赖其独立可 poll）。
- `nonstring`：`installFetchStub` 该桩模式与 glue `"non-utf8 body"` 分支一并退役；`textthrow`/`reject` 两模式改打 `arrayBuffer()`。
- `trailing-slash`：现有测试拆两条——不传 `nports` 仍报错、显式传成功解析。
- `skip_specs`：不新开 spec Requirement（全仓无承载该契约的现役 Requirement），决策记本节，契约由红测试锁死。
