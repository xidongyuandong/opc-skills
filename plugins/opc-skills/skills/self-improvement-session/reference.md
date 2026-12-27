# Self Improvement Session Reference

## Candidate routing

| Observation | Primary target | Why |
|---|---|---|
| One completed incident | case or task record | Describes what happened |
| Stable cross-task behavior requirement | rule or agent instructions | Governs future behavior |
| Reusable multi-step procedure | skill or workflow | Encodes execution decisions |
| Role-specific judgment or responsibility | role | Loaded for that task class |
| Stable user working preference | preference store | Describes the user, not system policy |
| Tool/environment fact | memory or repository context | Factual, not behavioral |
| Domain knowledge entry | knowledge base | Should be retrievable as knowledge |
| Deterministic acceptance condition | regression test or guard | Automatically proves a contract |
| Output-quality judgment with labels | evaluator | Requires calibration evidence |

Choose one authoritative target per business meaning. Cross-reference adjacent assets instead of copying full bodies.

## Repeated-correction root-cause table

| Root cause | Evidence | Earlier prevention |
|---|---|---|
| Requirement coverage gap | user adds missing goal/scope/acceptance | requirement coverage matrix |
| Evidence gap | conclusion preceded source inspection | evidence-first probe |
| Planning gap | Todo omitted a necessary change or validation | Todo-to-patch and gate mapping |
| Execution drift | implementation leaves confirmed scope | diff-to-plan review |
| Verification gap | tests cover structure but not behavior | proof-boundary checklist |
| Truth-source gap | facts split across conflicting files | single-source audit |
| Persistence gap | same correction recurs across tasks | confirmed rule/skill/role delta |

## Behavior candidate template

```markdown
### <candidate name>
- Evidence:
- Confidence:
- Terminal state:
- Proposed target:
- Proposed patch:
- Why this target:
- Rejected adjacent targets:
- Expected upside:
- Possible downside:
- Validation:
- Rollback:
- Confirmation required:
```

## Workflow candidate template

```markdown
### Workflow: <name>
- Trigger:
- Applicable:
- Not applicable:
- Input truth sources:
- Steps:
- Decision points:
- Validation gates:
- Failure recovery:
- Rollback:
- Proposed target:
- Why not only a case/rule/evaluator:
- Terminal state:
```

## Evidence reference template

```yaml
evidence_refs:
  - id: EVIDENCE-001
    source_system: local_file | command_output | issue | task_record | session_index
    relation: primary | related | mentioned | unknown
    path: <sanitized absolute path, repository-relative path, or TBD>
    locator: <heading, line, command, or search terms>
    proves: <claim supported>
    current_verification: verified | required | blocked-with-reason
```

Avoid storing credentials, private keys, cookies, authorization headers, or unnecessary personal data. Prefer references and sanitized summaries over raw transcript copies.

## Bad-case template

```markdown
### Wrong trigger
What request incorrectly activated which workflow?

### Why it was wrong
What intent, evidence, or boundary was missed?

### Correct route
What should the first action and validation gate be next time?
```

## Decision card template

```markdown
### Decision card
| decision_id | decision key | decision | source | change next time | evidence | search for duplicates | target | terminal_state | receipt or next action |
|---|---|---|---|---|---|---|---|---|---|
| - | kb_sediment | no | question 1 | - | existing entry already covers it | knowledge base searched for "empty export" | - | no-action | - |
| 20260102-export-skill_agent_optimize | skill_agent_optimize | yes | question 2 | test an empty list before exporting | test_empty_export failed | no export skill checks empty input | /abs/path/export/SKILL.md | needs-user-confirmation | wait for confirmation |
```

Use one row per independent change. Leave the id empty for `no`. State a reason for every `no`.

## Evaluation decision template

