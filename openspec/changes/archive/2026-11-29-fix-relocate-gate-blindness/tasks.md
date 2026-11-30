# Tasks

## 1. 基线推导函数（RED→GREEN）

- [x] 1.1 RED：在 `scripts/tests/test_check_proposal.py` 用假 subprocess 桩（`_Run`）
      写负例——`git log --reverse` 返回一个 sha 时 `_change_baseline()` 返回该 sha 加
      `^`；返回空时回退 `HEAD`；`git log` 抛 `CalledProcessError` 时回退 `HEAD`。
      落地 `基线口径`、`无提交回退`、`单测假桩`。验证: `pnpm check:py` 红（函数未实现）
- [x] 1.2 GREEN：在 `scripts/check_proposal.py` 实现 `_change_baseline(change_name)`——
      `git log --format=%H --reverse -- openspec/changes/<name>/*` 取首行加 `^`；空输出
      或报错回退 `HEAD`。落地 `基线口径`、`无提交回退`。验证: `pnpm check:py` 绿
- [x] 1.3 落地 `回退须出声`：`_change_baseline()` 回退 `HEAD` 时向 stderr 打一行
      「未能定位本 change 首提交，按 HEAD 核对，已提交改动不在核对范围内」。补单测断言
      stderr 非空。验证: `pnpm check:py` 绿
- [x] 1.4 落地 `显式-M`：`renamed_or_deleted_files()`、`_diff_name_status()` 的
      `git diff --name-status` 改为 `git diff -M --name-status <基线>`（基线由
      `_change_baseline()` 提供，不再写死 `HEAD`）。补/改单测断言命令含 `-M` 与基线。
      验证: `pnpm check:py` 绿
- [x] 1.5 落地 `manifest差集同修`：`_git_show()` 的 `HEAD:{path}` 改为 `{基线}:{path}`，
      使 `package.json` script 键 / `Cargo.toml` members/features 差集也覆盖已提交删除。
      补单测。验证: `pnpm check:py` 绿
- [x] 1.6 落地 `CI浅克隆边界`、`交错为局限`、`归档失配接受`：在 `_change_baseline()`
      注释写明三条已知边界（CI 浅克隆取不到历史回退 HEAD、两 change 提交交错时基线 diff
      混入对方 R/D 属误红非漏检、归档后 pathspec 失配回退 HEAD），CI MUST NOT 加
      `fetch-depth`。验证: `pnpm check:py` 绿

## 2. 删除「不适用」自报出口（RED→GREEN）

- [x] 2.1 RED：在 `scripts/tests/test_check_proposal.py` 写负例——机器清单非空
      （桩使 `renamed_or_deleted_files()` 返回一个路径）时，收尾任务行申报「不适用」
      断言闸门非零退出。落地 `删除不适用出口`。验证: `pnpm check:py` 红（旧逻辑仍放行）
- [x] 2.2 GREEN：在 `scripts/check_proposal.py` 改 `check_reference_relocation()` 与
      `check_old_names_cleared()`——先算机器清单，清单非空却含「不适用」即红；移除
      `NOT_APPLICABLE` 常量与相关分支。落地 `删除不适用出口`。验证: `pnpm check:py` 绿
- [x] 2.3 落地 `英文只改散文`：`check_proposal.py` docstring、引用归位规则注释块、
      报错文案里的 `R/D entries`/`git diff --name-status HEAD` 改述为 renamed/moved/deleted
      files 与基线 diff；函数名 `renamed_or_deleted_files()`/`_retired_paths()` 不动。
      验证: `pnpm check:py` 绿

## 3. config.yaml 措辞与基线口径

- [x] 3.0 落地 `change命名`：确认本 change 目录名为 `fix-relocate-gate-blindness`
      （覆盖基线失明与不适用后门两种失明），工件路径与之一致。验证: `ls openspec/changes/fix-relocate-gate-blindness` 存在
- [x] 3.1 落地 `清单措辞`：`openspec/config.yaml` 两条 apply-guidance（`旧名清零`、
      `引用归位`）正文——废弃 `R/D` 黑话，首现完整写「改名/移动/删除的文件」，后文统一
      称「该清单」；基线口径从 `git diff --name-status HEAD` 改述为「本 change 首提交父」；
      删除「记不适用」措辞与「MUST 在 commit 之前跑」约束。MUST NOT 动 `（锚点 X）` 标记
      本身（防 `test_anchors_mirrored_in_config_yaml` 绊线红，见专家增补）。
      验证: `pnpm check:md` 绿且 `pnpm check:py` 锚点绊线绿

## 4. spec delta 与账本同步

- [x] 4.1 落地 `spec改既有requirement`：sync `specs/project-governance/spec.md` delta
      进主 spec「元规则 文档引用有效性机器闸门」——补基线口径句、清单非空报不适用即红句、
      三条新 Scenario（已提交改名删除仍被核对 / 清单非空却申报不适用即红 / 基线推不出时
      回退并出声），保留全部既有 Scenario。验证: `pnpm check:md` 绿
