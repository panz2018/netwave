# Spec Delta: project-governance

## MODIFIED Requirements

### Requirement: 铁律四 skrf 是 oracle 但主 CI 零 Python

scikit-rf 是数值权威，MUST 只出现在 `oracle/` 子项目内，各端主测试路径
（cargo test / pytest / vitest）MUST 零 skrf 依赖。golden 生成机制（生成脚本、
oracle uv 环境、CI golden job）当前未落地，属独立里程碑另立 change；本铁律
约束其落地后的形态：golden 数据 MUST NOT 提交进 git——由 oracle 在 CI 现算，
只活在 gitignore 的 `oracle/tmp/golden/`（阅后即焚）。skrf 版本 MUST 由 oracle
的 uv lock 钉死（lock 文件路径以承载它的设计文档为唯一真相源，本 spec 不复制
路径），升级 = 显式改 lock 的 PR。常驻文档 MUST NOT 把未落地的机制写成已交付
事实。CI 侧 job 编排与落地时序属 CI 机制，唯一正文见 `ci-matrix` spec
「主 CI 零 Python 运行时依赖」与 `oracle-harness` spec，本 spec 不重述。

#### Scenario: 主 CI 无 skrf

- **WHEN** 检查 `.github/workflows/ci.yml` 的 cargo test / pytest / vitest
  步骤
- **THEN** 无任何安装或调用 scikit-rf 的步骤（skrf 亦只出现在 oracle 阅卷
  步骤，各端步骤保持零 skrf）

#### Scenario: golden 不入库

- **WHEN** `git ls-files` 检查受版本控制的文件
- **THEN** 无任何 golden 数值 `.bin` 被跟踪；golden 只存在于
  `oracle/tmp/golden/`（gitignore）

#### Scenario: 未落地机制禁写已交付

- **WHEN** 检查常驻文档（spec、`Plan/`）中关于 golden 机制的表述
- **THEN** `gen_golden.py`、oracle uv 环境、CI golden job 等未落地项 MUST
  标注为未实施并指向其设计文档，MUST NOT 出现在"已交付/全绿"口径下
