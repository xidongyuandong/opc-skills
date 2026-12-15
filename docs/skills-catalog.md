# opc-skills Skills Catalog

This catalog summarizes the packaged skills under the legacy-compatible `plugins/opc-skills/skills` path. The source of truth for each workflow remains that skill's `SKILL.md`; this file is the marketplace-level discovery view.

## Catalog Rules

- Every packaged skill directory must contain `SKILL.md`.
- Every packaged skill should appear in this catalog exactly once.
- Default sync is controlled by `plugins/opc-skills/scripts/sync-skills.sh`.
- Opt-in skills may be packaged without being active on target machines by default.
- Compatibility aliases should route to the maintained parent workflow instead of duplicating behavior.

## Packaged Skills

Only these entries are available in this public snapshot. This table and both README skill links are checked against the actual directories.

| Skill | Default sync | Purpose |
|---|---:|---|
| `agent-reach` | No | Search and read content across many platforms; provide a platform and keywords or a link; some channels need your own login or proxy setup. |
| `clash-verge-add-static-ip` | No | Self-contained static-IP subscription workflow: detect/install Clash Verge, collect inputs, build and register a region-named subscription, then verify refresh and exit behavior. |
| `code-exec` | No | Executes an already confirmed Plan/Todo through scoped implementation, regression checks, review, and evidence closeout. |
| `deep-research` | No | Multi-source research with citation tracking, evidence persistence and claim-level checks; provide a question and scope, get a cited report and source registry. |
| `engineer-router` | No | Route tasks with explicit project/workspace context. |
| `firecrawl-recursive-site` | No | Bounded site crawl for topic-relevant pages with a coverage ledger; provide a topic, direction and seed URL, get included, missed and failed lists. |
| `fix-issues-switch-codex-login-method` | No | Preview or switch the model provider recorded in local unarchived Codex sessions (rollout first line plus SQLite index) to the current `config.toml` `model_provider`, so old sessions stop using the previous provider after a login-method change; same-byte-length guard, per-session commit, re-preview verification. |
| `opc-skills` | Yes | Maintain this local Codex marketplace pack, including skills, AGENTS templates, hooks, install scripts and validation. |
| `multi-agent-decomposition` | No | Convert tasks and existing skills into a validated dependency graph and generate per-agent work packets. |
| `multi-agent-orchestrator` | No | Coordinate dependency waves, file ownership and acceptance. |
| `paper-llm-wiki` | No | Compile papers and technical documents into a maintainable wiki that keeps contradictions and tradeoffs; provide a corpus, get a queryable, lint-checked wiki. |
| `read-wechat-articles` | No | Read and save WeChat Official Account articles with source receipts; provide article links, get Markdown, original HTML and metadata. |
| `requirement-to-plan` | No | Converts ambiguous or document-driven requirements into one evidence-based, confirmation-gated Plan/Todo. |
| `self-improvement-session` | No | Archives factual retrospectives and drafts reusable behavior improvements while requiring confirmation for behavior-changing assets. |
| `ssh-to-socks5` | No | Deploy, verify or troubleshoot a directly reachable server-side SOCKS5 service over authorized SSH (Dante/PAM credentials, fixed-exit acceptance, listener and autostart checks), with a read-only positive/negative probe. |

## Historical Catalog (not packaged)

These inherited names are preserved for context, not installation. The former default-sync values below are historical and do not prove these files are included.

