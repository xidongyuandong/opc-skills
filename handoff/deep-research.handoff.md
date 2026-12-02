# deep-research 数据源扩展与优化 交接

生成：2026-12-02 17:40　handoff_id：deep-research-20261202　性质：临时状态快照，非活动指令；接手前按"接手指引"核对现状。

## 0. 摘要
deep-research 技能的数据源已完成一轮实测盘点与扩充：新增来源登记表、UGC/银行卡/U 卡证据分级策略、Consensus 论文检索（REST 脚本 + MCP），228 项测试在脱敏副本上通过；但 OpenAlex/Semantic Scholar 无 key 被限流、多个社区站点直连不通、证据核验闭环未补齐，且"新增源是否真的提升调研质量"尚未做受控对比。下一步卡在需要使用者本人处理的 key、代理和额度确认上（见 P0）。

## 1. 需求
| 类型 | 内容 | 来源 | 状态 |
| --- | --- | --- | --- |
| 原始需求 | 分析 deep-research 技能的数据源是否存在认证失败等问题，并给出可补充的优质数据源 | 第 1 轮 | 用户提出 |
| 新增需求 | 重点领域：AI、论文、arXiv、编程、银行卡、U 卡、UGC 论坛有效信息，围绕这些方向丰富数据源 | 第 2 轮 | 用户确认 |
| 新增需求 | 加载所有可连接的数据源与插件以增强丰富度 | 第 3 轮 | 用户确认 |
| 新增需求 | 接入 Consensus（使用者已自行申请 API key，存放于本机私有环境文件）；随后要求加入 MCP 方式 | 第 4、5 轮 | 用户确认 |
| 新增需求 | 检索 Codex 历史会话，讲清 deep-research 的用法与逻辑 | 第 6 轮 | 用户确认 |
| 新增需求 | 基于分析给出优化方案与 TODO | 第 7 轮 | 用户确认 |
| 新增需求 | 将技能及其依赖提交到本公开仓库，并附本交接文档 | 第 8 轮 | 用户确认 |

## 2. 主题
扩充并加固 deep-research 的数据源层，并让"源是否可用、是否有效"可验证；范围：来源登记、证据分级、预检与回退、Consensus 接入、发布；非目标：重写研究流水线本身、承诺新增源已提升质量（未测）。

## 3. 进展
### 3.1 已完成（带证据）
- 实测盘点来源可达性（单次请求，仅反映网络可达，不代表内容质量）— 结果：arXiv、Crossref、HF Papers、Europe PMC、CORE、GitHub、HN、Stack Exchange 为 200；OpenAlex、Semantic Scholar 为 429（无 key 共用免费额度）；OpenReview 直连 403；Reddit、V2EX、linux.do 等直连不通；jina webfetch 返回 402（余额不足）。
- 新增 `reference/source-registry.md`（按 AI/论文、编程、银行卡与 U 卡、UGC 分类，含角色、路由、回退）与 `reference/ugc-card-evidence-policy.md`（G1–G5 证据分级，返佣内容排除）；`SKILL.md` 加载清单新增第 7、8 项；`scholarly-source-policy.md` 增加"直连失败走 Alexandria 并如实记录路由"。— 证据：入口检查 `check_entrypoint.py` 返回 pass。
- 安装 yt-dlp 2026.11.23（隔离安装）— 证据：`yt-dlp --version`。
- 新增 `scripts/consensus_search.py`：REST 实测 200，返回含 DOI 的论文；`page` 参数在当前套餐返回 403 `feature_not_allowed`（分页不可用），`year_min`、`study_types`、`page_size` 可用；脚本不输出密钥。
- 新增 `scripts/consensus_mcp_headers.py` 并以用户级配置添加 MCP 服务 `consensus`（请求头在连接时动态生成，配置文件内无密钥）— 证据：`claude mcp list` 显示 Connected；带 Bearer 的 `tools/list` 返回 5 个工具（search、create_thread、get_thread、add_to_thread、find_threads），无全文工具。
- 在脱敏副本上用 Python 3.11 运行测试 — 证据：`unittest discover` 共 228 项，全部 OK（约 127 秒）。
- 检索 Codex 历史并整理 deep-research 的用法、演化与边界（v2/v4 沿革、六路同题实测）。
- 将技能及依赖发布到本仓库：deep-research、paper-llm-wiki、firecrawl-recursive-site、read-wechat-articles、agent-reach（经脱敏，见 3.4）。

