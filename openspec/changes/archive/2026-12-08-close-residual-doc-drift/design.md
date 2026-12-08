# Design

## Context

见 proposal.md「Why」。设计相关的现状事实（本 change 起草期实测）：

- `scripts/check_dead_paths.py` 已有扫描域与豁免口径：现行态文档（specs 除账本、
  全部 README、CONTRIBUTING）+ 代码注释查路径存在；Plan/ 用"曾入库才红"判据；
  账本与 `openspec/changes/**` 豁免。SKIP_DIRS 常量在
  `scripts/versions/lib/repository.py`，各闸门 import 共用。
- `scripts/check_ci.py` 已有 pnpm 命令正则 `_RE_PNPM_C`（`pnpm -C <pkg> <cmd>`）
  与 `_RE_PNPM_BARE`（`pnpm <cmd>`），在 CI 侧校验脚本接线。
- `scripts/check_md.py` 已有 slug/headings 逻辑与 BAD ANCHOR 规则，只扫 `*.md`。
- INDEX.md 与账本分片当前双向相等（各 88 条）；活文档 pnpm 引用干跑仅命中
  `pnpm -r`/`pnpm workspace` 三处内建子命令。
- `「」` 引名全仓 75 处，其中逐字等于他文件 spec 标题的 28 处；其余为散文引号、
  本文件小节名或 AGENTS.md 加粗规则名。

## Goals / Non-Goals

**Goals:**

- 两类机器引用（命令/脚本路径、LL 编号）的存在性成为机器裁决，探针可证伪。
- 引名归一后，跨文件指针全部走 BAD ANCHOR 单一裁判。
- 两闸门上线第一天全绿（基线已实测），不预配豁免。

**Non-Goals:**

- design-level：不做增量扫描/缓存——全仓 613 个 md 文件量级，全量扫即可。
- 其余见 proposal.md「Non-goals」。

## Decisions

### D1 pnpm 子命令集合运行时取自 CLI

`subprocess.run(["pnpm", "help"])` 解析 `Commands:` 段的名字与 `[alias: …]`
别名。备选：仓库内常量表——被否，清单本身成为新漂移源（用户裁决）。失败处理：
CLI 不可用/解析失败按空集处理，所有 pnpm 引用变红（fail-closed，故障当场暴露
而非静默放行）。成本：每次 `check:meta` 多一次本地 CLI 调用，无网络。

### D2 命令闸门的 token 判据

反引号 span 内匹配：`pnpm\s+(?:-C\s+(\S+)\s+)?([A-Za-z0-9:_-]+)`（正则从
`check_ci.py` 收编而来，提到 `scripts/versions/lib/repository.py` 与 SKIP_DIRS
同处共用——两闸门与 check_ci 三方 import，单一来源）。脚本名先查上文
「pnpm 子命令集合运行时取自 CLI」一节定义的子命令集合，不在其中才查 package.json
scripts 键（`-C <pkg>` 查该包，否则查根）。
同一 span 内另扫带扩展名（KNOWN_EXTS 复用 `check_dead_paths.py` 的常量，同样
收编共用）且形如本仓路径的 token 查磁盘存在。`uv run`/`cargo`/`npx` 的子命令名
不校验（外部工具无法在本仓判定），但其参数里的本仓路径 token 仍被上一条规则
捕获。

### D3 LL 对账的三条边与域

编号集合：INDEX 行、分片 `### LL-NNN` 标题、引用方（现行态文档 + Plan/ +
`scripts/*.py` docstring + AGENTS.md + config.yaml + CONTRIBUTING）。三向：
引用⊆INDEX、INDEX⊆分片、分片⊆INDEX；外加 INDEX.scope == 所在分片文件名。
archive 与 `openspec/changes/**` 排除。账本分片内互引也检（必须在 INDEX 有行）
——退役编号被账本旧文引用同样红，这正是"退役即全仓失效"。

### D4 引名归一闸门并入 check_ll_refs 还是独立

