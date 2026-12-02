# Paper KB Skill Consumption Map

This map defines which skills should consume the user-level paper KB and how to keep evidence boundaries explicit.

Default paper KB root:

```text
~/.codex/kg/paper-kg/
```

Default query:

```bash
paper-llm-wiki query "<question>" --json
```

## Strong Consumers

| Skill | Trigger | How to use the KB | Evidence boundary | Verification gate |
| --- | --- | --- | --- | --- |
| `agentirl-paper-query` | User asks AgenticRL paper, method, benchmark, SFT/RL, verifier reward, or Hugging Face paper-source questions | Query the compiled paper wiki first and convert `answer` fields into concise explanation | Paper-backed local KB evidence, not current web evidence | `paper-llm-wiki query "<question>" --json`; inspect `fallback_audit` |
| `paper-llm-wiki` | User asks to build, query, audit, or improve a paper/wiki knowledge base | Owns root layout, ontology, query feedback, audit, and consumer handoff | Owner of local paper/wiki knowledge compilation | `paper-llm-wiki audit --json` |

## Collaborative Consumers

| Skill | Trigger | How to use the KB | Evidence boundary | Verification gate |
| --- | --- | --- | --- | --- |
| `context-stack` | User needs concept graph, source stack, teachability gap, or paper-wiki quality improvement | Convert source stack and adversarial questions into paper-wiki ontology, query feedback, and eval assertions | Context model plus local paper KB prior | Output includes `Paper KB Route` or equivalent handoff |
| `self-improvement-cross-session` | Historical sessions mention paper/wiki workflow corrections or reusable guidance | Treat KB workflow history as guidance for future routing, not as proof of current state | Historical guidance only | Current file/CLI check still required |

## High-Value Candidate Consumers

| Skill | Trigger | How to use the KB | Evidence boundary | Verification gate |
| --- | --- | --- | --- | --- |
| `requirment-to-plan` | Requirement involves paper/domain/algorithm topics such as SFT, RL, AgenticRL, verifier rewards, trajectory data, benchmark transfer, or paper-backed methods | Run a read-only query during planning and use results for evidence summary, options, risks, and falsification signals | Plan-stage local paper/domain prior; not implementation evidence | Plan records command, verdict, impact, and confirmation gate remains intact |
| `code-exec` | Confirmed execution involves algorithm/research-heavy or skill-update work with paper-backed mechanisms | Use query results for skill routing, mechanism candidates, validation metrics, and `.task.md` evidence boundary | Confirmed-execution supporting evidence; never bypasses `requirment-to-plan` | `code-exec` validator and task verification record |
| `deep-research` | Multi-source research overlaps known paper KB topics | Query KB before public retrieval to seed prior, known papers, contradictions, and gaps | Local prior only; public citations still required | Report labels local KB prior separately from fresh citations |
| `research-workflow` | Structured research needs local paper/domain prior before search planning | Use KB result to shape sub-questions and verification queries | Local prior only | Research plan records query and boundary |
| `algorithm-training-review` | Training/RL review involves SFT, RL, reward, verifier, data, or benchmark transfer mechanisms | Map paper-backed mechanism candidates to current training artifacts and metrics | Paper-backed candidates plus current-run evidence | Review states which claims are paper-backed vs observed |
| `algorithm-rl-debug` | RLHF/GRPO/PPO/DPO/reward/verifier issues resemble known paper mechanisms | Use KB for failure patterns, reward/verifier ideas, and validation metrics | Paper-backed candidates plus rollout/reward evidence | Diagnosis maps candidates to current logs/configs |
| `algorithm-data-diagnosis` | Data quality, SFT data, leakage, labels, or distribution issues need paper-backed taxonomy | Use KB for known data problem taxonomy and validation metrics | Paper-backed taxonomy plus current dataset evidence | Diagnosis includes counts/examples from current data |
| `algorithm-eval-diagnosis` | Eval metric, benchmark drift, verifier, or solve-rate questions need paper-backed metric map | Use KB for benchmark/metric mechanism candidates | Paper-backed candidates plus current eval artifacts | Eval diagnosis separates harness/model/data evidence |

## Avoid By Default

Do not add a paper KB query to skills where the task is normally unrelated to paper/domain evidence:

- simple shell execution
- Feishu formatting and message sending
- local proxy repair
- generic Git workflows
- pure UI/product design without technical literature dependency

Only override this when the user explicitly asks for paper-backed evidence.

## Consumer Answer Shape

When answering "which skills can use the paper KB", include:

1. `Skill`
2. `Trigger`
3. `Default query`
4. `How to use the result`
5. `Evidence boundary`
6. `Verification gate`

Never present local paper KB output as current public evidence, current runtime evidence, or proof that a repository state is already true.
