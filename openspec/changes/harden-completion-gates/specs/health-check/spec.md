# Spec Delta: health-check

## ADDED Requirements

### Requirement: 归档 commit 前置校验体检 findings

含 `openspec/changes/archive/` 目录移动的 commit，提交前钩子 MUST 校验该归档
change 的 `.findings/` 目录含体检任务的 findings 文件，且其正文含 archive 态
全部维度（①-⑤）的全名标题行与逐维结论行（"已查，无"是合法结论；维度集合与
标题口径唯一正文见 governance spec「元规则 任务完成须独立核验」的 `维度按态`
条款，本条不复述）——缺失即拒绝 commit，报错 MUST 附精确补救命令（跑哪个体检、
报告落哪），防智能体绕闸而非补做。本校验只查产物存在性与逐维标题计数（确定性
判据），MUST NOT 判定发现内容对错。「零发现不落 `Plan/体检-<日期>.md`」的既有
规则不受影响——零发现时 findings 正文逐维写"已查，无"，文件照样存在。

容差：存在性与标题计数闸门，无数值阈值；只作用于含归档移动的 commit，
普通 commit 零开销。

#### Scenario: 归档 commit 缺体检 findings 即拒

- **WHEN** 一个 commit 把 change 目录移入 `openspec/changes/archive/`，
  而该目录 `.findings/` 下无含全部维度标题行的 findings 文件
- **THEN** 提交前钩子拒绝该 commit，报错指明缺哪个 change 的体检报告并附
  补救命令——archive 态体检发生在所有在途闸门视野之外，本钩子是其唯一机械闸

#### Scenario: 零发现归档照常放行

- **WHEN** archive 态体检零发现，findings 正文逐维写"已查，无"且
  `verdict: approved`，`Plan/` 下无新体检文件
- **THEN** 钩子放行——零发现不落 Plan/ 文件的既有规则不因本校验改变

#### Scenario: 普通 commit 不触发本校验

- **WHEN** commit 的改动不含 `openspec/changes/archive/` 下的目录移动
- **THEN** 本校验直接通过，不产生额外检查开销