### 3.2 未完成（TODO）
P0 阻塞项，需使用者本人操作：
| 编号 | 做什么 | 验收 |
| --- | --- | --- |
| P0-1 | 轮换 Consensus key（见 3.4 的泄露说明），只改私有环境文件 | 新 key 下检索脚本返回 verified |
| P0-2 | 申请 OpenAlex、Semantic Scholar 免费 key，设为 `OPENALEX_API_KEY`、`S2_API_KEY` | 两个接口直连 200 |
| P0-3 | 提供代理路径，修复 Reddit、V2EX、linux.do、大额信用卡论坛、一亩三分地的直连 | 这些站点返回 200 |
| P0-4 | 在 consensus.app 账户页确认套餐与剩余月度额度（MCP 与 REST 共用额度池） | 得到额度数字 |
| P0-5 | 提供一份认可的网页版 Deep Research 成品报告及原始问题，作为同题对照基线 | 有对照基线 |

P1 源可用性预检：
| 编号 | 做什么 | 验收 |
| --- | --- | --- |
| P1-6 | 新增 `scripts/source_health.py`：对登记表每个源发最小探测，输出状态、HTTP 码、provider_code、时间戳，不输出密钥，兼容 Python 3.9 | 一条命令产出机器可读健康表 |
| P1-7 | 登记表状态列改为引用健康表最近结果，并标注"过期必须重测" | 登记表无手写状态数字 |
| P1-8 | `SKILL.md` 启动环节加入"检索前先跑健康检查，失败走登记的回退路由并在报告记录实际路由" | 回放直连失败场景，报告出现回退记录 |
| P1-9 | 给计费路由（Alexandria 的 Reddit/X、Consensus）在研究合同中加调用预算字段 | 超预算时停止并报告 |

P2 证据核验闭环：
| 编号 | 做什么 | 验收 |
| --- | --- | --- |
| P2-10 | 对真实报告完整跑通 `check_claim_coverage.py`，记录未支持项而非跳过 | 支持/不确定/矛盾计数与主张总数一致 |
| P2-11 | 论文类主张强制 DOI/arXiv 解析；Consensus 的 `takeaway` 在校验器中标为"不可作证据" | 校验器明确拒绝该字段 |
| P2-12 | 提取正文接近长度上限时要求补取关键段落或缩小结论 | 构造截断样例，校验器拦下 |
| P2-13 | 采集类任务输出"纳入集合/已采/失败/未采"四项覆盖分母 | 报告不再出现无分母的"已覆盖" |

P3 受控对比：
| 编号 | 做什么 | 验收 |
| --- | --- | --- |
| P3-14 | 固定 3 个题目（AI 论文综述、银行卡/U 卡、编程选型），各在新增源前/后配置下跑一次，同预算同评分标准 | 三组对照稿落盘 |
| P3-15 | 匿名双评阅，公布分差、评阅者数量与不确定性，不据小分差下结论 | 评分表含评阅者数 |
| P3-16 | 有 P0-5 基线则补网页版同题对照，否则明确标"未测" | 报告中为"已测"或"未测" |
| P3-17 | 对银行卡题引用逐条打 G1–G5 级并统计 G5 被排除比例 | 报告含分级表与排除清单 |

P4 治理与修复：
| 编号 | 做什么 | 验收 |
| --- | --- | --- |
| P4-18 | 本地历史检索脚本补充对 zstd 压缩会话的支持，并对齐 `--source` 选项与文档 | 能检索到较早的压缩会话 |
| P4-19 | 统一密钥读取函数并加单元测试，避免整行回显 | 读取路径有测试且输出不含值 |
| P4-20 | 为新增的两个 reference 文件和脚本补测试与 README | `tests/` 有对应用例且通过 |

执行顺序建议：先 P0-1；P1 与 P0-2/3/4 并行；P2 随后；P3 待 P0-3 打通代理后再跑，否则 UGC 题对照不公平；P4 可穿插。预算上限数值（P1-9）需使用者决定。以上均无工时估计。

