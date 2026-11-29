# Tasks

## 1. 常驻死引用闸门（check_dead_paths.py）

- [ ] 1.1 RED：在 `scripts/tests/test_check_dead_paths.py` 写负例——夹具现行态 md 内注入
      一个不存在且历史从未出现的路径 `foo/bar/missing.rs`，断言 `check_dead_paths.py`
      非零退出且报错含该文件与行号。验证: `pnpm check:py` 红（模块未实现）
- [ ] 1.2 GREEN：落地 `常驻死引用闸门`——新建 `scripts/check_dead_paths.py`，实现现行态文档
      （`openspec/specs/`、各 README、`CONTRIBUTING.md`）与代码注释的路径 token 扫描，
      落地 `双规则判据`（现行态用存在性、`Plan/` 用 git 历史判"曾存在已消失"）、
      `仅扩展名 token 才检`（被检 token MUST 以真实文件扩展名结尾，裸目录泛指不检）与
      `账本证据豁免`（`openspec/specs/lessons-learned/` 整体不扫）。验证: `pnpm check:py` 绿
- [ ] 1.3 落地 `脚本名大白话`：确认新脚本名为 `scripts/check_dead_paths.py`、
      例外清单为 `scripts/dead_paths_allowlist.txt`，命名与既有 `check_<对象>.py` 家族一致。
      验证: `pnpm check:py` 绿
- [ ] 1.4 落地 `allowlist 三类`：实现例外清单加载（一行一条 `<glob> # <类别>: <理由>`），
      缺理由或类别不属 `external`/`generated`/`planned` 三类即红；RED→GREEN 各补一条单测。
      验证: `pnpm check:py` 绿
- [ ] 1.5 落地 `扫描域含代码注释`：扫描面含 `.rs`/`.py`/`.ts`/`.mjs`/`.sh` 的注释行与
      `.md` 正文，token 识别条件为"以已知扩展名结尾"（裸目录泛指不检）；排除表复用
      `scripts/check_md.py` 的跳过目录口径。同时落地 `禁止复述机器比对砍除`——常驻层
      MUST NOT 做 script/成员名复述比对（实测全误红，退役 script 名由 apply 层覆盖）。
      验证: `pnpm check:py` 绿
- [ ] 1.6 落地 `crate 相对路径解析`：相对路径按"仓库根 / 所在目录 / 最近含 `package.json`
      或 `Cargo.toml` 的祖先"解析，补单测覆盖包内路径（`dist/values.generated.mjs` 类）
      与 crate 内路径（`scripts/dump.rs` 类）。验证: `pnpm check:py` 绿
- [ ] 1.7 git 历史全集取用：一次 `git log --diff-filter=A --name-only` 取回内存做集合
      查询；git 不可用时打印提示并跳过 `Plan/` 判据（不静默当绿），补单测。
      验证: `pnpm check:py` 绿
- [ ] 1.8 把 `check_dead_paths` 加进根 `pyproject.toml` 的 `[tool.coverage.run] source`
      名单（该名单是覆盖率地板的唯一真相源，`fail_under = 100`），使新闸门与其余治理
      脚本同享 100% 覆盖地板。验证: `pnpm check:py` 绿且新脚本覆盖率 100%
- [ ] 1.9 落地 `check:meta 接线位次`：把新脚本插进根 `package.json` 的 `check:meta`，
      位于 `check_comments.py` 之后、`check_proposal.py` 之前；读
      `.github/workflows/ci.yml` 的 lint job 确认其跑同一个 `pnpm check`（据此判定
      ci.yml 无需改），把该确认结论写进本任务完成记录。验证: `pnpm check` 绿

## 2. apply 层退役清单机器推导（check_proposal.py）

- [ ] 2.1 RED：在 `scripts/tests/test_check_proposal.py` 写负例——夹具 change 打勾的
      `旧名清零` 项少报一个 R/D 旧路径，断言闸门仍非零退出并报该路径。
      验证: `pnpm check:py` 红（推导未实现）