- [x] 4.2 落地 `账本同步`：`openspec/specs/lessons-learned/workflow.md` 第 382 行
      「须含 git diff --name-status HEAD 报出的每个 R/D 文件路径」改述为新基线口径。
      验证: `pnpm check:md` 绿
- [x] 4.3 落地 `新增LL117`：`openspec/specs/lessons-learned/workflow.md` 新增 LL-117
      （犯过=extract-node-bindings apply 期多次 commit 后 `引用归位` 空转；根因=基线取
      HEAD 而非 change 起点；规则=门禁 diff 基线 MUST 是 change 首提交父；复发检测=
      门禁报清单为空而 `git diff -M <基线>` 非空），`INDEX.md` 补一行。
      验证: `pnpm check:md` 绿

## 5. 收尾闸门

- [x] 5.1 `Plan/`：删除 `Plan/引用归位基线修复.md`（结论已入本 change），删后跑
      `pnpm check:md`。验证: `pnpm check:md` 绿
- [x] 5.2 `三态时效`：扫 `openspec/specs/` 全目录，对照本次改动产出更新/新增/退役三态
      时效结论留痕（project-governance 已改、lessons-learned 已改、无新增 spec、无退役
      spec）。验证: `pnpm check:md` 绿
- [x] 5.3 `旧名清零`：跑 `pnpm check`，门禁从基线 diff 机器推导退役清单并全仓 grep
      判卷，活文件残留旧名即红（完成记录：基线 diff 退役清单 = `Plan/引用归位基线修复.md`
      及其唯一 basename，全仓无活文件残留引用）。验证: `pnpm check` 绿
- [x] 5.4 `引用归位`：对基线 diff 报出的该清单里每个文件，grep 全仓 spec/文档描述其
      位置职责的散文并更新；完成 = `scripts/check_proposal.py` exit 0。
      （完成记录：基线 diff 该清单 = `Plan/引用归位基线修复.md`（删除项），全仓无描述其
      位置/职责的活散文引用）。验证: `pnpm check` 绿
- [x] 5.5 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，
      diff 文件集逐文件对上 tasks.md，硬伤清零。（review 记录：Standards—注释只写当前契约、
      无考古叙述（check_comments 绿）、命名沿用既有 `check_*` 家族；Spec—实现逐条对上
      已定裁决 16 条与 spec delta 三 Scenario；Lessons—LL-113 锚点绊线绿、LL-116 测试
      tmp_path 自建、LL-117 已入账本。diff 10 文件全映射 tasks：Plan→5.1、change 工件→propose、
      config.yaml→3.1、INDEX/workflow→4.2/4.3、governance spec→4.1、check_proposal+test→1.x/2.x，
      无越权文件。）验证: review 记录留痕
- [x] 5.6 `体检`：对被触碰文件全文只读体检（health-check spec apply 态），发现落 Plan/
      等点名，不阻塞。（体检记录：`check_proposal.py`/`test_check_proposal.py`/
      `config.yaml`/governance spec/账本 全文扫——注释只述当前契约，无 phase 标记、无
      "replaces/used to" 考古；`_change_baseline` docstring 的 "no longer matches" 述的是
      归档后运行态回退条件（非代码考古），`check_comments` 绿。无硬伤，无落 Plan 项。）
      验证: 体检记录留痕
- [x] 5.7 `迟到追加`：复查 proposal.md `## 已定裁决` 每个关键词的载体任务已打勾，未打勾即红。
      验证: `python3 scripts/check_proposal.py` 绿
- [x] 5.8 `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化
      所报 LAG，复跑至退出码 0。（完成记录：SUMMARY: 0 LAG，无升级项，退出码 0。）
      验证: `pnpm check:outdated` 绿
- [x] 5.9 `跳过归档体检`：本 change 归档时跳过 health-check spec archive 态体检（全项目
      存量扫描）；apply 态体检见 5.6，不受本裁决影响。

## 6. 两条闸门措辞消歧（迟到追加）

- [x] 6.1 落地 `清单专名化`：`openspec/config.yaml` 的 `引用归位` 段把"该清单"改称
      「搬动文件清单」、`旧名清零` 段沿用「退役清单」，两段各加一句交叉指针点明分工；
      `openspec/specs/project-governance/spec.md` 拆开两条共用的「退役清单」一词。
      MUST NOT 动 `（锚点 X）` 标记本身。验证: `pnpm check:md` 绿且 `pnpm check` 锚点绊线绿
- [x] 6.2 落地 `消歧受众`：确认消歧针对 agent apply 期执行串台（非人读重复），结论已记
      proposal.md `## 已定裁决`；两条闸门保持独立不合并（见 Non-goals）。验证: `pnpm check` 绿
