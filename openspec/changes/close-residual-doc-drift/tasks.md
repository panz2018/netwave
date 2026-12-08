# Tasks

## 1. 前提实测与承载确认

- [x] 1.1 `单change承载`：确认本 change 四件套齐备、为唯一承载残余漂移治理的在途 change，且 `skip_specs: true` 已声明（无 spec Requirement 改动） 验证: `timeout 60 openspec validate close-residual-doc-drift`
- [x] 1.2 跑常驻死引用与 markdown 闸门，确认现行态文档基线为绿（本 change 不得制造新死引用） 验证: `pnpm check`
- [x] 1.3 复跑 INDEX↔分片双向相等基线，确认 LL 对账闸门上线第一天即绿（各 88 条、comm 零差异） 验证: `python3 -c "import re,glob,pathlib; idx=set(re.findall(r'^\| (LL-\d+)', pathlib.Path('openspec/specs/lessons-learned/INDEX.md').read_text(encoding='utf-8'), re.M)); sh=set(re.findall(r'^### (LL-\d+)', ''.join(p.read_text(encoding='utf-8') for p in map(pathlib.Path, glob.glob('openspec/specs/lessons-learned/*.md'))), re.M)); assert idx==sh and len(idx)==88, (len(idx), len(sh))"`

## 2. 共用常量收编（先于新闸门，避免两份正则互抄）

- [x] 2.1 `pnpm正则收编共用`：把 `scripts/check_ci.py` 的 `_RE_PNPM_C`/`_RE_PNPM_BARE` 与 `scripts/check_dead_paths.py` 的 `KNOWN_EXTS` 提为 `scripts/versions/lib/repository.py` 的共用常量，两处改为 import，行为零改动 验证: `pnpm check:meta`
- [x] 2.2 确认收编未改判定口径：既有 CI/死路径单测用例全绿 验证: `pnpm check:py`

## 3. 命令存在性闸门（TDD：先红后绿）

- [x] 3.1 `闸门配单测`：先写 `scripts/tests/test_check_commands.py` fixture 用例（假 pnpm 脚本名→红、真脚本名→绿、`pnpm -C <pkg> <script>` 按包解析→绿、命令串内假 `.py`/`.sh` 路径→红、裸反引号同权→红），此时实现未存在故必失败 验证: `pnpm check:py`
- [x] 3.2 `子命令走CLI不建表`：实现 `scripts/check_commands.py` 的 pnpm 子命令集合——运行时解析 `pnpm help` 的 `Commands:` 段与 `[alias: …]` 别名，仓库内不留清单；CLI 不可用或解析失败按空集处理（fail-closed），docstring 写明该行为与已知盲区 验证: `pnpm check:meta`
- [x] 3.3 `路径token全查`：实现命令 span 内带扩展名本仓路径 token 的存在性校验（`python3 x.py`/`bash x.sh`/`uv run python x.py` 同权），外部子命令名不校验 验证: `pnpm check:py`
- [x] 3.4 `命令域含常驻两文件`：扫描域取死路径同域再加 `AGENTS.md` 与 `openspec/config.yaml`，复用 SKIP_DIRS 常量 验证: `pnpm check:meta`
- [x] 3.5 `Plan豁免计划命令`：Plan/ 豁免 pnpm scripts 存在性（允许计划中的命令）但路径 token 仍查；账本整体豁免命令域 验证: `pnpm check:py`
- [x] 3.6 `archive排除`：排除 `openspec/changes/**`（归档冻结 + 在途迁移文本），沿用死路径闸门口径 验证: `pnpm check:py`
- [x] 3.7 `无豁免表`：确认本闸门不新建任何豁免清单文件（allowlist 仅沿用既有 `dead_paths_allowlist.txt` 的路径豁免，无命令豁免） 验证: `test ! -f scripts/command_allowlist.txt`
- [x] 3.8 `两闸门分文件`：确认命令闸门独立成 `scripts/check_commands.py`，不与 LL 对账合一 验证: `test -f scripts/check_commands.py && test -f scripts/check_ll_refs.py`

## 4. LL 编号对账闸门（TDD：先红后绿）

