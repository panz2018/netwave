# Tasks

> 全部任务按 design.md D1 顺序：先摘脚本对 markdown 的判卷依赖，再删文档，最后清悬空引用。
> 本 change 自身按 `本change按新机制跑` 执行：禁用任务排最前，后续只跑聚合闸门 + 三轴 review；
> worker/reviewer 与两态体检在收尾写合法跳过行。

## 1. 立元规则与闸门（先改脚本，使后续删除不触发必红）

- [x] 1.1 在 `AGENTS.md` 硬护栏段写入三行元规则 `唯一真相源`：代码/配置/测试为唯一真相源，文档禁复述其内容（清单/签名/布局/参数/文件位置），指针亦禁；并写明 `命令路径豁免`——执行所需命令与内嵌路径不算复述。 验证: `pnpm check:md`
- [x] 1.2 在 `scripts/check_md.py` 新增 README 文件列表闸门 `README列表落闸门`：代码块外列表行含带扩展名文件路径、或出现 `## Layout` 式结构标题即红；扫 README/CONTRIBUTING/`openspec/specs/`，豁免 `Plan/` 与 `openspec/changes/archive/`。先写失败测试再实现。 验证: `pnpm check:py`
- [x] 1.3 在 `scripts/check_md.py` 删除 SPECS ROUTER 规则（配合 `router删除`），使删路由表不触发红。 验证: `pnpm check:md`
- [x] 1.4 在 `scripts/check_comments.py` 废除 CJK 的"引用 spec 标题"豁免机制 `CJK豁免废除`（`:239-250`），英文区零中文不给散文换豁免后门。 验证: `pnpm check:meta`
- [x] 1.5 把 `scripts/versions/check_outdated.py`、`scripts/versions/lib/repository.py` 里靠 CJK 豁免存活的中文注释译成英文（失去豁免后必须英文化）。 验证: `pnpm check:meta`
- [x] 1.6 在 `scripts/check_tasks.py` 执行 `DIMENSIONS删`：删除 `DIMENSIONS`/`APPLY_DIMENSIONS` 常量、findings 判卷（`_grade_findings*`）、reviewer 越界检查分支。 验证: `pnpm check:py`
- [x] 1.7 在 `scripts/check_tasks.py` 落实 `check_tasks留机械裁判`：保留"已勾任务极大验证命令实跑 exit 0"+孤儿文件检查；删除 `scripts/tests/test_check_tasks.py::test_dimension_constants_match_health_check_spec`（直读 health-check spec 的测试）。 验证: `pnpm check:py`
- [x] 1.8 执行 `仪式门禁同步删`：`git rm scripts/check_archive_findings.py`；`.githooks/pre-commit` 删 `check_archive_findings.py` 行、保留 `pnpm check:tasks`。 验证: `test ! -f scripts/check_archive_findings.py`
- [x] 1.9 在 `scripts/check_proposal.py` 删除"锚点覆盖/已定裁决载体"中对将被删 guidance（体检、三态时效）的锚点判定，收缩到剩余 guidance 全集。 验证: `pnpm check:meta`
- [x] 1.10 按 `闸门收窄列表判据`：`scripts/check_md.py` 的 FILE LISTING 只拦"反引号路径开头的列表项"与 Layout 标题，lessons-learned 账本整体豁免（先改测试再改实现）。 验证: `pnpm check:py`
- [x] 1.11 按 `archive冻结链接不检`：`scripts/check_md.py` 不再解析 archive 内文档的相对链接（冻结历史不可回溯改写）。 验证: `pnpm check:py`

## 2. 停用三仪式与改写 governance 决策规则

