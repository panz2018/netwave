# Proposal

## Why

`code-single-source-of-truth` 与 `slim-governance-prose` 已消除最大漂移源（散文
抄代码/配置），但四类残余漂移经探针实测仍能从现有闸门下静默存活：活文档引用不存
在的 pnpm 命令、命令串内嵌不存在的脚本路径、`LL-NNN` 编号悬空（含 INDEX 与分片
不对账）、`「Requirement 名」` 引名随标题改名失效。前两个 change 删的是"复述的
文本"，本 change 补的是"引用机器事实的那半句散文没有裁判"——不补，删完的文档
照样会重新长出烂引用。

## What Changes

- 新增 `scripts/check_commands.py`：活文档中的 `pnpm <script>` 必须存在于对应
  `package.json` 的 scripts 键；命令串内任何带扩展名的本仓路径 token 必须存在
  于磁盘。pnpm 自身子命令在运行时从 `pnpm help` 输出解析（含别名），不建常量表。
- 新增 `scripts/check_ll_refs.py`：全仓任何 `LL-NNN` 引用必须在
  `openspec/specs/lessons-learned/INDEX.md` 有行；INDEX 行与 scope 分片正文条目
  双向相等；INDEX 的 scope 列必须等于该编号正文所在分片文件名。
- 两个新闸门各配 fixture 单测，接入 `pnpm check:meta`。
- `scripts/check_md.py`：链接与锚点校验扩到 `openspec/config.yaml`（复用同一份
  slug/headings 逻辑，不新建第二套）。
- `scripts/check_ci.py` 的 pnpm 两类正则收编为共用常量，供新闸门 import。
- 活文档中逐字等于他文件 spec 标题的 `「」` 引名（实测 28 处）改写为带 `#锚点`
  的 markdown 链接，由既有 BAD ANCHOR 闸门接管；不新建引名闸门。
- 清三处已知悬空 LL 引用：`scripts/check_ci.py`（LL-037）、
  `scripts/check_md.py`（LL-033）、`Plan/总体计划.md`（LL-106）——删编号留规则
  本身。
- `CONTRIBUTING.md` 闸门清单加两行命令名。
- 执行完删除 `Plan/根治文档漂移-残余缺口.md`（任务已全部承载进本 change）。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

（无——本 change 只加闸门脚本与其单测、改文档引用写法，不改任何 spec
Requirement；按 governance spec「元规则 最小规则原则」Scenario「已有门禁不再
重述」，闸门行为由脚本 docstring 与 fixture 单测定义，spec 不新开 Requirement，
故 `skip_specs: true`。）

## Impact

- 新增：`scripts/check_commands.py`、`scripts/check_ll_refs.py`、
  `scripts/tests/test_check_commands.py`、`scripts/tests/test_check_ll_refs.py`。
- 修改：`package.json`（`check:meta` 聚合）、`scripts/check_md.py`、
  `scripts/check_ci.py`（正则收编为共用常量）、`CONTRIBUTING.md`。
- 文档改写：`AGENTS.md`、`openspec/config.yaml`、
  `openspec/specs/project-governance/spec.md`、
  `openspec/specs/dependency-upgrade/spec.md`、`openspec/specs/workspace-layout/spec.md`、
  `openspec/specs/license-compliance/spec.md`、`openspec/specs/lessons-learned/*.md`、
  `Plan/*.md`。
- 闸门链：`pnpm check:meta` 新增两项；`pnpm check` 与 `pnpm test` 口径不变。
- 无产品代码、无公开 API、无数据布局改动（铁律七的 100% 覆盖义务适用于新增的
  `scripts/` 代码，由 fixture 单测满足）。

## Non-goals

- 不建 pnpm 子命令常量表，也不建任何豁免清单文件——真误伤出现再加。
- 不新开 spec Requirement，不新增常驻文档，不恢复已退役的体检/双代理仪式。
- 不改 `openspec/changes/**`（归档冻结 + 在途迁移文本，沿用死路径闸门口径）。
- 不动 lessons-learned 账本正文内容（只改其 `「」` 引名写法与 INDEX 对账）。
- 不把 AGENTS.md 的加粗规则名、Plan 小节名纳入锚点目标集（无稳定 slug）。
- 不实现"半截指针"（漏前缀的引名）的机器检测——机械匹配抓不到，交 review。

## Prior art

- `scripts/check_ci.py`——已在 CI 侧做"package.json 脚本必须被接线"的存在性校验，
  本 change 把同一判据从 CI 侧扩到文档侧，并复用其 pnpm 正则。
- `scripts/check_dead_paths.py`——"引用必须存在"的既有闸门，本 change 沿用其
  扫描域、SKIP_DIRS 常量与 archive/账本豁免口径，只补命令串形态的漏检。