- [ ] 2.2 GREEN：在 `scripts/check_proposal.py` 实现 `退役清单机器推导`——
      `retired_names()` 取 git R/D 路径、diff 两侧 `package.json` script 键差集、
      diff 两侧 `Cargo.toml` 的 `[workspace] members` 与 `[features]` 键差集的并集；
      打勾的 `旧名清零`/`引用归位` 项由脚本自己拿这份清单全仓 grep 判卷，命中即红报
      文件+行号。验证: `pnpm check:py` 绿
- [ ] 2.3 落地 `唯一 basename 才查`：仅当旧 basename 在全仓 git 历史中唯一对应被改名者
      时才查短名；补单测证明通用 basename（`spec.md`/`test.sh` 类）不产生红。
      验证: `pnpm check:py` 绿
- [ ] 2.4 补同名活文件不误红单测：`browser/scripts/publish_shell.mjs` 存活时，
      退役路径 `typescript/scripts/publish_shell.mjs` 的短名不判红。
      验证: `pnpm check:py` 绿
- [ ] 2.5 落地 `锚点措辞改闸门判卷`：把 `openspec/config.yaml` 的 `旧名清零`、
      `引用归位` 两条 apply guidance 措辞改为"完成 = 闸门 exit 0"，删除"agent 列清单/
      自报 grep"口径。验证: `pnpm check:md` 绿
- [ ] 2.6 落地 `审查附证据入三轴`：按 delta 把"无执行记录的通过结论视为未审"写进
      `openspec/specs/project-governance/spec.md` 的「元规则 review 三轴」正文与 Scenario。
      验证: `pnpm check:md` 绿

## 3. spec 落地与存量修复

- [ ] 3.1 把 delta 的 ADDED Requirement「元规则 文档引用有效性机器闸门」sync 进
      `openspec/specs/project-governance/spec.md`（归档时执行，此处核对 delta 文本可测、
      容差齐备）。验证: `openspec validate gate-dead-path-references --strict` valid
- [ ] 3.2 修 `openspec/specs/ci-matrix/spec.md` 的 doctest 豁免条款：grep 范围
      `typescript/*/src`（恒空）改为实际四个 rust 源目录 `core/src`、`python/src`、
      `node/src`、`browser/src`；改前实测该四目录的文档围栏仅
      `python/src/bin/stub_gen.rs` 一处 `text` 标注。验证: `pnpm check:md` 绿
- [ ] 3.3 落地 `存量死引用随闸门修`：修 `Plan/发布许可打包.md:12,23` 的
      `typescript/native`、`typescript/wasm` 现行事实陈述；修 `Plan/测试规划.md:5,264`
      的 `oracle/scripts/compare_cross.py` → `oracle/compare_cross.py`；修
      `node/test/memory-lifecycle.test.ts:6` 注释里已改名的 `vitest.native.config.ts` →
      `node/vitest.config.ts`。验证: `pnpm check` 绿
- [ ] 3.4 跑新闸门取存量命中集，逐条处置：真死引用改现名、生成物与外部路径登记进
      `scripts/dead_paths_allowlist.txt` 附理由。验证: `pnpm check` 绿
- [ ] 3.5 负例验收（防闸门假绿）：临时在活文件注入一个退役全路径，跑 `pnpm check`
      MUST 红且命中该文件行号；撤掉注入后 MUST 转绿。把两次命令原文与输出贴进本任务
      完成记录。验证: `pnpm check` 先红后绿

## 4. Plan/ 生命周期与后续 change 承载

- [ ] 4.1 先开后续文档清理 change（暂名 `clean-stale-doc-facts`），把 B 类待修项逐条写进
      它的 `tasks.md`：`CONTRIBUTING.md:14` 布局表复述改写为指针、`Plan/总体计划.md:25`
      布局列举缺 `browser/`/`node/`、`openspec/specs/workspace-layout/spec.md:54,63,84,227,235`
      历史对比叙述、`openspec/specs/ci-matrix/spec.md:164,212` 等剩余"不再手抄/不再内联"
      叙述、`core/Cargo.toml:17-18` 考古注释、LL-032 措辞与 `scripts/check_md.py:56`
      实现对齐（二选一）。验证: `openspec validate clean-stale-doc-facts --strict` valid