- [x] 2.1 执行 `禁三仪式`：在 `openspec/config.yaml` 删除 apply guidance 首条（worker/reviewer 双代理）与两条体检触发；保留 `三轴保留`（apply 收尾三轴 review）。 验证: `pnpm check:meta`
- [x] 2.2 执行 `三态时效删`：删除 `openspec/config.yaml` apply/archive 两条"扫全 spec 目录判三态时效"guidance。 验证: `pnpm check:meta`
- [x] 2.3 按 delta `独立核验改一行`：REMOVED governance「元规则 任务完成须独立核验」（双代理/findings/轮次细则退役），ADDED「元规则 打勾须机器证据」（单行机械裁判，打勾任务带可复跑 `验证:` 命令，由 `scripts/check_tasks.py` 强制）。 验证: `pnpm check:md`
- [x] 2.4 按 delta REMOVED 删除 governance「元规则 spec 路由单入口」Requirement（`router删除`）。 验证: `pnpm check:md`
- [x] 2.5 按 delta ADDED 在 governance 写入「元规则 代码为唯一真相源」Requirement（`唯一真相源` 正文，与 1.1 AGENTS.md 指针一致）。 验证: `pnpm check:md`

## 3. 删除能力 spec 与死文档（脚本依赖已摘，可安全删）

- [x] 3.1 `git rm` 8 份能力 spec：frequency-unit、frequency-class、touchstone-core、api-contract、zero-copy-roundtrip、memory-lifecycle、ci-matrix、oracle-harness（`配置CI复述一并删`，其 Scenario 全由现有测试/闸门承载）。 验证: `test ! -f openspec/specs/ci-matrix/spec.md`
- [x] 3.2 `git rm openspec/specs/health-check/spec.md`（`health-check删`：机制已停，定义即死条款）。 验证: `test ! -f openspec/specs/health-check/spec.md`
- [x] 3.3 `git rm openspec/specs/README.md`（`router删除`：路由表是漂移本体）。 验证: `test ! -f openspec/specs/README.md`
- [x] 3.4 `git rm .github/agents/worker.agent.md .github/agents/reviewer.agent.md`（`agent定义删`：双代理已停，定义即孤儿）。 验证: `test ! -f .github/agents/reviewer.agent.md`
- [x] 3.5 `git rm Plan/根治虚假完成声明-框架选型-2026-12-04.md Plan/根治虚假完成声明-补修-2026-12-05.md`（`根治文档删`：所修闸门已退役）。 验证: `test ! -f "Plan/根治虚假完成声明-补修-2026-12-05.md"`
- [x] 3.6 按 `直接删不补测`：确认无测试兜底的 spec Scenario 直接随文件删除，不补写测试（在 commit message 记录该裁决已应用）。 验证: `pnpm test`

## 4. 瘦身保留文档（删复述、留决策）

- [x] 4.1 按 `governance按可验证切`：编辑 `openspec/specs/project-governance/spec.md` 铁律段，删除可被测试/配置当场验证的复述描述（布局字节、容差机制细节、API 命名映射、覆盖率口径），保留纯决策规则（布局变更=最高级四端同步、语言分区、提交授权、review 三轴）。 验证: `pnpm check:md`
- [x] 4.2 按 `教学式只删复述`与 `教学式mypy_pyright失实`：编辑 governance「元规则 教学式文档与类型标注」，只删其中复述代码行为的部分（含失实的 mypy/pyright 工具断言），本体去留下轮；冲突事实写回 proposal「已定裁决」段留痕。 验证: `pnpm check:md`
- [x] 4.3 瘦身 `dependency-upgrade`/`workspace-layout`/`license-compliance` spec：删版本枚举/结构/许可事实复述（钉版文件与配置是真相源），保留升级流程与决策规则。 验证: `pnpm check:md`
- [x] 4.4 按 `CONTRIBUTING纳入`：编辑 `CONTRIBUTING.md`，删目录 layout 与已停仪式描述，保留门禁命令速查。 验证: `pnpm check:md`
- [x] 4.5 按 `常驻文档同步改`：编辑 `AGENTS.md`「文档阅读入口」段，收缩为指向 governance + lessons-learned 两条；删反思铁律里已停闸门清单。 验证: `pnpm check:md`
- [x] 4.6 清扫全部 README（根/core/python/node/browser/typescript/oracle/scripts）：删 `## Layout` 文件列表、结构散文、指向被删 spec 的链接，只留一行简介 + 可执行命令块。 验证: `pnpm check:md`