- `scripts/check_md.py` 的 BAD ANCHOR 规则——已能校验 markdown 锚点，本 change
  用它接管引名归一，而非另造第二裁判。
- pnpm CLI 自带 `pnpm help` 子命令清单（含 `[alias: …]` 标注），本机可离线取用，
  故子命令集合走 CLI 而非仓库内清单。

## 专家增补

- 新闸门取 `pnpm help` 失败时按空集处理（fail-closed）：CLI 不可用会让所有 pnpm
  引用变红而非静默放行，故障当场暴露——见 `scripts/check_commands.py` docstring。
- 上线前干跑基线：INDEX 与分片实测已双向相等（各 88 条），命令引用干跑仅命中
  `pnpm -r`/`pnpm workspace` 三处内建子命令，被 CLI 清单方案消除——两闸门上线
  第一天即全绿，无需 allowlist。
- 已知盲区写进闸门 docstring 而非造假闸门：`「优先级与单一真相源」` 这类漏了
  `元规则` 前缀的半截指针，精确匹配判据抓不到（LL-121「不可门禁化不硬落闸门」）。

## 已定裁决

- `单change承载`：三任务（命令闸门、LL 对账闸门、引名归一）装本 change，不拆
  （用户原话"Q2全装"）。
- `闸门先上引名后改`：任务顺序=闸门先上线，引名改写最后做，使改写动作被已上线的
  BAD ANCHOR 当场验收（用户"修改顺序"，确认取此读法）。
- `路径token全查`：命令串内凡出现带扩展名的本仓路径 token 一律查存在，
  `python3 x.py`/`bash x.sh` 与裸反引号同权（Q4）。
- `子命令走CLI不建表`：pnpm 内建子命令清单运行时从 CLI 输出解析，仓库内不留
  清单不维护（用户原话"这么一份清单就又是漂移源……直接走cli命令，不单独另建，
  不维护"）。
- `无豁免表`：两闸门均不预配豁免文件，真误伤再加（Q5）。
- `Plan豁免计划命令`：Plan/ 豁免 pnpm scripts 存在性（允许计划中的命令），路径
  token 仍查；账本整体豁免命令域（Q12/Q3）。
- `命令域含常驻两文件`：命令闸门域=死路径同域再加 `AGENTS.md` 与
  `openspec/config.yaml`（Q11）。
- `LL全仓对账`：任何 `LL-NNN` 引用（含账本分片内互引与 `scripts/*.py`
  docstring）必须在 INDEX 有行；INDEX↔分片双向相等（Q6/Q14）。
- `scope列对账`：INDEX 行的 scope 列必须等于该编号正文所在分片文件名（Q19）。
- `Plan入LL域`：Plan/ 纳入 LL 对账域（Q18）。
- `archive排除`：两闸门排除 `openspec/changes/**`，沿用死路径闸门口径（Q20）。
- `pnpm正则收编共用`：`check_ci.py` 的 pnpm 正则提为共用常量单一来源，禁两份
  拷贝（Q3，LL-076）。
- `两闸门分文件`：`check_commands.py` 与 `check_ll_refs.py` 各自独立，不合一
  ——扫描域与豁免口径不同（Q15）。
- `闸门配单测`：两新闸门各带 fixture 单测进 `scripts/tests/`（Q7）。
- `config扩锚点校验`：`check_md.py` 的链接/锚点校验扩到 `openspec/config.yaml`
  （Q17）。
- `引名精确匹配档`：只把逐字等于他文件 spec 标题的 `「」` 改锚点链接；新闸门规则
  ="`「X」` 若逐字等于某 spec 标题则必须成链接"，半截指针交 review（Q21）。
- `锚点目标限spec标题`：锚点目标集合只含 spec 的 Requirement/Scenario 标题，
  AGENTS.md 加粗名与 Plan 小节名不做锚点（Q22）。
- `账本引名一并改`：账本分片的 `「」` 一并改写为链接，不违反账本豁免本意（Q10）。
- `不新开Requirement`：闸门行为由脚本 docstring + 单测定义，governance spec 不
  新开 Requirement，CONTRIBUTING 只加命令名（Q16）。
- 迟到追加（apply 7.1）：6.2 引名改写会动 governance spec 一行（L921 链接化），
  原验证命令 `git diff --quiet` 与裁决本意（不新增 Requirement）冲突；验证口径
  修正为"两 spec diff 中新增 `### Requirement:` 标题计数为零"，改写行不违规。
- `悬空引用顺手清`：本 change 清 `check_ci.py`/`check_md.py` docstring 与
  `Plan/总体计划.md` 的三处退役编号引用（Q14/Q18）。
