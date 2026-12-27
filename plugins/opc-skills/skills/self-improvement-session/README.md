# self-improvement-session · 独立复盘包

显式调用才复盘。宿主负责理解会话和判断，Python 3.9+ 标准库负责分包、校验、统计与归档。无需 pip、其他 Skill、外部知识库或单独的模型 API。只有执行并行分析才需要宿主提供子智能体。完整插件中同级技能可按需参与。

## 安装与升级

解压后只放一份 self-improvement-session 目录，确保下一级直接是 SKILL.md。已通过插件启用同名技能时，请避免重复安装。重开会话后显式调用。

| 工具 | 用户级目录 | 调用 |
|---|---|---|
| [Codex](https://developers.openai.com/codex/skills/) | `~/.agents/skills/self-improvement-session` | `$self-improvement-session` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/self-improvement-session` | `/self-improvement-session` |
| [Cursor](https://cursor.com/docs/context/skills) | `~/.cursor/skills/self-improvement-session` | 从技能菜单选择或明确要求运行 |

Windows 的 ~ 代表用户主目录。用 py -3 代替 python3，建议启用 UTF-8 模式。先在新目录运行下方自检。升级时比较 manifest.json 的版本，先把旧版移动到技能扫描目录外作备份，再换入新版。回滚时移出新版并放回备份。勿覆盖自定义技能，个人配置放在包外。归档数据不随升级迁移。

## 离线试跑

在本目录执行。示例为空表导出，预览不会保存文件。全部测试使用临时目录。

```sh
python3 -B scripts/doctor.py
python3 -B scripts/reflection_flow.py templates/evidence.json
python3 -B scripts/evaluate_summary_quality.py templates/example.md --reflection-json templates/answers.json
python3 -B scripts/archive.py preview session templates/example.md
python3 -B -m unittest discover -s tests
```

试用提示词为“请用 self-improvement-session 复盘刚才的任务，只预览，列出证据、未验证项和下一次应改变的动作”。脚本不会自己发起模型调用。成功校验只代表结构与局部引用一致。样例不能证明真实改进。

## 可选增强

复制 config.example.json 到技能目录外。knowledge_query 指向可信的 query.py，接受 --query TERM --json。history_command 指向可信的历史工具，接受 TERM --format json --limit 5。相对路径按配置文件所在目录解析，空值关闭。不要填写账号或密钥。

```sh
python3 scripts/doctor.py --config CONFIG.json --slots 4
python3 scripts/adapters.py --config CONFIG.json knowledge TERM
python3 scripts/reflection_flow.py templates/evidence.json --slots 3
```

doctor 统计含主代理的总槽位，flow 只接收空闲子槽位。standalone 可独立工作，enhanced 表示存在可选查询入口，engineering 表示同级工程技能齐备。文件存在不证明能连接。适配器只预览参数，使用前核实目标、权限和数据范围。无法独立审查应披露，禁止把分包当作派工。

## 记录决定并回查（1.1.0 新增）

每次复盘以四项决定收尾：是否写知识库、是否改现有技能或角色、是否加全局规则、是否新建技能。确认后的改动可以留下回执和台账，下次出现同类问题时先回查。

```sh
python3 scripts/apply_receipt.py snapshot /绝对路径/SKILL.md --candidate 20260102-export-skill_agent_optimize --approval-quote "确认，按草稿修改" --approval-source "第 4 条用户消息"
# 按批准的草稿修改文件后
python3 scripts/apply_receipt.py finalize 回执路径 --test "验证命令"
python3 scripts/decision_ledger.py append --project demo --version 1 --decision-id 20260102-export-skill_agent_optimize --change "导出前先测空表" --terminal-state applied --source 复盘归档路径 --target /绝对路径/SKILL.md --receipt 回执路径
python3 scripts/decision_ledger.py search "空表导出" --project demo --version 1
python3 scripts/decision_ledger.py audit
```

- 批准原话要照抄用户的整句答复，只接受“确认”“确认，按草稿修改”“yes, apply it”这类简短的明确确认，可在后面写决定编号。其他说法一律拒绝，即使看上去是同意，也要请用户重新明确确认。
- 只有文件确实改变、验证命令全部成功，回执才会是 applied；没有这样的回执，台账不接受 applied。
- 命中旧决定只是线索，不等于问题复发；没命中也不等于新问题。台账不会自动宣称改进有效。
- 回执是未签名的本地文件，不能证明批准者身份或改动正确。备份含文件原文，不要对存放凭据的文件使用。

从 1.0.0 升级时直接替换技能目录，原有命令和归档不变。这些功能不使用时不会创建任何文件。

## 本地数据

只有明确复盘且允许归档时才用 archive.py write。默认写入当前用户 .codex 下的 session-summaries 或 case-summaries，可用 --root 自选目录。决策台账为同一根目录下的 sis-decisions.jsonl，回执和备份在 sis-apply-receipts。搜索限本工具命名的 Markdown。归档前人工脱敏，检测器只能识别部分明显模式。禁止将私人配置、摘要、账号及访问凭据打入分发包。行为变更先展示具体草稿，经用户确认再执行。