## 5. 清悬空引用（波及面必须改全）

- [x] 5.1 按 `Plan活文档清链接`：编辑 `Plan/总体计划.md`、`Plan/测试规划.md`、`Plan/功能覆盖规划.md`，删指向被删 spec 的链接/路径，未执行任务正文不动。 验证: `pnpm check:md`
- [x] 5.2 按 `账本引用破例清`：编辑 `openspec/specs/lessons-learned/spec.md` 与 `INDEX.md`，仅删/改指向被删 spec（如 health-check 维度④）的跨文件引用句，账本正文条目一字不动。 验证: `pnpm check:meta`
- [x] 5.3 `引用归位`：对从本 change 首提交父起 diff 报出的搬动/删除文件—— `.github/agents/reviewer.agent.md`、`.github/agents/worker.agent.md`、 `Plan/根治虚假完成声明-框架选型-2026-12-04.md`、`Plan/根治虚假完成声明-补修-2026-12-05.md`、 `openspec/specs/README.md`、`openspec/specs/api-contract/spec.md`、 `openspec/specs/ci-matrix/spec.md`、`openspec/specs/frequency-class/spec.md`、 `openspec/specs/frequency-unit/spec.md`、`openspec/specs/health-check/spec.md`、 `openspec/specs/memory-lifecycle/spec.md`、`openspec/specs/oracle-harness/spec.md`、 `openspec/specs/touchstone-core/spec.md`、`openspec/specs/zero-copy-roundtrip/spec.md`、 `scripts/check_archive_findings.py`、`scripts/tests/test_check_archive_findings.py`—— grep 全仓 spec 与文档中描述其位置/职责的散文，逐条更新或删除；完成 = `scripts/check_proposal.py` exit 0。 验证: `python3 scripts/check_proposal.py`
- [x] 5.4 `旧名清零`：跑 `pnpm check`，由门禁从本 change diff 机器推导退役清单（被删 spec basename、孤儿 script 键）并全仓 grep 判卷，活文件残留旧名即红；完成 = 该闸门 exit 0。 验证: `pnpm check`

## 6. 收尾（按新机制，仪式写合法跳过行）

- [x] 6.1 `本change按新机制跑`：apply 全部实现任务完成后、三轴 review 之前 MUST `pnpm test` 全绿（含四端对拍）。 验证: `pnpm test`
- [x] 6.2 `三轴` review：按 governance「元规则 review 三轴」对照本 change 工件审实现 diff，diff 文件集逐文件对上 tasks.md，硬伤清零才准入后续。 验证: `pnpm check`
- [x] 6.3 `体检` 跳过 2026-12-06：两态体检机制已在本 change 停用（`禁三仪式`），无扫描对象，记"已查，无适用文件"。 验证: `test -f openspec/changes/code-single-source-of-truth/proposal.md`
- [x] 6.4 `三态时效` 跳过 2026-12-06：三态时效 guidance 已随 `三态时效删` 移除，无对象可扫。 验证: `test -f openspec/changes/code-single-source-of-truth/proposal.md`
- [x] 6.5 `Plan/`：确认本 change 完成的任务/定案结论在 Plan/ 的对应章节已删除（两篇《根治》已 git rm，活 Plan 只留未执行任务），删后跑 check:md。 验证: `pnpm check:md`
- [x] 6.6 `迟到追加`：apply 中途若拍板新决定，当场追加进 proposal.md「已定裁决」段并补对应任务行；收尾复查每个关键词载体任务已打勾。 验证: `python3 scripts/check_proposal.py`
- [x] 6.7 `change命名` 校验：确认本 change 目录名为 code-single-source-of-truth 且工件齐全。 验证: `openspec validate code-single-source-of-truth`
- [x] 6.8 `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec「apply 末尾体检与升级预授权」消化所报 LAG（升级 + 全闸门 + 四端对拍，含全局 CLI 机器级升级；登记回退不阻塞）；消化后 MUST 复跑 `pnpm check:outdated` 至退出码 0（SUMMARY 归零）才算完成。 验证: `pnpm check:outdated`
