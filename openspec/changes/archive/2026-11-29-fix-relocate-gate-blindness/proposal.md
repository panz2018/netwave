# Proposal

## Why

`引用归位`/`旧名清零` 两条收尾锚点及其门禁 `scripts/check_proposal.py` 把 diff 基线
写死成 `git diff --name-status HEAD`（只比工作区与最近一次提交）。apply 期一旦
commit，工作区变干净，该命令报空——本 change 已提交的改名/删除全部漏检，门禁
"看不见却显示通过"。实测：当前工作区干净时 `git diff --name-status HEAD` 报 0 行，
而 `git diff -M --name-status <本 change 首提交父>` 报 25 文件。规则正文自认此坑
（`openspec/config.yaml` 写「commit 后 git diff HEAD 变空，门禁无从核对」），但
apply 期实际多次 commit，跑到收尾时 HEAD 已含已提交改动，门禁失效。

## What Changes

- `scripts/check_proposal.py`：新增 `_change_baseline()` 推导基线 = 本 change 首提交
  的前一个 commit；`renamed_or_deleted_files()`、`_diff_name_status()`、`_git_show()`
  三处硬编码 `HEAD` 全部改用该基线；三处 diff 调用统一显式加 `-M`。
- `scripts/check_proposal.py`：删除「不适用」自报出口——先算机器清单，清单非空却
  申报「不适用」即红；`NOT_APPLICABLE` 判定整体移除（`引用归位`/`旧名清零` 两条同治）。
- `scripts/check_proposal.py`：基线推不出时回退 HEAD 且向 stderr 出声（不静默）。
- `openspec/config.yaml`：两条 apply-guidance 正文基线口径改述；删除「记不适用」措辞；
  废弃 `R/D` 黑话——首现完整写「改名/移动/删除的文件」，后文统一称「该清单」。
- `openspec/specs/project-governance/spec.md`：「元规则 文档引用有效性机器闸门」补基线
  口径句与两条 Scenario（已提交的改名/删除必须可见；清单非空却申报不适用即红）。
- `openspec/specs/lessons-learned/workflow.md`：第 382 行同步改述去 `R/D`/HEAD 旧口径；
  新增 LL-117 记本根因，`INDEX.md` 补一行。
- **BREAKING**（仅门禁判卷口径，无产品代码/公开 API 变更）：收尾任务不再接受「不适用」
  出口，清单非空必须列全。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `project-governance`: 「元规则 文档引用有效性机器闸门」apply 层的 diff 基线从「工作区
  vs HEAD」改为「工作区 vs 本 change 首提交父」，并规定清单非空时申报不适用即红。

## Impact

- 脚本/闸门：`scripts/check_proposal.py`（新增 `_change_baseline()`、三处基线化、删
  `NOT_APPLICABLE`、stderr 出声）。
- 配置：`openspec/config.yaml`（两条 apply-guidance 措辞与基线口径）。
- 文档波及：`openspec/specs/project-governance/spec.md`、
  `openspec/specs/lessons-learned/workflow.md`（382 行 + LL-117）、
  `openspec/specs/lessons-learned/INDEX.md`。
- 测试：`scripts/tests/test_check_proposal.py`（基线推导、回退出声、清单非空报不适用
  三类新测试；沿用假 subprocess 桩，遵守 LL-116 不依赖工作树残留）。
- `Plan/引用归位基线修复.md`：结论吸收后整文件删除（apply 收尾）。
- 受影响铁律：无产品代码铁律；属 governance spec 元规则（机器闸门）。

## Non-goals

- 不改 CI：`actions/checkout` 浅克隆取不到历史时回退 HEAD 属预期，CI 不加
  `fetch-depth: 0`（收尾检查本就是 apply 期本地动作，CI 上保持无清单即放行）。
- 不写 design.md：全部取舍已落本 proposal 的「已定裁决」段，另开一件是重复。
- 不做两 change 提交交错的防护：基线锁本 change 起点，交错时多报路径属误红非漏检，
  可接受，写进注释当已知局限。
- 不改函数名 `renamed_or_deleted_files()`/`_retired_paths()`：已是完整英文单词无黑话，
  改名会连带改测试 monkeypatch 目标，属不必要扩散。