### 3.3 未解决的问题与难点
| 问题 | 已做尝试与结果 | 后续方向 |
| --- | --- | --- |
| OpenAlex、Semantic Scholar 无 key 被限流 | 确认 429 且返回体要求 key；Alexandria 提供 Semantic Scholar、OpenReview 代跑路由可回退 | 申请 key（P0-2），回退路由按次计费，批量前设预算 |
| Reddit、V2EX、linux.do、大额信用卡论坛等直连不通 | 多站点返回 000/403 | 代理路径（P0-3）；Alexandria 的 reddit/x 路由可临时替代 |
| 小红书渠道不可用 | `mcporter` 未安装，登录态未验证 | 安装并验证登录后再列为正式来源 |
| Consensus 套餐档位未知 | 分页被拒，推断为低档；今日测试已消耗约 10 次额度 | P0-4 确认额度 |
| 默认 `python3` 为 3.10，`research_capabilities.py` 需 3.11+ | 用 `python3.11` 可运行 | 固定解释器或在脚本中给出明确报错 |
| 新增源对调研质量的实际收益未量化 | 仅做可达性与功能验证 | P3 受控对比 |

### 3.4 无效尝试（勿重复）
- 直接用默认请求头调用 Consensus REST — 部分请求被网关拒绝并表现为 403/429；加明确 User-Agent 后可用，且 `page` 参数才是套餐限制所在。读取错误体中的 `provider_code` 再判断是否为认证失败。
- 在 shell 中 `source` 含连字符变量名（`CONSENSUS-APIKEY`）— 不是合法标识符，无法导出；需按行解析。
- 用正则"遮蔽"后打印配置行来核对格式 — 遮蔽未生效，导致密钥明文出现在本地会话记录中（未写入任何文件或仓库）。后续核对请只输出长度或掩码后的前缀，并尽快轮换（P0-1）。
- `WebFetch` 直接抓 Consensus 文档 — 403；改用 Firecrawl 抓取可行。
- 用 `opencli arxiv search` 做相关性检索 — 排序较松，宜改用 `recent` 按分类或直接调用 arXiv API。
- 发布时为避免泄露，已在副本中去除本机绝对路径、内部域名及两个绑定内部需求文件的回放测试（依赖 paper-llm-wiki 的 `test_domain_*_replay.py`）；这两个测试在公开版本中不存在，属有意取舍而非遗漏。

## 4. 任务记录
| 字段 | 值 |
| --- | --- |
| 会话 ID | 908e25be-d4c6-439f-a934-38c828b1dcb9 |
| Agent / 版本 | claude-code（模型 Sonnet 5.5） |
| 会话文件 | 仅本机，已省略 |
| 压缩次数 | 0 |
| 用户轮次 / 时间跨度 | 9 / 2026-12-01T02:37Z 至 2026-12-02T09:33Z |
| 工作目录 | 仅本机，已省略 |
| 关键产物 | `deep-research` 技能下的 `reference/source-registry.md`、`reference/ugc-card-evidence-policy.md`、`scripts/consensus_search.py`、`scripts/consensus_mcp_headers.py`；`SKILL.md` 与 `reference/scholarly-source-policy.md` 的修改；本机用户级 MCP 配置新增 `consensus`（改动前已备份） |

## 5. 接手指引
- 授权与边界：未经使用者确认，不修改用户级配置、不安装新工具；任何输出不得包含密钥值；计费路由（Alexandria 的 Reddit/X、Consensus 的共用额度池）批量调用前先确认预算；合并到默认分支由使用者决定。
- 待决策：计费路由的单次研究预算上限（建议默认：先设一个小额上限并在报告中记录实际用量，由使用者定数值）；是否补充 `inner` 内部资料类来源（本公开仓库不含，需在私有环境另行配置）。
- 建议技能：`deep-research`、`tdd`（实现 P1-6 与 P4）、`handoff-task`。
- 前三步：① 轮换 Consensus key；② 配置 OpenAlex/Semantic Scholar key 并确认代理；③ 实现 `source_health.py`（P1-6）并让登记表引用其输出。
- 已知风险：登记表中的状态是 2026-12-01 的快照，使用前必须重测；Consensus 的 `takeaway` 是平台生成文字，不可作为证据引用，论文须先用 DOI 或 arXiv 核实；本交接文档中的"已验证"仅指文中所列命令与结果，未覆盖真实研究题上的端到端效果。
