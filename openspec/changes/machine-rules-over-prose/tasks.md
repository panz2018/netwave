# Tasks

## 1. 前提实测与承载确认

- [x] 1.1 `单change承载`：确认本 change 四件套齐备、为唯一承载治理文字机器化的在途 change，`## 机器化判定` 段已随 proposal 就位（本 change 无 ADDED Requirement、无新增账本条目，段值为"无"） 验证: `timeout 60 openspec validate machine-rules-over-prose`
- [x] 1.2 跑全量闸门确认现行基线绿（本 change 不得制造新红） 验证: `pnpm check`
- [x] 1.3 实测五个受管文件当前行数与全仓注释比例，记录进 design.md「删除与闸门同笔提交」段作对账基线 验证: `wc -l openspec/specs/project-governance/spec.md AGENTS.md openspec/config.yaml CONTRIBUTING.md`

## 2. 只降不增上限闸门（TDD：先红后绿）

- [x] 2.1 `只降不增上限管五文件与注释比例`：先写 `scripts/tests/test_check_doc_budget.py` fixture 用例（受管文件行数增→红、减→绿、持平→绿、`Plan/` 与能力 spec 不在域→绿），实现未存在故必失败 验证: `pnpm check:py`
- [x] 2.2 `一律报错不警告`：实现 `scripts/check_doc_budget.py` 的绝对行数检查——工作树对比 `git show HEAD:<file>`，当前行数高于 HEAD 即 exit 1；docstring 写明归纳等价论证与干净检出恒绿行为 验证: `python3 scripts/check_doc_budget.py`
- [x] 2.3 `删除与闸门同笔提交`：触碰任一受管文档的首笔提交 MUST 同时含删除使行数 ≤ HEAD；对账 design.md 记录的基线数字后在 design.md 追加一行结论 验证: `python3 scripts/check_doc_budget.py`

## 3. 账本退役提醒闸门（TDD：先红后绿）

- [x] 3.1 `账本退役逐条核对`：先写 `scripts/tests/test_check_ll_retire.py` fixture 用例（复发检测引现存命令且无保留判定→红、有 `保留判定：<理由>` 行→绿、引不存在命令→绿），实现未存在故必失败 验证: `pnpm check:py`
- [x] 3.2 `保留判定行出口`：实现 `scripts/check_ll_retire.py`——解析各分片「复发检测」字段反引号 token，命令/路径存在且条目无保留判定行即 exit 1；`保留判定` 理由真实性归 review 写进 docstring 已知盲区 验证: `python3 scripts/check_ll_retire.py`
- [x] 3.3 `check_doc_budget.py`（绝对行数档）与 `check_ll_retire.py` 接入 `pnpm check:meta` 聚合入口，CONTRIBUTING.md 闸门清单各加一行命令名（注释比例档随组 7 压缩同笔接入，理由见 design.md） 验证: `pnpm check:meta`

## 4. 扩现有闸门（TDD：先红后绿）

- [x] 4.1 `机器化判定逐条对名`：先写 `scripts/tests/test_check_proposal.py` 新用例（delta ADDED Requirement 无判定行→红、判定行引不存在命令→红、`不可机器化：<理由>`→绿、无新增写"无"→绿），实现未存在故必失败 验证: `pnpm check:py`
- [x] 4.2 `不可机器化唯一出口`：实现 `check_proposal.py` 的 `## 机器化判定` 段校验——新增判据=delta ADDED Requirement 标题 + diff 新增 `### LL-` 编号，逐条对名；宽口径"不可/暂不"字样不放行 验证: `pnpm check:py`
- [x] 4.3 `八个模式检查`：扩 `scripts/check_ci.py` 四个 CI 步骤模式检查（bash-only 语法缺 `shell: bash`、写 `coverage/` 缺 `mkdir -p`、`api.github.com` 查询缺 `GITHUB_TOKEN`、路径 regex 正斜杠单模式）各配 fixture 用例 验证: `pnpm check:py`
- [x] 4.4 `八个模式检查`：扩 `scripts/check_vocab.py` 三个代码模式检查（core wasm cfg 出现 `web_sys::window()`、stable 下 `#[coverage(off)]`、bench 函数体缺 `black_box`）各配 fixture 用例，落点偏离理由已在 design.md 注明 验证: `pnpm check:py`
- [x] 4.5 `八个模式检查`：扩 `scripts/check_verbs.py`——napi 签名出现 `usize`/`isize` 即红，配 fixture 用例 验证: `pnpm check:py`

