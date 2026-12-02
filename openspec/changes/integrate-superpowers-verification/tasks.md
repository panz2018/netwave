# Tasks

- [x] 0.1 本 change 以 `integrate-superpowers-verification` 单目录承载全部拍板，不并入他处（`单change承载`） 验证: `test -f openspec/changes/integrate-superpowers-verification/proposal.md`
- [x] 0.2 实测 `worker.agent.md` 可被调起且真能改文件（关键假设先验证，破裂即停手报告）（`双代理核验`） 验证: none

## 1. check_tasks.py 闸门（red 先于 green）

- [x] 1.1 在 `scripts/tests/test_check_tasks.py` 加失败测试：`- [x]` 无对应 findings 文件即红（`每勾带findings` 载体） 验证: `uv run pytest --no-cov scripts/tests/test_check_tasks.py -k missing_findings`
- [x] 1.2 加失败测试：`- [x]` 的 `验证:` 命令复跑退出码非零即红（`闸门复跑退出码` 载体） 验证: `uv run pytest --no-cov scripts/tests/test_check_tasks.py -k nonzero_exit`
- [x] 1.3 加失败测试：findings verdict 非 approved 即红（`findings格式` 载体） 验证: `uv run pytest --no-cov scripts/tests/test_check_tasks.py -k verdict_rejected`
- [x] 1.4 加失败测试：`验证: none` 任务无 findings 仍红、有 findings 则跳过复跑（`判定任务豁免` 载体） 验证: `uv run pytest --no-cov scripts/tests/test_check_tasks.py -k verify_none`
- [x] 1.5 加失败测试：相同 `验证:` 命令跨多勾只复跑一次（`命令去重` 载体） 验证: `uv run pytest --no-cov scripts/tests/test_check_tasks.py -k dedup`
- [x] 1.6 加失败测试：change 目录出现 findings 以外的 reviewer 新增文件即红（`reviewer只写报告` 载体） 验证: `uv run pytest --no-cov scripts/tests/test_check_tasks.py -k reviewer_overwrite`
- [x] 1.7 加失败测试：`~/.claude/superpowers` 缺失时 SKIP skill 校验仍跑 findings/退出码校验（`superpowers两技能` 载体） 验证: `uv run pytest --no-cov scripts/tests/test_check_tasks.py -k skip_when_absent`
- [x] 1.8 实现 `scripts/check_tasks.py`：解析 tasks.md、命令去重复跑取退出码、核对 findings 存在与 verdict、reviewer 越界写检测、superpowers 缺失 SKIP，让 1.1-1.7 转绿（`check_tasks闸门`、`闸门复跑退出码`、`命令去重`） 验证: `uv run pytest --no-cov scripts/tests/test_check_tasks.py`
- [x] 1.9 把 `check_tasks.py` 接入 pre-commit hook 与 apply 末尾，确认不进 CI（`check_tasks闸门`） 验证: `python3 scripts/check_ci.py`

## 2. check_proposal.py 扩验证字段（red 先于 green）

- [x] 2.1 在 `scripts/tests/test_check_proposal.py` 加失败测试：tasks.md 某任务行缺 `验证:` 字段即红并指行号（`验证字段` 载体） 验证: `uv run pytest --no-cov scripts/tests/test_check_proposal.py -k missing_verify_field`
- [x] 2.2 加失败测试：`验证: none` 视为合法字段不报（`判定任务豁免`） 验证: `uv run pytest --no-cov scripts/tests/test_check_proposal.py -k verify_none_ok`
- [x] 2.3 实现 `check_proposal.py` 的验证字段校验，只扫在途 change，让 2.1-2.2 转绿（`check_proposal扩验`） 验证: `uv run pytest --no-cov scripts/tests/test_check_proposal.py`

## 3. 双代理定义文件