- 不合并 `旧名清零`/`引用归位` 两条闸门：两者共享同一份 diff 输入但各抓一种漏（旧名
  残留 vs 搬动文件的位置/职责散文变陈旧），合并会丢覆盖。措辞相似属表面，保持独立。

## Prior art

- 同仓既有基线推导思路：`scripts/check_dead_paths.py` 用 `git log --diff-filter=A`
  取历史全集做集合查询（见 `openspec/changes/archive/2026-11-28-gate-dead-path-references/`），
  本 change 的 `_change_baseline()` 复用同一"用 git 历史而非工作区状态"的方向。
- `git log --reverse -- <pathspec>` 取目录首次提交是 git 标准用法，无现成仓内封装。

## 专家增补

- `scripts/tests/test_check_proposal.py` 的 `test_anchors_mirrored_in_config_yaml`
  绊线（LL-113）：删「不适用」出口只改 guidance 正文措辞，MUST NOT 动 `（锚点 X）`
  标记本身，否则绊线测试红。
- `pyproject.toml` 的 `[tool.coverage.run] source` 已含 `check_proposal.py`，新函数
  `_change_baseline()` 的每条分支（正常/空输出回退/报错回退）MUST 被测试执行到，
  否则破 `fail_under = 100` 地板。

## 已定裁决

- `基线口径`：diff 基线 = 本 change 首提交父，用
  `git log --format=%H --reverse -- openspec/changes/<name>/* | head -1` 取首行加 `^`；
  不用 merge-base（本仓无 main，单长分支下会跨 change 混入别人的改名/删除）。
- `无提交回退`：change 目录尚无任何提交（纯起草期）时基线回退 HEAD。
- `显式-M`：三处 diff 调用统一显式加 `-M`，防他人机器 `diff.renames=false`。
- `manifest差集同修`：`_git_show()` 的 `HEAD:` 一并改基线（同一 bug 第三处实现）。
- `删除不适用出口`：先算机器清单，清单非空却申报「不适用」即红；`NOT_APPLICABLE`
  整体移除，`引用归位`/`旧名清零` 两条同治。
- `回退须出声`：基线推不出时回退 HEAD 且向 stderr 打一行提示，不静默。
- `CI浅克隆边界`：CI 浅克隆取不到历史 → 回退 HEAD 属预期，注释写明边界，CI 不加
  `fetch-depth`。
- `交错为局限`：两 change 提交交错时基线 diff 会混入对方改名/删除，当已知局限写注释，
  不加防护。
- `归档失配接受`：归档后 pathspec 失配（目录移入 archive）→ 接受，靠 stderr 提示，
  pathspec 不匹配 archive 路径。
- `清单措辞`：废弃 `R/D` 黑话，首现完整写「改名/移动/删除的文件」，后文统一称「该清单」。
- `账本同步`：`openspec/specs/lessons-learned/workflow.md` 第 382 行同步改述为新口径。
- `新增LL117`：账本新增 LL-117（workflow 分片 + INDEX 一行）记本根因。
- `单测假桩`：单测沿用现有假 subprocess 桩（`_Run`），不建真 git fixture；遵守 LL-116
  每行测试 `tmp_path` 自建输入。
- `英文只改散文`：英文侧只改注释/报错/docstring 散文（写 renamed/moved/deleted），
  函数名不动。
- `spec改既有requirement`：spec delta 改既有「元规则 文档引用有效性机器闸门」，
  补基线口径句 + 两条 Scenario，不新开 requirement。
- `change命名`：本 change 名 `fix-relocate-gate-blindness`（覆盖基线失明与不适用后门两种失明）。
- `跳过归档体检`：本 change 跳过 health-check spec archive 态体检（归档后全项目存量扫描），
  apply 态体检（任务 5.6）照常执行不受影响。
- `消歧受众`：`旧名清零`/`引用归位` 两段措辞相似的消歧，针对的是 agent apply 期执行串台
  （把列路径当成清旧名），非人读重复——config.yaml 受众本就是 AI。
- `清单专名化`：`引用归位` 段的清单命名「搬动文件清单」（改名/移动/删除的文件路径），
  `旧名清零` 段沿用既有「退役清单」；两段各加一句交叉指针点明分工，governance spec
  拆开两条共用的「退役清单」一词。锚点标记 `（锚点 X）` 不动。