- [ ] 4.2 落地 `两份体检 Plan 删除`：4.1 承载就绪后删 `Plan/收尾旧名残留机器闸门.md` 与
      `Plan/归档体检-extract-node-package.md`，删除去向写进本 change 完成记录（结论已吸收
      进 proposal.md 与本 tasks.md，B 类待修项已迁入后续 change）。验证: `pnpm check:md` 绿
- [ ] 4.3 落地 `Plan/`：本 change 在 `Plan/` 中已定案的章节当场删除（4.2 即其执行），
      删后跑 `pnpm check:md`。验证: `pnpm check:md` 绿
- [ ] 4.5 落地 `Plan 已完成段删除`：删 `Plan/绑定放置重构.md` 引用退役路径
      （`core/tests/resources_table.rs`）的"已完成"小节——如实历史叙述但使命已尽，
      不给 Plan/ 加豁免。验证: `python3 scripts/check_dead_paths.py` 绿
- [ ] 4.4 三态时效：扫 `openspec/specs/` 全目录，对照本次改动产出"更新/新增/退役"结论
      （需改未改 / 需新增 / 可退役）留痕于本条完成记录；`openspec/specs/README.md` 路由表
      随 spec 增删核对（本 change 不新增能力目录，预期无改动）。验证: `pnpm check:md` 绿

## 5. 收尾

- [ ] 5.1 `pnpm test` 全绿（全量测试含四端对拍，先于 review 排除实现断裂）。
      验证: `pnpm test` 绿
- [ ] 5.2 `旧名清零`：本 change 的退役清单由闸门机器推导并全仓 grep 判卷，
      exit 0 才算完成（不再由执行者手写清单或自报 grep）。验证: `pnpm check` 绿
- [ ] 5.3 `引用归位`：本 change 若含 R/D 文件，由闸门核对清单完整性并 grep 散文引用；
      纯新增/内容修改时记「不适用」。验证: `pnpm check` 绿
- [ ] 5.4 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，
      diff 文件集逐文件对上 tasks.md，对不上即越权停手还原；每轴结论附命令原文与原始输出
      （无执行记录视为未审）。验证: 三轴结论表 + 证据贴入完成记录
- [ ] 5.5 `体检`：对 diff 触碰文件全文做只读体检（health-check spec 的 apply 态），
      发现附文件+行号+证据落 `Plan/` 等点名，不阻塞。验证: 体检记录写入完成记录
- [ ] 5.6 `迟到追加`：复查 proposal.md 的 `## 已定裁决` 每个关键词的载体任务行均已打勾，
      未打勾即红。验证: `pnpm check` 绿
- [ ] 5.7 归档后手改主 spec Scenario 标题：把 `openspec/specs/ci-matrix/spec.md` 的
      Scenario「旧 typescript 级规则退役不误报」改名为正向标题（delta 不支持 Scenario
      改名，故留到归档后执行；改前已实测该标题无入站锚点引用）。验证: `pnpm check:md` 绿
- [ ] 5.8 `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec
      「apply 末尾体检与升级预授权」消化所报 LAG（升级 + 全闸门 + 四端对拍，含全局
      CLI/直装工具的机器级升级；登记回退不阻塞），消化后复跑至退出码 0。
      验证: `pnpm check:outdated` 绿
- [ ] 5.9 `skip-archive-health-check`：归档时跳过 health-check spec 的 archive 态全项目
      体检（人工裁决 2026-11-28）；apply 态被触碰文件体检（5.5）照常执行，不受本条影响。
      验证: 归档时确认未执行 archive 态体检且 apply 态体检记录在案