```markdown
### Evaluation readiness
- Deterministic checks:
- Traces:
- Human labels:
- Metrics:
- Judge prompt/config:
- Calibration evidence:
- Decision: deterministic-regression | error-analysis | evaluator-audit | judge-calibration | no-action | blocked-with-reason
- What improvement may be inferred:
- What must not be inferred:
```

## Portable reflection

#### Socratic Counter-Question Bank

每条初答至少选一个反问并给出回答；回答不了就降级（`novelty=unverified`、`symptom-only` 或 `blocked-with-reason`）。

- `valuable_new_knowledge`：
  - 知识库真的没有吗？用什么检索、命中了什么？（`python3 scripts/archive.py search "<关键词>"`、当前 `.task.md`、case summary）
  - 它是本任务特有的事实，还是能迁移到下一个同类任务的规律？
  - 如果下次没有这条知识，会在哪一步出错、多花多少轮？
- `error_then_fixed`：
  - 第一次为什么会错：属于「根因分类表」中的哪一类？
  - 是谁发现的错误（自检 / 测试 / 用户）？如果是用户，哪个检查本应先发现？
  - 修正后，是否有回归或门禁能防止再犯？没有的话，修正就只是一次性的。
- `human_correction_and_fix`：
  - 用户为什么不得不说这句话？之前哪个判断没对齐？
  - 这个解法只对本任务有效，还是一条原则？原则应写到哪一层？
  - 下次在用户开口前，哪个前置动作能先做到？
- `missing_skill_workflow`：
  - 这个技能组合以前出现过几次？证据是什么？只出现一次就不构成工作流。
  - 现有 skill 是否已经覆盖，只是没被路由到？如果是，问题出在路由而不是缺 skill。
  - 新建工作流的收益是否大于多一个 skill 的维护成本？

##### 增强题库（Q13–Q42）

上面四组各三问按原顺序对应 Q1–Q12。以下十个维度为原四类初答提供追问角度，按信号选题，沿用逐题模板。信号只用于显式启动后的选题。证据须能定位到原始输入、观察或操作结果，落点指修正结论的去向。涉及行为资产时只提草稿，展示具体差异并等待用户确认。禁止读写记忆存储。

**需求理解**

- Q13. 用户希望在什么场景下看到什么变化，交付物能让他完成哪一步？
  触发信号为交付后仍追问价值。证据取用户原话与实际操作结果。落点为目标与验收场景。
- Q14. 哪条未经核实的假设让我们漏掉了对象、范围或例外？
  触发信号为中途补充限制。证据取首次需求与纠偏原文。落点为假设清单，区分遗漏与新增要求。
- Q15. 哪项信息在提问前就能从已获授权的材料中取得？
  触发信号为用户重复提供信息。证据取当时可见的材料位置与查询记录。落点为下次前置查询。

**方案最优性**

- Q16. 只用决策当时已知的信息重新选择，哪项依据足以改变原选择？
  触发信号为途中改道。证据取决策时间线与当时可用条件。落点为重选条件。
- Q17. 哪个可行替代方案被过早排除，在相同验收条件下会怎样表现？
  触发信号为只试一种路径。证据取同输入对照或明确的不可行条件。落点为方案比较及待测项。
- Q18. 去掉哪一层复杂度仍能满足需求，保留它具体防住了什么失败？
  触发信号为新增抽象或多重兜底。证据取依赖关系与失败样例。落点为简化或保留理由。

**第一性原理**

- Q19. 缺少哪个条件会使用户目标必然无法实现？
  触发信号为把流程完成当作成功。证据取缺失条件时的失败记录。落点为必要条件与验收断言。
- Q20. 哪些限制来自用户、平台或真实依赖，哪些只是沿用旧做法？
  触发信号为无依据地等待或拒绝。证据取明确条款与实际依赖。落点为约束来源及适用范围。
- Q21. 保留授权、安全和验收要求后，输入到结果之间最短的可行路径是什么？
  触发信号为多次中转。证据取各步骤的输入、输出和消费者。落点为最小执行步骤。

**知识库利用**

