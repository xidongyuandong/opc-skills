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

## 本地数据

只有明确复盘且允许归档时才用 archive.py write。默认写入当前用户 .codex 下的 session-summaries 或 case-summaries，可用 --root 自选目录。搜索限本工具命名的 Markdown。归档前人工脱敏，检测器只能识别部分明显模式。禁止将私人配置、摘要、账号及访问凭据打入分发包。行为变更先展示具体草稿，经用户确认再执行。
