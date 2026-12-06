# Proposal

## Why

spec 与文档已膨胀到无法承担支撑工作：`openspec/specs/` 共 6395 行（宪法
`project-governance` 单份 1301 行 / 41 条 Requirement），门禁脚本 3711 行，近三周
约 60 个 commit 绝大多数是文档/门禁维护而非产品代码。根因是"同一事实存在两份"——
代码/配置一份、散文抄一份，散文必随代码漂移（账本 LL-121 已自证"散文抄机器清单
必漂移、不可门禁化"）。只要散文复述代码，就永远在补漏洞。本 change 确立**代码/
配置/测试为唯一真相源**，删除全部对代码的复述，从源头消灭漂移面。

## What Changes

- **BREAKING** 确立元规则：代码/配置/测试是唯一真相源，任何文档 MUST NOT 复述其
  内容（清单、签名、布局、参数、文件位置），指针亦禁；查事实直接读代码。
- **BREAKING** 删除 8 份能力 spec（frequency-unit、frequency-class、touchstone-core、
  api-contract、zero-copy-roundtrip、memory-lifecycle、ci-matrix、oracle-harness）——
  其 Scenario 全由现有测试/CI 闸门承载。
- **BREAKING** 删除 `openspec/specs/health-check/spec.md` 与 `openspec/specs/README.md`
  路由表；停用两态体检、worker/reviewer 双代理、两条三态时效 guidance。
- `project-governance` spec：删除复述代码/配置事实的 Requirement，保留纯决策规则；
  「元规则 任务完成须独立核验」改写为一行机械裁判（打勾任务带可复跑 `验证:` 命令）。
- `dependency-upgrade`/`workspace-layout`/`license-compliance` spec：删除版本/结构/
  许可事实复述，保留决策规则。
- 全部 README 与 `CONTRIBUTING.md`：删除文件列表、`## Layout` 结构段、指向被删 spec
  的链接；只留一行简介 + 可执行命令。
- `AGENTS.md`：新增三行元规则；入口段收缩为指向 governance + lessons-learned 两条。
- 门禁脚本：`check_md.py` 新增 README 文件列表禁令、删 SPECS ROUTER 规则；
  `check_tasks.py` 摘除 findings 判卷保留机械裁判；`check_comments.py` 废除 CJK 的
  spec 引用豁免；删 `check_archive_findings.py`、`.github/agents/{worker,reviewer}.agent.md`。
- `scripts/versions/*.py` 中文注释译成英文（失去 CJK 豁免后必须英文化）。

## Capabilities

### New Capabilities

无。本次确立的"代码唯一真相源"元规则属宪法级决策，折入既有 `project-governance`
（ADDED Requirement），不新开 spec——新开 spec 与"减文本"目标自相矛盾。

### Modified Capabilities

- `project-governance`: ① ADDED「元规则 代码为唯一真相源」（文档禁复述代码/配置内容，
  指针亦禁，命令与路径豁免）；② ADDED「元规则 打勾须机器证据」（打勾任务带可复跑
  `验证:` 命令，由 `scripts/check_tasks.py` 强制）；③ REMOVED「元规则 任务完成须
  独立核验」（双代理 + findings 退役）；④ REMOVED「元规则 spec 路由单入口」（路由表
  删除）。铁律段对代码/配置事实的复述描述（布局字节、容差机制细节、API 命名映射、
  覆盖率口径）在 apply 期直接编辑主 spec 裁剪、保留其中的决策规则，属描述裁剪不新增
  delta 条目（见 design.md）。

## Impact

- 文档：`openspec/specs/`（删 9 份、瘦身 4 份）、全部 README、`CONTRIBUTING.md`、
  `AGENTS.md`、`openspec/config.yaml`、`Plan/`（删 2 篇、清悬空链接 3 篇）、
  `lessons-learned`（仅清指向被删 spec 的引用句）。
- 脚本/闸门：`scripts/check_md.py`、`check_tasks.py`、`check_comments.py`、
  `scripts/tests/test_check_tasks.py`、删 `scripts/check_archive_findings.py`。
- 钩子/代理：`.githooks/pre-commit`（删 archive findings 行）、删 `.github/agents/*.md`。
- 保留不动：`check_vocab*`/`check_verbs`/`check_ci`/`check_license`/`coverage_gate`/
  `bench_gate`（实测不读 markdown）；`check:outdated` 升级；三轴 review；账本正文。
- 波及铁律：governance「元规则 优先级与单一真相源」「元规则 任务完成须独立核验」。

## Non-goals

- 不动 lessons-learned 账本正文条目与 `INDEX.md` 的"动手前必扫"机制（仅清指向被删
  spec 的跨文件引用句）。
- 不删 `check:outdated` 升级体检与预授权（用户明确保留，成本可接受）。
- 不删三轴 review（apply 收尾的 AI 粗筛，便宜且与散文维护无关）。
- 不做路线图/Plan 任务正文瘦身（仅清悬空链接），不改任何产品代码逻辑。
- 不补写"spec 删除后失去兜底"的测试——代码没测的行为本就不算契约。

## Prior art