| Skill | Historical default sync | Historical purpose |
|---|---:|---|
| `agent-memory-mcp` | No | Packages a Codex-adapted persistent memory MCP server and install helper. Opt-in because enabling it writes target-local MCP configuration. |
| `algorithm-agent-trace-analysis` | Yes | Analyze agent trajectories, tool calls, JSONL traces, max-turn failures, protocol issues and agent evaluation logs. |
| `algorithm-data-diagnosis` | Yes | Diagnose ML/LLM training and evaluation data quality, schema, labels, leakage, drift and malformed samples. |
| `algorithm-engineer-workflow` | Yes | Top-level algorithm engineering workflow across data, training, TensorBoard, checkpoints, evaluation, RL and model quality. |
| `algorithm-eval-closure` | Yes | Close algorithm evaluation loops by reviewing entrypoints, logs, verifier status, issue resolution and next improvement plans. |
| `algorithm-eval-diagnosis` | Yes | Diagnose model or agent evaluation failures, solve/pass-rate regression, benchmark drift and scoring issues. |
| `algorithm-rl-debug` | Yes | Debug RLHF, GRPO, PPO, DPO, reward functions, rollouts, KL, advantages and verifier rewards. |
| `algorithm-tensorboard-analysis` | Yes | Analyze TensorBoard event files and training curves such as loss, reward, KL, learning rate and convergence health. |
| `algorithm-training-debug` | Yes | Debug training failures, fine-tuning scripts, optimizer/config issues, checkpoint handling, OOM, NaN and reproducibility. |
| `algorithm-training-review` | Yes | Review training workflows, scripts, TensorBoard metrics, checkpoints, reward functions, RL logs and improvement plans. |
| `auto-issue` | No | Create, update, or draft GitLab issues from user-provided context or current repository facts. |
| `c250` | No | Operate container250 through local wrappers and support c250-specific Codex sync or remote execution workflows. |
| `codex-hook` | Yes | Focused single-hook creation, modification, validation and troubleshooting for Codex hook scripts/config. |
| `codex-hooks` | Yes | Main workflow for Codex hook design, installation, migration, validation and troubleshooting. |
| `codex-remote-container` | Yes | Configure and operate Codex inside remote Docker/devcontainer environments. |
| `codex-ssh-remote-config` | Yes | Configure Codex SSH remote usage, remote Codex home, login state, network and sandbox setup. |
| `continuous-agent-loop` | Yes | Run long-running or continuous agent tasks with loop selection, checkpoints, recovery controls and handoff boundaries. |
| `continuous-learning-v2` | Yes | Instinct-based session learning with confidence scoring and project-scoped learning candidates. |
| `enterprise-agent-ops` | Yes | Operate long-lived agent workloads with observability, security boundaries, rollout controls and lifecycle management. |
| `kg-code` | No | Build and query multi-repository code knowledge graphs for architecture lookup and impact analysis. |
| `self-improving-agent` | Yes | Compatibility alias for older self-improvement usage; route substantive work through `session-self-improvement`. |
| `session-self-improvement` | Yes | Review a session or idea to decide whether to update rules, AGENTS, memory, skills or docs. |
| `session-self-improvement-eval` | Yes | Evaluate whether a completed self-improvement run produced high-quality summaries, docs and final reporting. |
| `task2opc` | No | Summarize the current Codex session into a structured task report and push it to the configured report repository. |
| `twin-agent-owner` | Yes | Maintain OPC twin-agent evolution artifacts, goals, decision memory and persona-oriented summaries. |

## Default Sync Notes

The inherited sync script may list skills absent from this snapshot; an entry in its defaults is not proof of availability. Inspect the Packaged Skills table before choosing what to install. Historical opt-in decisions included:

- `agent-memory-mcp`: target-local MCP config and dependencies.
- `auto-issue`: GitLab side effects.
- `c250`: remote/container-specific workflow.
- `kg-code`: larger code graph build/query surface.
- `task2opc`: marketplace-local application source of truth.

If a new skill is added to the pack, update this catalog and decide separately whether default sync is justified.

## Naming

All runtime identifiers use `opc`: the `opc-skills` registration name and maintenance skill, the `task2opc` application, and the `OPC_*` / `TASK2OPC_*` environment variables. See the README section on runtime names for upgrade steps.

## 可选的多智能体协作

- [engineer-router](../plugins/opc-skills/skills/engineer-router/SKILL.md)：通用职责路由和显式工作区上下文。
- [multi-agent-orchestrator](../plugins/opc-skills/skills/multi-agent-orchestrator/SKILL.md)：依赖波次、文件冲突控制与验收。
- 现有 requirement-to-plan 与 code-exec 共用交接说明和唯一可配置模型策略。
- [配置四技能协作包](multi-agent-setup.md)。说明与 Markdown 产物默认使用简体中文。