## 5. spec 修订（Scenario 删除与压缩按 LL-122 先例走 sync 直改主 spec）

- [x] 5.1 `机器优先于散文`：把「元规则 最小规则原则」MODIFIED delta 应用进主 spec（正文两句 + 新增两 Scenario，既有三 Scenario 原样保留） 验证: `pnpm check:md`
- [x] 5.2 `重述签名不算docs`：把「元规则 教学式文档与类型标注」MODIFIED delta 应用进主 spec（补判据句与新 Scenario，既有两 Scenario 原样保留） 验证: `pnpm check:md`
- [x] 5.3 sync 直改主 spec：逐条实测后收缩为三个 governance Requirement + 一个账本 Requirement 压成一句意图+指针、删 13 个纯叙述 Scenario（不凑 Plan 初判的九个/27 个）；改前逐个 grep 旧锚点确认零入链，结论留 design.md 验证: `pnpm check:md`
- [x] 5.4 `注释明细以测试名为契约`：「元规则 代码只写使用信息」删 7 类被禁标记明细压至 ~35 行，逐类核对 `scripts/tests/test_check_comments.py` 有对应命名用例（第 7 类缺名，已补 `test_archaeology_and_roadmap_marker_is_red`） 验证: `pnpm check:py`
- [x] 5.5 把 lessons-learned spec「被纠正即登记」MODIFIED delta 应用进主 spec（两 Scenario 标题保留，正文与 THEN 改写） 验证: `pnpm check:md`
- [x] 5.6 `登记先根治后请示`：AGENTS.md 反思铁律的"无=新增 LL"镜像句替换为与新 spec 一致的指针句 验证: `pnpm check:md`
- [x] 5.7 `请示配对退役`：核对替换句含"按净增预算同时给出可退役条目"语义，与「元规则 规则生命周期」净增预算段互指不重述 验证: `pnpm check:md`

## 6. 账本退役与文档压缩

- [x] 6.1 `账本退役逐条核对`：按 design.md 映射表删已批 9 条正文与 `INDEX.md` 对应行（不留墓碑），逐条附判据②证据；退役提醒闸门当场验收其余条目全绿 验证: `python3 scripts/check_ll_retire.py`
- [x] 6.2 `保留判定行出口`：闸门实测标记的 9 条（LL-015/016/019/024/029/076/107/111/115）各加 `保留判定：<理由>` 行（理由=design.md 未退役段的"只拦一半"分析） 验证: `python3 scripts/check_ll_retire.py`
- [x] 6.3 AGENTS.md 重述压指针（实测已是指针形态，无重述可删）、config.yaml 重复流程正文删除（archive 侧 Plan/ 瘦身判据压成指向 apply 侧指针）、CONTRIBUTING 闸门清单合并与 pre-commit 段压缩（子 README 实测无互抄句） 验证: `pnpm check:md`
- [x] 6.4 `命名问题零新增`：确认本 change 账本零新增条目（88−9=79）、无代号闸门——命名纠正引用 LL-075，防线=上下文瘦身本身 验证: `python3 scripts/check_ll_refs.py`

## 7. 源码注释精简

- [x] 7.1 `注释明细以测试名为契约`：core/python/node/browser 各 `src/` 删复述签名型注释（遮住注释只看签名能得出同一句话者），保留 why 型；教学式判据以 5.2 落地版为准。人工裁决「内部删、公开面保留」：core（publish=false 内部 crate）删 frequency.rs 8 处单位变体复述 + touchstone.rs 错误字段/getter 复述 12 处 + node 私有 helper 1 处；node/python/browser 绑定面（用户 IDE 悬浮提示来源）全部保留 验证: `pnpm check`
- [x] 7.2 `只降不增上限管五文件与注释比例`：扩 `check_doc_budget.py` 加全仓注释比例档（先补 fixture 用例：比例升→红、降→绿），随本组压缩同笔接入 `check:meta`；复跑验收全仓注释比例 ≤ HEAD（实测 3508/17128=0.2048 < HEAD 0.2135，绿；扫描域 import 自 `check_comments.py` 防口径漂移） 验证: `python3 scripts/check_doc_budget.py`