- 仓库内 `openspec/specs/lessons-learned/docs.md` LL-121「散文抄机器拥有的清单必漂移，
  只留指针不抄枚举」——本 change 是其彻底化（连指针也禁）。
- 仓库内 `openspec/specs/lessons-learned/workflow.md` LL-076「同一知识两份清单必漂移」。
- 无外部现成方案：本机制是把既有"单一真相源"原则推到"删除一切复述"的极端，属仓库
  自有治理演进。

## 专家增补

- 起草 tasks.md 前先跑全仓引用普查（grep `openspec/specs` 于全部 md/py/rs/ts），
  把命中清单作为验收产物，避免 `scripts/check_dead_paths.py` 反复报红。
- 点名 `scripts/tests/test_check_tasks.py::test_dimension_constants_match_health_check_spec`
  为专门任务行——它直读 `openspec/specs/health-check/spec.md`，是删除后最硬的 pytest 红点。
- README 新闸门 MUST 同时禁 bullet 文件列表与 `## Layout` 式结构标题（`core/README.md`
  现用 `## Layout`），否则换个表格/标题即绕过闸门。

## 已定裁决

- `唯一真相源`：代码/配置/测试为唯一真相源，文档禁复述其内容，指针亦禁（Q6+Q12）。
- `命令路径豁免`：执行所需的命令与路径不算复述，描述性列举文件位置/职责/清单/签名算复述（Q12）。
- `直接删不补测`：无测试兜底的契约直接删，不逐条补测试（Q1）。
- `配置CI复述一并删`：抄 ci.yml/manifest.json/目录结构的 spec 与抄代码同病，一并删（Q7）。
- `governance按可验证切`：Requirement 内容能被测试/配置当场验证=复述删，不能=决策留（Q2+Q8）。
- `教学式只删复述`：教学式 docs 元规则只删复述代码部分，本体去留下轮，冲突留痕（Q9）。
- `CONTRIBUTING纳入`：删目录 layout 等复述段，留命令速查（Q11）。
- `router删除`：删 specs/README.md 路由表 + check_md.py SPECS ROUTER 规则，入口只留 AGENTS.md（Q10+Q24）。
- `账本引用破例清`：账本正文一字不动，仅删/改指向被删 spec 的跨文件引用句（Q33）。
- `Plan活文档清链接`：总体计划/测试规划/功能覆盖规划保留，仅删指向被删 spec 的链接（Q32）。
- `禁三仪式`：本 change 一并停用 worker/reviewer 双代理与两态体检（Q13+Q17）。
- `三轴保留`：保留 apply 收尾三轴 review（Q14）。
- `仪式门禁同步删`：删 check_archive_findings.py、check_proposal.py 对应锚点判定（Q15）。
- `本change按新机制跑`：禁用任务排最前，后续只跑 check/test+三轴，仪式写合法跳过打勾行（Q16）。
- `DIMENSIONS删`：删 check_tasks.py 的 DIMENSIONS/APPLY_DIMENSIONS 常量与读 spec 的测试（Q20）。
- `check_tasks留机械裁判`：保留"打勾任务验证命令实跑 exit 0"+孤儿文件检查，删 findings 判卷（Q21）。
- `独立核验改一行`：governance 该元规则改写为单行机械裁判，删双代理/findings/轮次细则（Q22）。
- `CJK豁免废除`：删 check_comments.py 引用 spec 标题的 CJK 豁免，versions 中文注释译英（Q23）。
- `README列表落闸门`：check_md.py 新规则禁代码块外文件列表与 Layout 标题，豁免 Plan/archive（Q5+Q18+Q26）。
- `health-check删`：git rm health-check spec（机制已停，定义即死条款）（Q27）。
- `常驻文档同步改`：AGENTS.md/CONTRIBUTING.md 指向被删对象/已停仪式的句子改到一致（Q28）。
- `根治文档删`：git rm 两篇《根治虚假完成声明》Plan（对象已退役）（Q29）。
- `agent定义删`：git rm worker.agent.md/reviewer.agent.md（Q30）。
- `三态时效删`：删 config.yaml apply/archive 两条三态时效 guidance + check_proposal 锚点判定（Q31）。
- `change命名`：code-single-source-of-truth，走一次 OpenSpec change（Q4+Q19）。
- `闸门收窄列表判据`：FILE LISTING 只拦"反引号路径开头的列表项"与 Layout 标题；散文中部提路径的列表行（规则/复发检测句）与 lessons-learned 账本整体豁免——账本条目点名文件是设计（apply 中发现原正则误伤 79 行账本/规则句）。
- `archive冻结链接不检`：check_md.py 不再解析 archive 内文档的相对链接——archive 是冻结历史，其链接的活文件日后删除不得回溯打红（apply 中发现 archive proposal 链向被删 spec 即红且不可修）。
- `教学式mypy_pyright失实`：教学式元规则原写"Python 全量 type hints 过 mypy/pyright"，经 grep 全仓 CI/配置证实工具链无 mypy/pyright（失实复述），删工具名只留"完整静态类型标注"决策规则；教学式元规则本体去留下轮。