- Q22. 决策前已有哪条知识覆盖本题，它适用于当前版本和产品吗？
  触发信号为声称首次发现。证据取授权知识库查询、命中位置与版本。落点为新颖性判断。
- Q23. 已有知识为何未被采用，问题出在检索、访问、时效还是适用性？
  触发信号为事后找到现成答案。证据取原查询和命中条目差异。落点为检索或内容修正候选。
- Q24. 如果提前使用该条知识，能避免哪一次具体返工？
  触发信号为重复试错。证据取失败步骤与条目中的对应操作。落点为前置检查及待验证收益。

**Skill 利用**

- Q25. 哪个已有 Skill 覆盖了所需能力，还缺哪一步？
  触发信号为拟新建技能。证据取现有技能正文与实际任务步骤。落点为复用或补缺候选。
- Q26. 应命中的 Skill 在哪个路由判断被漏掉，哪个反例能防止扩大误触发？
  触发信号为人工指定后才切换。证据取原请求、入口描述和实际选择。落点为路由正反例。
- Q27. 组合多个 Skill 时，前一步的哪个输出能被下一步直接验收？
  触发信号为反复转交或重做。证据取交接产物与接收条件。落点为工作流分工和失败回退。

**验收有效性**

- Q28. 哪次观察直接证明用户在目标入口得到了预期结果？
  触发信号为只有中间产物。证据取目标入口的输入与最终输出。落点为业务验收结论或缺口。
- Q29. 验证环境与目标环境有哪些差异可能改变结论？
  触发信号为跨环境推断。证据取版本、配置及数据来源对照。落点为结论边界与复验条件。
- Q30. 若原故障仍存在，现有检查还能通过吗？
  触发信号为检查通过但用户仍失败。证据取故障样本及断言结果。落点为能识别假阳性的负例。

**执行效率**

- Q31. 哪一步没有改变后续决策或产物，删除后会损失什么保障？
  触发信号为重复读取或生成。证据取调用记录与结果用途。落点为可省步骤及保留条件。
- Q32. 哪些步骤可独立验收并行执行，哪些共享写入必须串行？
  触发信号为长时间等待。证据取依赖、写入范围与耗时记录。落点为执行顺序和责任边界。
- Q33. 达到同一质量要求时，哪项调用、重试或人工处理占用最多成本？
  触发信号为耗时或费用异常。证据取实际用量、计时和人工轮次。落点为成本优化优先级，缺失数据记未知。

**反事实**

- Q34. 若用户没有纠偏，原路径会交付什么，哪个检查本可提前发现偏差？
  触发信号为用户首次发现错误。证据取纠偏前产物与检查范围。落点为自主发现问题的检查点。
- Q35. 若移除缓存、偶然输入或人工补救，成功还能复现吗？
  触发信号为单次成功或结果波动。证据取受控重试记录。落点为可复现条件，未复测时保留假设。
- Q36. 只改变一个边界条件，结论最先在哪个样本上失效？
  触发信号为从单例推广。证据取相邻正反样本与差异。落点为适用边界和例外。

**沉淀价值**

- Q37. 下次遇到哪个信号，候选经验会让执行者改变哪项具体决策？
  触发信号为建议只有口号。证据取原决策与拟替换动作。落点为沉淀决策卡中的预期行为。
- Q38. 用同一任务对照有无这条经验，怎样判断它带来净收益？
  触发信号为宣称有效。证据取同条件任务的结果、成本与副作用。落点为对照评测或待验证假设。
- Q39. 哪项变化会使这条经验过时，届时如何识别并停止沿用？
  触发信号为依赖版本或临时限制。证据取版本约束和失效样例。落点为失效条件与复核动作。

**系统进化**

- Q40. 同类问题再次发生时，原防复发措施在哪一步没有生效？
  触发信号为相同根因复现。证据取既有措施与本次执行轨迹。落点为遗漏、未执行或无效的修正候选。