- [x] 3.1 建 `.github/agents/worker.agent.md`：`tools: [execute, edit, read]`，正文引用 verification-before-completion 判据（`双代理核验`、`agent文件入库`） 验证: `test -f .github/agents/worker.agent.md`
- [x] 3.2 建 `.github/agents/reviewer.agent.md`：`tools: [execute, edit, read]`，正文限定只写 findings、引用 subagent-driven-development 的三级严重度与 Out-of-Scope 判据（`reviewer只写报告`、`三级严重度`、`越界观察不阻塞`、`agent文件入库`） 验证: `test -f .github/agents/reviewer.agent.md`
- [x] 3.3 在 reviewer 定义与 governance delta 写定 5 轮修复循环上限（1-3 同 worker、4-5 fresh+更强模型、第 5 轮升级裁决）（`五级修复循环`） 验证: `grep -q '5' .github/agents/reviewer.agent.md`
- [x] 3.4 在 worker/reviewer 定义写定"任务执行期零 commit、reviewer 读 git diff HEAD"与"worker 不写任何报告文件"（`零commit核验`、`无worker报告`） 验证: `grep -q 'git diff HEAD' .github/agents/reviewer.agent.md`

## 4. superpowers 集成（机器级）

- [x] 4.1 克隆 superpowers 到 `~/.claude/superpowers` 并软链 verification-before-completion 与 subagent-driven-development 两 skill（`superpowers克隆`、`superpowers两技能`） 验证: `test -d ~/.claude/superpowers/skills/verification-before-completion`
- [x] 4.2 `scripts/versions/check_outdated.py` 的 `latest_version()` 加 git-clone 源类型，PROBES 加 superpowers 项（`git探针`） 验证: `uv run pytest --no-cov scripts/tests/versions/test_check_outdated.py -k git_clone`

## 5. spec 与流程同步

- [x] 5.1 governance delta 落「元规则 任务完成须独立核验」全部 Scenario（archive sync 入主 spec）（`双代理核验`、`验证字段`、`findings格式`） 验证: `test -f openspec/changes/integrate-superpowers-verification/specs/project-governance/spec.md`
- [x] 5.2 health-check delta 补"零发现/全豁免只汇报、不落 `Plan/` 空壳文件"及 Scenario（`零发现不落文件`） 验证: `test -f openspec/changes/integrate-superpowers-verification/specs/health-check/spec.md`
- [x] 5.3 `openspec/config.yaml` apply/archive guidance 引用双代理核验流程与两 skill 名（`双代理核验`、`superpowers两技能`） 验证: `grep -q 'check_tasks' openspec/config.yaml`
- [x] 5.4 删除空壳 `Plan/体检-2026-12-01-archive.md`（`删空壳体检档`） 验证: `test ! -f Plan/体检-2026-12-01-archive.md`

## 6. 收尾闸门与对账

- [x] 6.1 跑 `pnpm check` 全绿（含 check:meta、check_tasks 自检、旧名清零——本 change 无改名/移动，退役清单为空即放行）（`旧名清零`） 验证: `pnpm check`
- [x] 6.2 核对搬动文件清单——本 change 唯一删除 `Plan/体检-2026-12-01-archive.md`，全仓无指向它的散文引用需改；其余纯新增/内容修改无搬动（`引用归位`） 验证: none
- [x] 6.3 跑 `pnpm test` 全绿（含四端对拍） 验证: `pnpm test`
- [x] 6.4 按 governance spec「元规则 review 三轴」审实现 diff，逐文件对上 tasks.md（`三轴`） 验证: none
- [x] 6.5 对被触碰文件执行 health-check spec apply 态只读体检，逐维给结论（零发现按新 delta 只汇报不落文件）（`体检`） 验证: none
- [x] 6.6 复查 `## 已定裁决` 每关键词载体任务已打勾，未打勾即红（check_proposal 绿）（`迟到追加`） 验证: `python3 scripts/check_proposal.py`
- [x] 6.7 扫 `openspec/specs/` 全目录出三态时效：更新=project-governance、health-check（delta 待 sync）；新增=无；退役=无（`三态时效`） 验证: none
- [x] 6.8 本 change 在 Plan/ 无自建章节（结论直接落 spec delta），Plan/ 瘦身跳过 2026-12-01（`Plan/`） 验证: none
- [x] 6.9 跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化所报 LAG，复跑至 SUMMARY 0（`check:outdated`） 验证: `pnpm check:outdated`
