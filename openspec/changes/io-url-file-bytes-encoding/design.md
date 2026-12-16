# Design

## Context

动机见 proposal.md - Why。当前状态（已核实）：

- core `from_url` → 私有 `fetch_text`（`resp.text()`）→ `from_text`；
  `from_file` → `std::fs::read` → `from_bytes(&bytes, None, Some(path), None)`
  ——参数写死，猜测链已通但参数不可继承。
- browser glue `fromUrl` 臂 → 私有 `fetch_text`（`resp.text()` +
  `as_string()`，非 UTF-8 报 `"non-utf8 body"`）→ `from_text`。
- 解码猜测链唯一实现在 core `decode_bytes`（UTF-8 严格 → latin-1 兜底，
  BOM 只属 UTF-8 路径）；`from_bytes` 是其公开入口。
- browser 覆盖率链：`drive_fetch_reject_arm`（`coverage` feature 下）单独
  poll `fetch_text` 打"无 fetch-capable scope"臂；`installFetchStub` 四模式
  （`textthrow`/`reject`/`nonstring`/`invalid`）经 worker 消息安装，打
  `text()` 各错误臂。

## Goals / Non-Goals

**Goals:**

- URL/文件两边界与 `from_bytes` 同一解码契约、同一参数形状
  （`(源, nports?, encoding?)`）。
- HTTP 响应头 charset 退出解码链（红测试钉死）。
- browser 覆盖率分母在 `"non-utf8 body"` 分支退役后仍 100%（铁律七）。

**Non-Goals:**

- 不改 `from_bytes`/`decode_bytes` 本体；不动 oracle 答卷；不做 spec 正文
  （proposal 已定裁决 `skip_specs`）。

## Decisions

1. **`fetch_text` → `fetch_bytes` 保留私有，不合并进 `from_url`**。
   备选=合并：`from_url` 内联 reqwest/fetch。否决——browser 侧覆盖率链依赖
   `fetch_text` 是独立可 poll 的 future（`drive_fetch_reject_arm` 单 poll 打
   同步错误臂）；合并后该臂必须真发 fetch 才可达，覆盖率链断。core 侧同理：
   4 个纯 HTTP 错误测试（连接拒绝/截断 body/404/无文件名）依赖传输层独立。
2. **传输层返回 `Vec<u8>`，解码归 `from_bytes`**。core 用 `resp.bytes()`、
   browser 用 `resp.arrayBuffer()` → `js_sys::Uint8Array::to_vec`。
   `from_url` 组装 = `fetch_bytes` + `url_filename` + `from_bytes`
   （bytes、nports、path、encoding 四参）。响应头 charset 天然不再被读取
   （`text()` 才读它）。
3. **参数继承 `(nports?, encoding?)`，不加 `path`**。bytes 由响应体产生、
   path 由 URL 推得，均内部；`nports` 是文件名推不出时唯一兜底口（现有
   trailing-slash 测试的报错文案自己就在引导它），`encoding` 是显式解码指令。
   `from_url` 加 `path` 覆盖 name 来源被否——URL 即身份，覆盖语义可疑。
4. **browser `fromFile(file, nports?, encoding?)` 透传 `fromBytes` 臂**：
   壳读 `file.arrayBuffer()` 后把四参原样传给既有 `fromBytes` arm，glue 零
   新增逻辑（铁律十一薄壳）。
5. **桩模式改造**：`installFetchStub` 删 `nonstring`（其靶分支
   `"non-utf8 body"` 随 bytes 化整体删除）；`textthrow`/`reject` 改打
   `arrayBuffer()` 的同步 Err 臂与 await reject 臂；`invalid` 不变（靶是
   `from_bytes` 解析失败臂）。`drive_fetch_reject_arm` 改名
   `drive_fetch_bytes_reject_arm`，`lib.rs` 调用点同步。

## Risks / Trade-offs

- [browser 覆盖率分母变化：删一分支、两臂换靶] → tasks 里先改桩再删分支，
  `pnpm test:browser` 的 v8 100% 地板当场暴露缺臂。
- [reqwest `bytes()` 后错误语义微变：截断 body 的报错点从 `text()` 移到
  `bytes()`] → 现有 `from_url_truncated_body` 测试预期不变（仍 `fetch failed`
  类消息），红测试先行确认。
- [latin-1 猜测链对"恰为合法 UTF-8 的 latin-1 文件"仍按 UTF-8 解] → 与
  `from_bytes` 既有契约一致（猜测链固有语义），显式 `encoding` 是唯一指令口，
  不另设规则。

## Migration Plan

四端签名同步改，无兼容别名（铁律十二）；生成物（`.pyi`/`typescript/dist`）
构建即刷新。回滚 = revert 单 commit（无数据布局、无持久化格式变化）。