`「X」` 精确匹配 spec 标题必须成链接的规则并入 `check_ll_refs.py`：它本质仍是
"跨文件引用有效性"对账，与 LL 对账同域同豁免，分第三文件只会复制扫描域定义。
（Q15 的"分文件"裁决针对命令闸门与 LL 闸门——两者扫描域/豁免不同；引名规则与
LL 规则同域，不违背该裁决。）

### D5 check_md.py 扩 config.yaml

链接/锚点校验的文件集合加 `openspec/config.yaml`（仅链接规则；FILE LISTING 等
markdown 专属规则不适用 YAML）。slug/headings 逻辑零改动。

### D6 删除顺序

1. 正则/常量收编（`check_ci.py` 与 `check_dead_paths.py` 的共用件进
   `scripts/versions/lib/repository.py`，行为不变，单测护底）；
2. 两新闸门 + 单测落地，接入 `check:meta`（此时全仓应绿——基线已实测）；
3. `check_md.py` 扩 config.yaml；
4. 三处悬空 LL 引用清理；
5. 28 处 `「」`→锚点链接改写（BAD ANCHOR 已在线，逐文件改完即验收）；
6. CONTRIBUTING 加两行、Plan/ 承载文档删除。

顺序对账（apply 7.4 实测）：实际执行=收编(2)→命令闸门(3)→LL 对账(4)→config
扩锚点(5)→悬空清理+引名改写(6)，与 D6 一致；唯一偏差是第 2 步落地当天
`check:meta` 因已知 14 处存量发现短暂红（闸门先上引名后改的裁决预期），
第 6 步改写清零后全绿。

## Risks / Trade-offs

- [pnpm help 输出格式随版本变化] → 解析失败 fail-closed 全红，当场暴露；升级
  pnpm 属 `check:outdated` 预授权流程，红即在升级验证轮被发现。
- [散文引号「」被误判为指针] → 精确匹配整标题才红，「未验证」「golden」这类短
  词不可能等于任何 Requirement/Scenario 标题，实测零误伤。
- [半截指针（漏前缀）抓不到] → 已知盲区写进 docstring，交 Standards 轴；不造
  子串匹配假闸门（LL-121）。
- [check_ci.py 正则收编动到既有闸门] → 纯搬移不改逻辑，`test_check_ci.py` 既有
  用例护底；收编后 `pnpm check:meta` 全绿才算完成。
- [账本分片内互引纳入后，未来退役 LL 需同步改账本旧文] → 这正是裁决意图
  （退役即全仓失效），成本由三判据退役流程的映射表承担。

## Migration Plan

全量落地即生效，无数据迁移；回滚 = revert 本 change 提交（闸门脚本与文档改写
同笔可逆）。

## Open Questions

（无）

## Review 三轴记录（apply 8.4）

diff 文件 ↔ tasks.md 逐文件对账（`git diff --stat` 全 21 文件无主外文件）：

- `scripts/versions/lib/repository.py`、`check_ci.py`、`check_dead_paths.py`
  → 2.1/2.2（正则收编，行为零改动）；
- `scripts/check_commands.py` + 同名 test → 3.1–3.8；
- `scripts/check_ll_refs.py` + 同名 test → 4.1–4.6；
- `scripts/check_md.py` + `test_check_md.py` → 5.1/6.1（docstring 清 LL-033）；
- `package.json`（check:meta 接线）、`pyproject.toml`（coverage source）→ 4.2/7.3；
- `AGENTS.md`、`openspec/config.yaml`、`lessons-learned/workflow.md`、
  `project-governance/spec.md`、`scripts/versions/README.md` → 6.2（引名→锚点链接）；
- `CONTRIBUTING.md` → 7.2（两行命令名）；
- `Plan/根治文档漂移-残余缺口.md`（删除）→ 7.5；
- change 四件套自身 → 1.1/7.4/8.5。

Spec 轴：无 spec Requirement 新增（7.1 实测计数 0）；Standards 轴：闸门判据只由
docstring+单测定义，注释无历史考古、无 LL 编号指针；命名沿用 check_* 前缀与
既有动词风格。Standards 轴已知盲区申报：半截引名指针（漏前缀）不抓，已写进
`check_ll_refs.py` docstring，交人工 review。