## 8. Plan 承载文档精简

- [x] 8.1 `Plan/`：精简 `Plan/根治文档漂移-瘦身与防复发.md`——删已被本 change 承载的段落（实测/根因/裁决/方案表/闸门设计/新规则/案例），保留本 change 未承载的参数化防线普查任务与六条待门禁化扫描候选（proposal Non-goals 已推给 Plan/），逐段核对未误伤保留任务行；旧代号 N1/N2/G1–G4/R1–R6/C1–C4/Q1–Q5 全部清除（273 行→30 行） 验证: `pnpm check:md`

## 9. apply 收尾闸门

- [x] 9.1 全量测试先于 review 全绿（pnpm test exit=0：cargo 各套全 ok、vitest 80+120+129 passed、pytest 648 passed、cross 三端 bit-exact） 验证: `pnpm test`
- [x] 9.2 `旧名清零`：跑全量闸门清退役旧名残留（被删账本条目编号与压缩 Requirement 旧锚点由门禁自判卷）（pnpm check exit=0，check_ll_refs/check_comments 等全 OK） 验证: `pnpm check`
- [x] 9.3 `引用归位`：核对被删/被改文件的散文引用已随改动更新（精简后的 Plan 文档、退役 LL 编号、压缩段旧引名），全仓 grep 零残留（LL-028 仅存于在途 change 工件的退役记录内属合法；两压缩 Requirement 标题仍在 spec 未改名；check:meta exit=0） 验证: `pnpm check:meta`
- [x] 9.4 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，diff 文件集逐文件对上 tasks.md，结论附执行记录。Standards 轴：diff 34 文件逐一对应 tasks.md 组 1–8 任务行，无越界改动；新增注释仅 `保留判定：`/契约事实，无考古（check_comments exit=0）。Spec 轴：delta 三条 Requirement 逐条核实已落地——「最小规则原则」机器化判定句在主 spec L665/L688-691、「教学式文档」重述判据 L447/L472、「被纠正即登记」先判门禁段在 lessons-learned spec L37-46 且 AGENTS.md L138 镜像。Lessons 轴：INDEX 扫描无命中本会话情形的条目（tasks.md 验证格式错误由 check_tasks 闸门当场拦截，属"已门禁化"非账本条目）。三轴证据：`pnpm check` exit=0 验证: `pnpm check`
- [x] 9.5 `迟到追加`：复查 `## 已定裁决` 每个关键词的载体任务已打勾（15 条裁决逐条对上：机器优先→5.1、判定逐条对名→3.1、不可机器化出口→3.1、注释明细测试名→5.x/6.x、重述不算docs→5.2、一律报错→3.x、五文件+比例→7.2、同笔提交→1.3/2.3、先根治后请示→5.5、配对退役→5.5、逐条核对退役→2.x、保留判定行→3.2/4.x、八模式→4.x、单change→整卷、命名零新增→Non-goals；check_proposal exit=0） 验证: `python3 scripts/check_proposal.py`
- [x] 9.6 `check:outdated`：跑体检并消化所报 LAG 至 SUMMARY 归零（34→0：cargo update 21 项、pnpm 全局+packageManager 钉版 12.29.0、@types/node/tsdown/playwright 升最新（tsdown `skills` 权限生成的第三方 SKILL.md 已 deny+删除）、ruff 0.17.7、node 26.15.0（nvm 迁移全局包）、npm 12.2.3、openspec 2.4.1、superpowers v7.1.0、wasi-sdk 35、uv 0.13.15。升级暴露本地缺口：minicov build.rs 用 `cc::Build::compiler("clang")` 按 PATH 找裸名 `clang`、无视 CC，CI 靠安装脚本 GITHUB_PATH 有 clang 而本地 `browser/scripts/test.sh` 没有——已在 test.sh 补 `export PATH`（CI 对齐），playwright 1.66 补装 chromium。复验：`pnpm test` exit=0（四路 codecov 100%、cross 三端 bit-exact）、`pnpm check` exit=0、SUMMARY 0 LAG） 验证: `uv run python scripts/versions/check_outdated.py`