- Q41. 能解决问题的最小责任层级是什么，扩大范围会误伤哪些任务？
  触发信号为从单次个案推导全局规则。证据取受影响场景和不适用反例。落点为责任人及最小变更范围。
- Q42. 新措施会与哪条现有规则冲突，出现什么信号时应回滚到哪里？
  触发信号为多个入口约束同一行为。证据取现有真源、拟议差异和变更前版本。落点为冲突处置与回滚点。

##### 独立挑战规范与十个审查反问（不计入 42 问）

审查者先依据原始需求、可核验产物和失败记录独立判断，再对照初答。针对影响决策的结论，记录被挑战的主张、最强反例或替代解释、证据位置、结论是否改变及原因。自评、重复转述和工具成功状态均不能单独证明业务结果。无法独立核实时记录缺失证据与原因，不得把自查称为独立验收。沿用原有轮次与授权边界，审查意见不构成写入许可。

1. 哪句用户原话最可能推翻当前对目标的解释？
2. 哪个关键判断缺少当时就能获得的依据？
3. 同一份证据还支持哪种解释，怎样区分两者？
4. 哪个更简单的方案能在相同约束下达标？
5. 已有知识或技能能否覆盖拟新增的内容？
6. 哪个已知失败样本会被当前验收误判为成功？
7. 去掉人工补救后，哪个环节最先暴露问题？
8. 收益是否来自样本、环境或投入变化，如何排除？
9. 哪类任务会因照搬这条经验而变差？
10. 若挑战成立，哪项结论应撤回，哪项变更应暂停或回滚？

### 根因分类表

**统一枚举（唯一定义）**：本表是本 skill 所有“根因 / 为什么出错 / 为什么多轮输入”分类的唯一定义；Socratic `error_then_fixed`、Reasoning Comparison、Human Intervention Analysis、Supervised Learning 等处只引用本表的根因名，不再各自列枚举。每行的“下次前置动作”同时是 `Next-Time Improvement` / `Next-Time Autonomy Contract` 的默认取值来源。

评审时必须至少选一个主因，允许多因并存，但要标出 `⭐ 主因`：

| 根因类型 | 判定信号 | 下次前置动作 |
|---|---|---|
| 需求抽取漏项 | 主需求已有任务段、`feedback`、说明、验收，但未进入初始 checklist | 先做“主需求块 -> 侧文件 -> 验收”的覆盖矩阵 |
| 用户连续输入未升级 | 用户后续多次补充目标/约束/验证要求，但没有形成 open-loop checklist | 每条用户输入进入 `open-loop`，final 前逐项核销 |
| 数据/证据缺失 | 需要后台页面、截图、接口响应、官方规则、真机现象，但只做推断 | 先抓证据或明确阻塞，禁止用经验替代验证 |
| 官方/行业规则缺失 | 平台审核、合规、支付、隐私等问题只审本地代码 | 先查官方规则，再做代码审计和实现 |
| Plan 覆盖不足 | Plan 没覆盖反馈问题、回归面、非目标、平台差异 | Plan 阶段加入覆盖矩阵与回归面 |
| 处理思路偏差 | 数据齐全，但判断方式错了（例如沿用旧习惯、把表象当根因、没读原文就假设格式） | 先读原文 / 先做反例检查，再下结论 |
| 执行策略偏差 | 已确认目标被局部任务牵引，未回到总目标验收 | 维护总任务 checklist，每个阶段结束回扫 |
| 验证不足 | 代码改动已做但缺单测、构建、真机、后台配置验证 | 按风险设置测试/构建/人工验证门禁 |
| 文档真源未闭环 | 代码或回答覆盖了问题，但 `.requirment/.plan/.task` 未同步 | final 前检查需求侧文件是否反映最新事实 |
| 行为影响层未沉淀 | 同类漏项可能复发，但只写了事实 case | 提出 rule/role/skill/reference 草稿，确认后落盘 |