- [x] 4.1 `闸门配单测`：先写 `scripts/tests/test_check_ll_refs.py` fixture 用例（INDEX 假行→红、活文档引不存在编号→红、分片有条目而 INDEX 无行→红、INDEX scope 列与所在分片不符→红、账本分片内互引悬空→红），实现未存在故必失败 验证: `pnpm check:py`
- [x] 4.2 `LL全仓对账`：实现 `scripts/check_ll_refs.py` 的三向对账（引用⊆INDEX、INDEX⊆分片、分片⊆INDEX），引用域含现行态文档、`scripts/*.py` docstring、AGENTS.md、config.yaml、CONTRIBUTING 与账本分片内互引 验证: `pnpm check:meta`
- [x] 4.3 `scope列对账`：实现 INDEX 行 scope 列必须等于该编号正文所在分片文件名的校验 验证: `pnpm check:py`
- [x] 4.4 `Plan入LL域`：把 `Plan/` 纳入 LL 对账域 验证: `pnpm check:py`
- [x] 4.5 `archive排除`：LL 对账同样排除 `openspec/changes/**` 验证: `pnpm check:py`
- [x] 4.6 `引名精确匹配档`：在同闸门内实现"`「X」` 若逐字等于他文件 spec 的 Requirement/Scenario 标题则必须写成带锚点链接"的校验；`锚点目标限spec标题`——目标集合只含 spec 标题，AGENTS.md 加粗名与 Plan 小节名不在内；半截指针作已知盲区写进 docstring 交 review 验证: `pnpm check:py`

## 5. config.yaml 锚点校验扩展

- [x] 5.1 `config扩锚点校验`：`scripts/check_md.py` 的链接/锚点校验文件集合加入 `openspec/config.yaml`（复用同一份 slug/headings 逻辑，markdown 专属规则不适用 YAML） 验证: `pnpm check:md`

## 6. 悬空引用清理与引名改写

- [x] 6.1 `悬空引用顺手清`：删 `scripts/check_ci.py` docstring 的 LL-037、`scripts/check_md.py` docstring 的 LL-033、`Plan/总体计划.md` 的 LL-106 引用（删编号留规则本身，符合"代码注释只写当前契约"） 验证: `pnpm check:meta`
- [x] 6.2 `账本引名一并改`：把逐字等于他文件 spec 标题的 `「」` 改写为带 `#锚点` 的 markdown 链接，覆盖 governance spec、dependency-upgrade spec、lessons-learned 各分片、AGENTS.md、config.yaml；改后由 BAD ANCHOR 闸门验收 验证: `pnpm check:md`
- [x] 6.3 复核改写后全仓无残留裸引名指针：`「」` 中逐字命中他文件 spec 标题者为零 验证: `python3 scripts/check_ll_refs.py`

## 7. 文档归位与闸门接入收尾

- [x] 7.1 `不新开Requirement`：确认 governance spec 与 lessons-learned spec 未因本 change 新增 Requirement（迟到追加：6.2 改写动了 governance spec 一行链接，口径=新增标题计数为零），闸门行为只由脚本 docstring + 单测定义 验证: `[ "$(git diff openspec/specs/project-governance/spec.md openspec/specs/lessons-learned/spec.md | grep -c '^+### Requirement')" = 0 ]`
- [x] 7.2 `不新开Requirement`：CONTRIBUTING.md 闸门清单加两行命令名（必跑哪条命令，不写判据） 验证: `pnpm check:md`
- [x] 7.3 `闸门配单测`：确认两新闸门已接入 `pnpm check:meta` 聚合入口 验证: `pnpm check:meta`
- [x] 7.4 `闸门先上引名后改`：确认执行顺序符合裁决（第 2–5 组闸门先落地全绿，第 6 组改写在后），在 design.md 追加一行顺序对账结论 验证: `grep -q 'D6' openspec/changes/close-residual-doc-drift/design.md`
- [x] 7.5 `Plan/`：删除 `Plan/根治文档漂移-残余缺口.md`（任务已全部承载进本 change），逐条核对未误伤其他文件未完成任务行 验证: `pnpm check:md`

## 8. apply 收尾闸门

- [x] 8.1 全量测试先于 review 全绿 验证: `pnpm test`
- [x] 8.2 `旧名清零`：跑全量闸门清退役旧名残留（本 change 删除 Plan 承载文档，其散文引用由门禁自判卷） 验证: `pnpm check`
- [x] 8.3 `引用归位`：核对被删/被改文件的散文引用已随改动更新（被删文件 `Plan/根治文档漂移-残余缺口.md`，全仓 grep 其散文引用零残留） 验证: `pnpm check:meta`
- [x] 8.4 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，diff 文件集逐文件对上 tasks.md，结论附执行记录 验证: `pnpm check`
- [x] 8.5 `迟到追加`：复查 `## 已定裁决` 每个关键词的载体任务已打勾 验证: `python3 scripts/check_proposal.py`
- [x] 8.6 `check:outdated`：跑体检并消化所报 LAG 至 SUMMARY 归零 验证: `uv run python scripts/versions/check_outdated.py`
