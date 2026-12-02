#!/usr/bin/env python3
"""Paper LLM Wiki query helper.

This helper gives paper-wiki queries the same operational shape as kg-code:
static ontology, query-intent routing, layer-aware retrieval, and fallback audit.
It intentionally uses deterministic Markdown/JSONL indexing first; vector search
can be added later without changing the user-facing contract.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


ONTOLOGY_VERSION = "paper-llm-wiki-ontology-v2"
DEFAULT_ROOT = Path.home() / ".codex" / "kg" / "paper-kg"

ONTOLOGY = {
    "version": ONTOLOGY_VERSION,
    "node_types": [
        "PaperCorpus",
        "Paper",
        "RawSource",
        "PaperIR",
        "TopicSynthesis",
        "WikiPage",
        "MetaControl",
        "OntologyConcept",
        "TerminologyAlias",
        "Claim",
        "EvidenceExcerpt",
        "Benchmark",
        "Method",
        "Contradiction",
        "Tradeoff",
        "SourceManifest",
        "DomainSource",
        "DomainKnowledgeIR",
        "ApplicabilityRecord",
        "ScenarioCase",
        "QueryAnswer",
        "QueryIntent",
        "FallbackSearch",
    ],
    "edge_types": [
        {"type": "contains", "from": "PaperCorpus", "to": "Paper"},
        {"type": "compiled_to", "from": "RawSource", "to": "PaperIR"},
        {"type": "grouped_into", "from": "PaperIR", "to": "TopicSynthesis"},
        {"type": "summarized_by", "from": "TopicSynthesis", "to": "WikiPage"},
        {"type": "governed_by", "from": "PaperCorpus", "to": "MetaControl"},
        {"type": "supports", "from": "EvidenceExcerpt", "to": "Claim"},
        {"type": "uses_method", "from": "Paper", "to": "Method"},
        {"type": "evaluates_on", "from": "Paper", "to": "Benchmark"},
        {"type": "conflicts_with", "from": "Claim", "to": "Claim"},
        {"type": "has_tradeoff", "from": "Method", "to": "Tradeoff"},
        {"type": "answers", "from": "QueryAnswer", "to": "QueryIntent"},
    ],
}

LAYER_DEFS = {
    "query_index": {
        "artifact_paths": ["query_index.jsonl"],
        "purpose": "machine-readable paper, topic, method, benchmark, evidence, and path index",
    },
    "ir": {
        "artifact_paths": ["ir/*.md"],
        "purpose": "paper-level structured evidence and source backreferences",
    },
    "synthesis": {
        "artifact_paths": ["synthesis/*.md"],
        "purpose": "topic-level source maps, patterns, contradictions, and gaps",
    },
    "wiki": {
        "artifact_paths": ["wiki/*.md", "index.md"],
        "purpose": "reader-facing navigation and topic pages",
    },
    "queries": {
        "artifact_paths": ["queries/*.md"],
        "purpose": "durable answers for high-value queries with source paths",
    },
    "meta": {
        "artifact_paths": ["meta/*.md"],
        "purpose": "ontology, terminology, contradictions, causal links, and tradeoff controls",
    },
    "raw": {
        "artifact_paths": ["raw/*.md"],
        "purpose": "immutable source pointers or raw converted paper text",
    },
    "file-scan": {
        "artifact_paths": [],
        "purpose": "scoped fallback over wiki Markdown when query_index is missing or incomplete",
    },
}

QUERY_INTENTS = {
    "paper_lookup": {
        "label": "PaperLookup",
        "preferred_layers": ["query_index", "ir", "wiki"],
        "keywords": ["paper", "论文", "title", "作者", "year", "年份", "哪篇"],
    },
    "topic_synthesis": {
        "label": "TopicSynthesis",
        "preferred_layers": ["query_index", "synthesis", "wiki", "meta"],
        "keywords": ["topic", "主题", "综述", "总结", "synthesis", "方向", "pattern"],
    },
    "method_compare": {
        "label": "MethodCompare",
        "preferred_layers": ["query_index", "synthesis", "ir", "meta"],
        "keywords": ["method", "方法", "compare", "对比", "grpo", "ppo", "self-play", "verifier", "reward", "rl"],
    },
    "stage_mapping": {
        "label": "StageMapping",
        "preferred_layers": ["query_index", "queries", "synthesis", "ir", "meta"],
        "keywords": ["sft", "fine-tuning", "fine tuning", "instruction tuning", "post-training", "训练阶段"],
    },
    "metric_mapping": {
        "label": "MetricMapping",
        "preferred_layers": ["query_index", "queries", "synthesis", "ir", "meta"],
        "keywords": ["metric", "metrics", "指标", "评测指标", "accuracy", "resolve rate", "success rate", "verifier"],
    },
    "proxy_gap_analysis": {
        "label": "ProxyGapAnalysis",
        "preferred_layers": ["query_index", "queries", "synthesis", "ir", "meta"],
        "keywords": ["不一定", "mismatch", "proxy", "gap", "accuracy", "training effect", "训练效果", "稳定性"],
    },
    "sft_optimization_strategy": {
        "label": "SftOptimizationStrategy",
        "preferred_layers": ["query_index", "queries", "synthesis", "ir", "meta"],
        "keywords": ["优化策略", "增强", "rl的训练效果", "训练效果", "response", "范式", "trajectory", "tool-use", "verifier", "冷启动"],
    },
    "sft_data_problem_solution": {
        "label": "SftDataProblemSolution",
        "preferred_layers": ["query_index", "queries", "synthesis", "meta", "ir"],
        "keywords": [
            "数据问题",
            "数据质量",
            "数据",
            "用什么方法解决",
            "解决方法",
            "trajectory",
            "filtering",
            "process supervision",
            "verifier",
            "leakage",
            "hard eval",
            "step_mask",
            "loss_weight",
        ],
    },
    "sft_data_taxonomy_conflict": {
        "label": "SftDataTaxonomyConflict",
        "preferred_layers": ["query_index", "queries", "synthesis", "meta", "ir"],
        "keywords": [
            "多少类型",
            "数据类型",
            "处理方法归类",
            "归类",
            "互斥",
            "冲突",
            "取舍",
            "route",
            "decision logic",
            "taxonomy",
            "conflict",
            "trajectory",
            "process supervision",
            "filtering",
            "leakage",
        ],
    },
    "engineering_problem_analysis": {
        "label": "EngineeringProblemAnalysis",
        "preferred_layers": ["query_index", "queries", "synthesis", "meta", "ir"],
        "keywords": [
            "工程",
            "落地",
            "问题",
            "还有哪些问题",
            "如何优化",
            "怎么解决",
            "训练链路",
            "数据质量",
            "代码模块",
            "验证指标",
            "loss_weight",
            "step_mask",
            "mergekey",
            "leakage",
            "hard eval",
        ],
    },
    "domain_fact_lookup": {
        "label": "DomainFactLookup",
        "preferred_layers": ["query_index", "ir", "synthesis", "wiki"],
        "keywords": ["规范", "配置", "事实", "知识库", "来源", "批次"],
    },
    "applicability_conflict": {
        "label": "ApplicabilityConflict",
        "preferred_layers": ["query_index", "ir", "synthesis", "meta"],
        "keywords": ["适用范围", "适用", "冲突", "过期", "有效期", "限制"],
    },
    "scenario_validation": {
        "label": "ScenarioValidation",
        "preferred_layers": ["query_index", "queries", "ir", "synthesis"],
        "keywords": ["场景验证", "场景", "回归", "scenario", "验证"],
    },
    "association_provenance": {
        "label": "AssociationProvenance",
        "preferred_layers": ["query_index", "queries", "ir", "meta"],
        "keywords": ["provenance", "association", "discovery source", "validation source", "direct-api", "html-discovered-api-validated", "证据强弱", "关联来源"],
    },
    "benchmark_mapping": {
        "label": "BenchmarkMapping",
        "preferred_layers": ["query_index", "synthesis", "ir", "wiki"],
        "keywords": ["benchmark", "swe-bench", "terminalbench", "testcase", "apr", "评测", "基准"],
    },
    "evidence_trace": {
        "label": "EvidenceTrace",
        "preferred_layers": ["query_index", "ir", "raw", "synthesis"],
        "keywords": ["evidence", "证据", "依据", "source", "来源", "trace", "引用", "backreference"],
    },
    "contradiction_gap": {
        "label": "ContradictionGap",
        "preferred_layers": ["meta", "synthesis", "query_index", "ir"],
        "keywords": ["contradiction", "冲突", "gap", "缺口", "不确定", "limitation", "tradeoff", "权衡"],
    },
    "ontology_term": {
        "label": "OntologyTerm",
        "preferred_layers": ["meta", "query_index", "synthesis"],
        "keywords": ["ontology", "本体", "term", "术语", "alias", "概念", "定义"],
    },
}

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "that",
    "this",
    "what",
    "which",
    "paper",
    "papers",
    "query",
    "wiki",
}

SOURCE_ALIASES = {
    "arxiv": "arxiv",
    "awesome-rl-for-agents": "awesome-rl-for-agents",
    "awesome rl for agents": "awesome-rl-for-agents",
    "feishu": "feishu-doc",
    "feishu-doc": "feishu-doc",
    "huggingface": "huggingface-papers",
    "huggingface papers": "huggingface-papers",
    "hf papers": "huggingface-papers",
    "hf paper": "huggingface-papers",
    "飞书": "feishu-doc",
}

TOPIC_ALIASES = {
    "agenticrl": "AgenticRL",
    "agentic rl": "AgenticRL",
    "swe-bench": "SWE-bench",
    "swebench": "SWE-bench",
    "terminalbench": "TerminalBench",
    "terminal-bench": "TerminalBench",
    "testcase": "TestCase",
    "test case": "TestCase",
    "apr": "APR",
}

STAGE_ALIASES = {
    "sft": "sft",
    "supervised fine-tuning": "sft",
    "fine-tuning": "sft",
    "fine tuning": "sft",
    "instruction tuning": "sft",
    "post-training": "sft",
    "post training": "sft",
    "rl": "rl",
    "reinforcement learning": "rl",
    "reward model": "rm",
}

METRIC_ALIASES = {
    "accuracy": "accuracy",
    "准确率": "accuracy",
    "success rate": "success rate",
    "成功率": "success rate",
    "resolve rate": "resolve rate",
    "解决率": "resolve rate",
    "verifier": "verifier pass rate",
    "judge": "verifier pass rate",
    "reward stability": "reward stability",
    "稳定性": "reward stability",
    "trajectory": "trajectory quality",
    "progress attribution": "trajectory quality",
}

GAP_ALIASES = {
    "不一定": "accuracy-vs-rl-outcome mismatch",
    "mismatch": "accuracy-vs-rl-outcome mismatch",
    "proxy": "accuracy-vs-rl-outcome mismatch",
    "gap": "accuracy-vs-rl-outcome mismatch",
    "训练效果": "accuracy-vs-rl-outcome mismatch",
    "reward variance": "reward-stability-vs-final-performance",
    "stability": "reward-stability-vs-final-performance",
    "variance": "reward-stability-vs-final-performance",
    "verifier": "verifier-vs-final-outcome mismatch",
    "stepwise": "sparse-reward-vs-task-success",
}

SUPERVISION_SIGNAL_ALIASES = {
    "step_mask": "process mask",
    "loss_weight": "weighted supervision",
    "verifier": "verifier feedback",
    "reward": "reward signal",
    "execution feedback": "execution feedback",
    "tool feedback": "tool feedback",
    "trajectory": "trajectory label",
    "process supervision": "process supervision",
}

DATA_QUALITY_ALIASES = {
    "filter": "filtering",
    "过滤": "filtering",
    "dedup": "deduplication",
    "去重": "deduplication",
    "leakage": "leakage control",
    "泄漏": "leakage control",
    "hard eval": "hard eval",
    "trajectory": "trajectory split",
    "failed": "failure masking",
    "失败": "failure masking",
    "mergekey": "task-key grouping",
}

ENGINEERING_HOOK_ALIASES = {
    "dataset": "dataset construction",
    "数据": "dataset construction",
    "trainer": "trainer loss",
    "loss": "trainer loss",
    "eval": "eval harness",
    "评测": "eval harness",
    "verifier": "verifier",
    "reward": "reward model",
    "sampling": "sampling policy",
    "trajectory": "trajectory processing",
}

ENGINEERING_ACTIONS = [
    {
        "problem": "SFT 只看 loss/accuracy，无法证明 agentic 行为提升",
        "triggers": ["sft", "accuracy", "loss", "metric", "指标", "评测", "trajectory"],
        "paper_mechanism": "Agentic SFT/RL 论文强调 trajectory quality、tool-use correctness、verifier pass rate、reward stability 和 downstream task success。",
        "engineering_action": "把诊断和训练后评测扩展为 agentic metrics，而不是只报告 validation loss。",
        "target": "diagnose_sft_dataset.py / eval harness / task report",
        "validation": "输出 trajectory quality、tool-use correctness proxy、verifier pass rate、hard eval success 等指标。",
    },
    {
        "problem": "loss_weight 只存在于数据中，但没有进入优化目标",
        "triggers": ["loss_weight", "weight", "weighted", "reward", "反馈", "权重"],
        "paper_mechanism": "加权监督、reward shaping、verifier/feedback 机制只有进入 loss 或 sampling policy 才会改变训练。",
        "engineering_action": "修改 trainer loss 消费 token-level loss_weights，并增加最小单测。",
        "target": "fsdp_sft_trainer.py / agent_sft_trainer.py",
        "validation": "同一 logits/labels 下不同 loss_weights 产生不同 loss 或梯度。",
    },
    {
        "problem": "失败轨迹直接混训会把错误行为也纳入模仿目标",
        "triggers": ["failed", "失败", "trajectory", "step_mask", "feedback", "mask"],
        "paper_mechanism": "过程监督和 rich feedback 论文支持把失败转成 step-level mask、feedback response 或 hard-eval，而不是无差别 imitation。",
        "engineering_action": "构造 success-only、feedback-masked、hard-eval 三类数据 split。",
        "target": "build_sft_quality_splits.py / restore_sft_supervision_fields.py",
        "validation": "每个 split 有独立 stats；failed/nan 不再和普通 eval 混淆。",
    },
    {
        "problem": "缺少任务键会削弱泛化和泄漏评估",
        "triggers": ["mergekey", "task_key", "leakage", "泛化", "generalization", "transfer"],
        "paper_mechanism": "跨域泛化和 benchmark transfer 证据要求按任务族、环境或问题类型检查泛化，而不是只看随机 split。",
        "engineering_action": "派生 derived_task_key，并做 train/eval leakage audit 和 per-key badcase 分析。",
        "target": "restore_sft_supervision_fields.py / audit_sft_train_eval_leakage.py",
        "validation": "derived_task_key 覆盖率为 100%，shared key count 和泄漏样本可追踪。",
    },
    {
        "problem": "SFT warm-start 与后续 RL 效果之间缺少桥接评估",
        "triggers": ["rl", "warm-start", "冷启动", "训练效果", "downstream", "agentic"],
        "paper_mechanism": "AgenticRL 论文把 SFT 视为更好初始策略，最终仍要通过 RL 有效轨迹比例、reward stability 和任务成功率验证。",
        "engineering_action": "增加 SFT-before/after 的 hard eval 和 RL cold-start proxy 对比。",
        "target": "eval harness / training report",
        "validation": "记录有效轨迹比例、verifier pass、resolve/success rate 和 reward stability。",
    },
]

ASSOCIATION_ALIASES = {
    "direct-api": "direct-api",
    "html-discovered-api-validated": "html-discovered-api-validated",
    "html discovered": "html-discovered-api-validated",
    "api validated": "html-discovered-api-validated",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows) + "\n",
        encoding="utf-8",
    )


def domain_profile(root: Path) -> bool:
    return (root / "meta" / "profile.json").is_file()


def domain_manifest(root: Path) -> dict[str, dict[str, Any]]:
    if not domain_profile(root):
        return {}
    path = root / "source_manifest.jsonl"
    if not path.exists():
        return {}
    rows = {}
    for line in read_text(path).splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        source_id = str(row.get("source_id", ""))
        raw_path = str(row.get("raw_path", ""))
        if source_id and raw_path.startswith("raw/") and not any(marker in raw_path.lower() for marker in (".ssh", "credentials", "secrets", "tokens", "auth.json", ".env")):
            rows[source_id] = row
    return rows


def allowed_domain_path(root: Path, rel: str, manifest: dict[str, dict[str, Any]]) -> bool:
    if not domain_profile(root):
        return True
    if rel.startswith("raw/"):
        return any(row.get("raw_path") == rel for row in manifest.values())
    return not any(marker in rel.lower() for marker in (".ssh", "credentials", "secrets", "tokens", "auth.json", ".env"))


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text
    raw = text[4:end]
    body = text[end + 5 :]
    meta: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip()
    return meta, body


def section(text: str, heading: str) -> str:
    pattern = re.compile(rf"^##\s+{re.escape(heading)}\s*$", re.I | re.M)
    match = pattern.search(text)
    if not match:
        return ""
    start = match.end()
    next_match = re.search(r"^##\s+", text[start:], re.M)
    end = start + next_match.start() if next_match else len(text)
    return text[start:end].strip()


def section_at_level(text: str, heading: str, level: int) -> str:
    marker = "#" * level
    pattern = re.compile(rf"^{re.escape(marker)}\s+{re.escape(heading)}\s*$", re.I | re.M)
    match = pattern.search(text)
    if not match:
        return ""
    start = match.end()
    next_match = re.search(rf"^{re.escape(marker)}\s+", text[start:], re.M)
    end = start + next_match.start() if next_match else len(text)
    return text[start:end].strip()


def clean(value: str, limit: int = 1200) -> str:
    value = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 \2", value or "")
    value = re.sub(r"\s+", " ", value).strip()
    return value[:limit]


def list_values(value: str) -> list[str]:
    if not value or value.lower() in {"not found", "not stated", "n/a"}:
        return []
    return [part.strip(" -`") for part in re.split(r"[,;|]", value) if part.strip(" -`")]


def field_values(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return list_values(value) or ([value.strip()] if value.strip() else [])
    if value is None:
        return []
    text = str(value).strip()
    return [text] if text else []


def extract_terms(text: str) -> list[str]:
    terms: list[str] = []
    for pattern in [
        r"\b[A-Z][A-Za-z0-9_.+-]{2,}\b",
        r"\b(?:SWE-bench|TerminalBench|TestCase|AgenticRL|APR|GRPO|PPO|RL|verifier|reward|self-play)\b",
    ]:
        terms.extend(re.findall(pattern, text, re.I))
    seen = set()
    out = []
    for term in terms:
        key = term.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(term)
    return out[:40]


def infer_methods(text: str) -> list[str]:
    keys = [
        "GRPO",
        "PPO",
        "policy optimization",
        "self-play",
        "verifier",
        "verifiable reward",
        "execution feedback",
        "trajectory",
        "distillation",
        "context compression",
        "tree search",
        "unit test generation",
    ]
    lower = text.lower()
    return [key for key in keys if key.lower() in lower]


def infer_benchmarks(text: str) -> list[str]:
    keys = ["SWE-bench", "TerminalBench", "TestCase", "APR", "UnitTest", "MT-Bench", "Chatbot Arena"]
    lower = text.lower()
    return [key for key in keys if key.lower() in lower]


def infer_alias_values(text: str, aliases: dict[str, str]) -> list[str]:
    lower = text.lower()
    values = []
    for alias, value in aliases.items():
        if alias.lower() in lower and value not in values:
            values.append(value)
    return values


def infer_supervision_signals(text: str) -> list[str]:
    return infer_alias_values(text, SUPERVISION_SIGNAL_ALIASES)


def infer_data_quality_implications(text: str) -> list[str]:
    return infer_alias_values(text, DATA_QUALITY_ALIASES)


def infer_engineering_hooks(text: str) -> list[str]:
    return infer_alias_values(text, ENGINEERING_HOOK_ALIASES)


def tokens(query: str) -> list[str]:
    result = []
    for token in re.findall(r"[\w.+-]+|[\u4e00-\u9fff]+", query.lower()):
        if len(token) < 2 or token in STOPWORDS:
            continue
        result.append(token)
    return result


def classify_intent(query: str) -> str:
    q = query.lower()
    if any(marker in q for marker in ["场景验证", "场景", "回归", "scenario"]):
        return "scenario_validation"
    if any(marker in q for marker in ["适用范围", "适用", "冲突", "过期", "有效期"]):
        return "applicability_conflict"
    if any(marker in q for marker in ["知识库", "来源追溯", "来源", "批次", "规范", "配置"]):
        return "domain_fact_lookup"
    if ("sft" in q or "fine-tuning" in q or "post-training" in q) and any(
        marker in q
        for marker in [
            "多少类型",
            "数据类型",
            "处理方法归类",
            "按照数据类型",
            "互斥",
            "呼出",
            "取舍",
            "冲突",
        ]
    ):
        return "sft_data_taxonomy_conflict"
    if ("sft" in q or "fine-tuning" in q or "post-training" in q) and any(
        marker in q
        for marker in [
            "数据都存在什么问题",
            "数据存在什么问题",
            "数据有什么问题",
            "数据问题",
            "数据质量",
            "用什么方法解决",
            "用什么方法",
            "解决这些数据",
        ]
    ):
        return "sft_data_problem_solution"
    if any(
        marker in q
        for marker in [
            "工程落地",
            "工程问题",
            "还有哪些问题",
            "如何优化",
            "怎么解决",
            "训练链路",
            "数据质量",
            "代码模块",
            "验证指标",
            "loss_weight",
            "step_mask",
            "mergekey",
            "leakage",
            "hard eval",
        ]
    ):
        return "engineering_problem_analysis"
    if any(marker in q for marker in ["证据路径", "evidence trace", "source trace", "回溯", "trace", "依据路径"]):
        return "evidence_trace"
    if any(marker in q for marker in ["provenance", "association strength", "discovery source", "validation source", "direct-api", "html-discovered-api-validated", "证据强弱", "关联来源"]):
        return "association_provenance"
    if "huggingface" in q or "hf " in q:
        return "paper_lookup"
    if ("sft" in q or "fine-tuning" in q or "post-training" in q) and any(marker in q for marker in ["优化策略", "增强", "范式", "response"]):
        return "sft_optimization_strategy"
    if any(marker in q for marker in ["不一定", "mismatch", "proxy", "gap", "训练效果"]) and ("sft" in q or "accuracy" in q or "准确率" in q):
        return "proxy_gap_analysis"
    if ("sft" in q or "fine-tuning" in q or "post-training" in q) and any(marker in q for marker in ["最新", "latest", "哪些工作", "work"]):
        return "stage_mapping"
    if any(marker in q for marker in ["评测指标", "指标", "metrics", "metric"]) and ("sft" in q or "agentic" in q):
        return "metric_mapping"
    if any(marker in q for marker in ["哪些论文", "哪篇论文", "which papers", "which paper"]):
        return "paper_lookup"
    scores = {}
    for name, spec in QUERY_INTENTS.items():
        scores[name] = sum(1 for keyword in spec["keywords"] if keyword.lower() in q)
    best, score = max(scores.items(), key=lambda item: item[1])
    return best if score > 0 else "topic_synthesis"


def norm_url(url: str) -> str:
    url = (url or "").strip()
    url = url.replace("/pdf/", "/abs/") if "arxiv.org/pdf/" in url else url
    url = url.replace("/html/", "/abs/") if "arxiv.org/html/" in url else url
    url = url.removesuffix(".pdf")
    url = url.replace("/abs//", "/abs/")
    return re.sub(r"v\d+$", "", url.rstrip("/"))


def arxiv_id(url: str) -> str:
    match = re.search(r"arxiv\.org/(?:abs|html|pdf)/(\d{4}\.\d{4,5})(?:v\d+)?", url or "", re.I)
    return match.group(1) if match else ""


def doi_id(url: str) -> str:
    match = re.search(r"doi\.org/([^/?#]+/[^/?#]+)", url or "", re.I)
    return match.group(1).lower() if match else ""


def canonical_paper_key(link: str, title: str) -> str:
    aid = arxiv_id(link)
    if aid:
        return f"arxiv:{aid}"
    doi = doi_id(link)
    if doi:
        return f"doi:{doi}"
    normalized = norm_url(link)
    if normalized:
        return f"url:{normalized}"
    title_key = re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")
    return f"title:{title_key or 'unknown'}"


def title_key(title: str, year: str = "") -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")
    suffix = f":{year}" if year else ""
    return f"title:{normalized or 'unknown'}{suffix}"


def available_layers(root: Path) -> list[str]:
    layers = []
    if (root / "query_index.jsonl").is_file():
        layers.append("query_index")
    for layer in ["ir", "synthesis", "wiki", "queries", "meta", "raw"]:
        if (root / layer).is_dir() and any((root / layer).glob("*.md")):
            layers.append(layer)
    return layers


def build_query_plan(root: Path, intent: str) -> dict[str, Any]:
    available = available_layers(root)
    preferred = QUERY_INTENTS[intent]["preferred_layers"]
    planned = [layer for layer in preferred if layer in available]
    if not planned:
        planned = ["file-scan"]
    return {
        "preferred_layers": preferred,
        "available_layers": available,
        "planned_layers": planned,
        "missing_preferred_layers": [layer for layer in preferred if layer not in available],
    }


def build_index(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    manifest = domain_manifest(root)
    for path in sorted((root / "ir").glob("*.md")):
        text = read_text(path)
        meta, body = parse_frontmatter(text)
        title = meta.get("title") or re.sub(r"^#\s+", "", body.splitlines()[0]).strip() if body else path.stem
        terminology = section(body, "Terminology")
        topics = []
        training_stages = []
        paper_roles = []
        evaluation_metrics = []
        proxy_gap_signals = []
        for line in terminology.splitlines():
            lowered = line.lower()
            if lowered.startswith("- topics:"):
                topics = list_values(line.split(":", 1)[1])
            elif lowered.startswith("- training stages:"):
                training_stages = list_values(line.split(":", 1)[1])
            elif lowered.startswith("- paper roles:"):
                paper_roles = list_values(line.split(":", 1)[1])
            elif lowered.startswith("- evaluation metrics:"):
                evaluation_metrics = list_values(line.split(":", 1)[1])
            elif lowered.startswith("- proxy gap signals:"):
                proxy_gap_signals = list_values(line.split(":", 1)[1])
        source_refs = section(body, "Source Backreferences")
        raw_rel = meta.get("raw_path", "").strip()
        if domain_profile(root) and (meta.get("source_id", "") not in manifest or manifest[meta.get("source_id", "")].get("raw_path") != raw_rel):
            continue
        source_id = meta.get("source_id", "")
        source_type = ""
        source_title = ""
        source_url = ""
        paper_link = ""
        hf_paper_url = ""
        hf_link_kind = ""
        hf_repo_id = ""
        canonical_public_paper_url = ""
        hf_metadata_source = ""
        hf_resource_source = ""
        hf_resource_fallback_reason = ""
        hf_resource_discovery_source = ""
        hf_resource_validation_source = ""
        hf_resource_association_strength = ""
        linked_resources = []
        if raw_rel:
            raw_path = (root / raw_rel).resolve() if raw_rel.startswith("raw/") else (path.parent / raw_rel).resolve()
            if raw_path.exists():
                raw_meta, raw_body = parse_frontmatter(read_text(raw_path))
                source_id = raw_meta.get("source_id", "") or source_id
                source_type = raw_meta.get("source_type", "") or source_type
                for line in raw_body.splitlines():
                    lowered = line.lower()
                    if lowered.startswith("- metadata status:"):
                        meta["metadata_status"] = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- download status:"):
                        meta["download_status"] = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- local source path:"):
                        meta["local_source_path"] = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- hugging face paper url:"):
                        hf_paper_url = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- hugging face link kind:"):
                        hf_link_kind = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- hugging face repo id:"):
                        hf_repo_id = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- canonical public paper url:"):
                        canonical_public_paper_url = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- hugging face metadata source:"):
                        hf_metadata_source = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- hugging face resource source:"):
                        hf_resource_source = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- hugging face resource fallback reason:"):
                        hf_resource_fallback_reason = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- hugging face resource discovery source:"):
                        hf_resource_discovery_source = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- hugging face resource validation source:"):
                        hf_resource_validation_source = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- hugging face resource association strength:"):
                        hf_resource_association_strength = line.split(":", 1)[1].strip()
                    elif lowered.startswith("- hugging face linked resources:"):
                        resource_text = line.split(":", 1)[1].strip()
                        if resource_text and resource_text != "N/A":
                            linked_resources = [part.strip() for part in resource_text.split(";") if part.strip()]
        for line in source_refs.splitlines():
            lowered = line.lower()
            if "source url:" in lowered:
                source_url = line.split(":", 1)[1].strip()
            elif "source title:" in lowered:
                source_title = line.split(":", 1)[1].strip()
            elif "paper link:" in lowered:
                paper_link = line.split(":", 1)[1].strip()
            elif "hugging face paper url:" in lowered:
                hf_paper_url = line.split(":", 1)[1].strip()
            elif "canonical public paper url:" in lowered:
                canonical_public_paper_url = line.split(":", 1)[1].strip()
        if not source_id:
            if "feishu.cn" in source_url:
                source_id = "feishu-doc"
            elif "github.com/Necolizer/awesome-rl-for-agents" in source_url:
                source_id = "awesome-rl-for-agents"
            elif hf_paper_url and hf_paper_url.startswith("https://huggingface.co/papers/"):
                source_id = "huggingface-papers"
            elif source_title == "arxiv" or "firecrawl-" in source_refs:
                source_id = "arxiv"
        haystack = "\n".join(
            [title, body, source_refs, source_id, source_title, source_url, paper_link, hf_paper_url, hf_link_kind, hf_repo_id, canonical_public_paper_url, " ".join(linked_resources)]
        )
        rows.append(
            {
                "id": path.stem,
                "canonical_paper_key": canonical_paper_key(paper_link, title),
                "title_key": title_key(title, meta.get("year", "")),
                "type": "paper_ir",
                "layer": "ir",
                "path": str(path.relative_to(root)),
                "title": clean(title, 240),
                "authors": list_values(meta.get("authors", "")),
                "year": meta.get("year", ""),
                "topic_group": meta.get("topic_group", ""),
                "topics": topics,
                "training_stage": training_stages or list_values(meta.get("training_stage", "")),
                "paper_role": paper_roles or list_values(meta.get("paper_role", "")),
                "evaluation_metrics": evaluation_metrics,
                "proxy_gap_signals": proxy_gap_signals,
                "source_id": source_id,
                "source_type": source_type,
                "source_title": clean(source_title, 240),
                "source_url": source_url,
                "paper_link": paper_link,
                "hf_paper_url": hf_paper_url,
                "hf_link_kind": [] if not hf_link_kind or hf_link_kind in {"N/A", "Not stated"} else [hf_link_kind],
                "hf_repo_id": [] if not hf_repo_id or hf_repo_id in {"N/A", "Not stated"} else [hf_repo_id],
                "canonical_public_paper_url": canonical_public_paper_url,
                "hf_metadata_source": "" if hf_metadata_source in {"N/A", "Not stated"} else hf_metadata_source,
                "hf_resource_source": "" if hf_resource_source in {"N/A", "Not stated"} else hf_resource_source,
                "hf_resource_fallback_reason": "" if hf_resource_fallback_reason in {"N/A", "Not stated"} else hf_resource_fallback_reason,
                "hf_resource_discovery_source": "" if hf_resource_discovery_source in {"N/A", "Not stated"} else hf_resource_discovery_source,
                "hf_resource_validation_source": "" if hf_resource_validation_source in {"N/A", "Not stated"} else hf_resource_validation_source,
                "hf_resource_association_strength": "" if hf_resource_association_strength in {"N/A", "Not stated"} else hf_resource_association_strength,
                "linked_resources": linked_resources,
                "metadata_status": meta.get("metadata_status", ""),
                "download_status": meta.get("download_status", ""),
                "local_source_path": meta.get("local_source_path", ""),
                "methods": infer_methods(haystack),
                "benchmarks": infer_benchmarks(haystack),
                "supervision_signals": infer_supervision_signals(haystack),
                "data_quality_implications": infer_data_quality_implications(haystack),
                "engineering_hooks": infer_engineering_hooks(haystack),
                "terms": extract_terms(haystack),
                "evidence_excerpt": clean(section(body, "Core Problem"), 900),
                "limitations": clean(section(body, "Limitations"), 600),
                "source_backreferences": clean(source_refs, 800),
                "profile": "domain" if domain_profile(root) else "paper",
                "evidence_tier": meta.get("evidence_tier", ""),
                "applicability": meta.get("applicability", ""),
                "valid_from": meta.get("valid_from", ""),
                "valid_until": meta.get("valid_until", ""),
                "freshness_status": meta.get("freshness_status", ""),
                "conflict_status": meta.get("conflict_status", ""),
                "batch_id": meta.get("batch_id", ""),
                "search_text": clean(
                    "\n".join(
                        [
                            haystack,
                            " ".join(training_stages),
                            " ".join(paper_roles),
                            " ".join(evaluation_metrics),
                    " ".join(proxy_gap_signals),
                    " ".join(infer_supervision_signals(haystack)),
                    " ".join(infer_data_quality_implications(haystack)),
                    " ".join(infer_engineering_hooks(haystack)),
                    hf_paper_url,
                            " ".join(linked_resources),
                            canonical_public_paper_url,
                            hf_metadata_source,
                            hf_resource_source,
                            hf_resource_fallback_reason,
                            hf_resource_discovery_source,
                            hf_resource_validation_source,
                            hf_resource_association_strength,
                        ]
                    ),
                    4000,
                ),
            }
        )

    for layer in ["synthesis", "wiki", "queries", "meta"]:
        base = root / layer
        if not base.exists():
            continue
        for path in sorted(base.glob("*.md")):
            if not allowed_domain_path(root, str(path.relative_to(root)), manifest):
                continue
            text = read_text(path)
            meta, body = parse_frontmatter(text)
            title = meta.get("title") or meta.get("topic") or re.sub(r"^#\s+", "", body.splitlines()[0]).strip() if body else path.stem
            rows.append(
                {
                    "id": f"{layer}:{path.stem}",
                    "type": layer,
                    "layer": layer,
                    "path": str(path.relative_to(root)),
                    "title": clean(title, 240),
                    "topic_group": meta.get("topic", meta.get("title", "")),
                    "topics": [meta.get("topic", "")] if meta.get("topic") else [],
                    "training_stage": list_values(meta.get("training_stage", "")),
                    "paper_role": list_values(meta.get("paper_role", "")),
                    "evaluation_metrics": list_values(meta.get("evaluation_metrics", "")),
                    "proxy_gap_signals": list_values(meta.get("proxy_gap_signals", "")),
                    "hf_link_kind": list_values(meta.get("hf_link_kind", "")),
                    "hf_repo_id": list_values(meta.get("hf_repo_id", "")),
                    "hf_resource_association_strength": meta.get("hf_resource_association_strength", ""),
                    "hf_resource_discovery_source": meta.get("hf_resource_discovery_source", ""),
                    "hf_resource_validation_source": meta.get("hf_resource_validation_source", ""),
                    "linked_resources": [],
                    "methods": infer_methods(text),
                    "benchmarks": infer_benchmarks(text),
                    "supervision_signals": infer_supervision_signals(text),
                    "data_quality_implications": infer_data_quality_implications(text),
                    "engineering_hooks": infer_engineering_hooks(text),
                    "terms": extract_terms(text),
                    "evidence_excerpt": clean(body, 900),
                    "search_text": clean(text, 4000),
                    "profile": "domain" if domain_profile(root) else "paper",
                }
            )
    write_jsonl(root / "query_index.jsonl", rows)
    return rows


def query_source_constraints(query: str) -> list[str]:
    q = query.lower()
    hits = []
    for alias, source_id in SOURCE_ALIASES.items():
        if alias in q and source_id not in hits:
            hits.append(source_id)
    return hits


def query_topic_constraints(query: str) -> list[str]:
    q = query.lower()
    hits = []
    for alias, topic in TOPIC_ALIASES.items():
        if alias in q and topic not in hits:
            hits.append(topic)
    return hits


def query_benchmark_constraints(query: str) -> list[str]:
    hits = []
    for benchmark in infer_benchmarks(query):
        if benchmark not in hits:
            hits.append(benchmark)
    return hits


def query_stage_constraints(query: str) -> list[str]:
    q = query.lower()
    hits = []
    for alias, stage in STAGE_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", q) if re.fullmatch(r"[a-z0-9 -]+", alias) else alias in q:
            if stage not in hits:
                hits.append(stage)
    return hits


def query_metric_constraints(query: str) -> list[str]:
    q = query.lower()
    hits = []
    for alias, metric in METRIC_ALIASES.items():
        if alias in q and metric not in hits:
            hits.append(metric)
    return hits


def query_gap_constraints(query: str) -> list[str]:
    q = query.lower()
    hits = []
    for alias, signal in GAP_ALIASES.items():
        if alias in q and signal not in hits:
            hits.append(signal)
    return hits


def query_association_constraints(query: str) -> list[str]:
    q = query.lower()
    hits = []
    for alias, strength in ASSOCIATION_ALIASES.items():
        if alias in q and strength not in hits:
            hits.append(strength)
    return hits


def topic_alias_forms(topic: str) -> list[str]:
    forms = {topic.lower()}
    for alias, canonical in TOPIC_ALIASES.items():
        if canonical == topic:
            forms.add(alias.lower())
    return sorted(forms)


def load_index(root: Path) -> list[dict[str, Any]]:
    path = root / "query_index.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in read_text(path).splitlines() if line.strip()]


def score_row(
    row: dict[str, Any],
    query_tokens: list[str],
    intent: str,
    source_constraints: list[str],
    topic_constraints: list[str],
    benchmark_constraints: list[str],
    stage_constraints: list[str],
    metric_constraints: list[str],
    gap_constraints: list[str],
    association_constraints: list[str],
) -> float:
    blob = " ".join(
        [
            str(row.get("title", "")),
            str(row.get("source_id", "")),
            str(row.get("source_title", "")),
            str(row.get("source_url", "")),
            str(row.get("paper_link", "")),
            " ".join(row.get("topics", [])),
            " ".join(row.get("training_stage", [])),
            " ".join(row.get("paper_role", [])),
            " ".join(row.get("evaluation_metrics", [])),
            " ".join(row.get("proxy_gap_signals", [])),
            " ".join(row.get("hf_link_kind", [])),
            " ".join(row.get("hf_repo_id", [])),
            " ".join(row.get("linked_resources", [])),
            str(row.get("canonical_public_paper_url", "")),
            str(row.get("hf_paper_url", "")),
            str(row.get("hf_resource_discovery_source", "")),
            str(row.get("hf_resource_validation_source", "")),
            str(row.get("hf_resource_association_strength", "")),
            " ".join(row.get("methods", [])),
            " ".join(row.get("benchmarks", [])),
            " ".join(row.get("supervision_signals", [])),
            " ".join(row.get("data_quality_implications", [])),
            " ".join(row.get("engineering_hooks", [])),
            " ".join(row.get("terms", [])),
            str(row.get("search_text", "")),
        ]
    ).lower()
    score = 0.0
    for token in query_tokens:
        if token in blob:
            score += 1.0
            if token in str(row.get("title", "")).lower():
                score += 2.0
            if token in " ".join(row.get("topics", [])).lower():
                score += 1.5
            if token in " ".join(row.get("training_stage", [])).lower():
                score += 2.0
            if token in " ".join(row.get("evaluation_metrics", [])).lower():
                score += 2.0
            if token in " ".join(row.get("proxy_gap_signals", [])).lower():
                score += 2.0
            if token in " ".join(row.get("methods", [])).lower():
                score += 1.5
            if token in " ".join(row.get("benchmarks", [])).lower():
                score += 1.5
            if token in " ".join(row.get("supervision_signals", [])).lower():
                score += 2.0
            if token in " ".join(row.get("data_quality_implications", [])).lower():
                score += 2.0
            if token in " ".join(row.get("engineering_hooks", [])).lower():
                score += 2.0
        paper_link = str(row.get("paper_link", "")).lower()
        canonical_public = str(row.get("canonical_public_paper_url", "")).lower()
        if re.fullmatch(r"\d{4}\.\d{4,5}(?:v\d+)?", token):
            normalized = re.sub(r"v\d+$", "", token)
            if normalized in paper_link or normalized in canonical_public:
                score += 8.0
        elif re.fullmatch(r"\d{5}(?:v\d+)?", token):
            suffix = token[:5]
            arxiv_match = re.search(r"(\d{4})\.(\d{4,5})", paper_link) or re.search(r"(\d{4})\.(\d{4,5})", canonical_public)
            if arxiv_match and arxiv_match.group(2).endswith(suffix):
                score += 8.0
    if intent == "method_compare":
        if "verifiable reward" in blob or "verifiable rewards" in blob:
            score += 4.0
        if "verifier reward" in blob or "verifier rewards" in blob:
            score += 4.0
    if ("huggingface" in " ".join(query_tokens) or "hf" in query_tokens) and row.get("layer") == "ir":
        if row.get("source_id") == "huggingface-papers" or row.get("hf_paper_url"):
            score += 6.0
        if row.get("linked_resources"):
            score += 3.0
    if any(token in {"model", "dataset", "space"} for token in query_tokens) and row.get("linked_resources"):
        score += 4.0
    if intent == "paper_lookup" and row.get("layer") == "queries":
        score -= 6.0
        if row.get("path", "").endswith("coverage_and_gaps.md"):
            score -= 8.0
    if intent == "association_provenance" and row.get("layer") == "queries":
        score += 18.0
        title_lower = str(row.get("title", "")).lower()
        path_lower = str(row.get("path", "")).lower()
        if "association provenance" in title_lower or "association_provenance" in path_lower:
            score += 10.0
        if "huggingface_association_provenance" in path_lower or "hugging face association provenance" in title_lower:
            score += 12.0
    if ("huggingface" in " ".join(query_tokens) or "huggingface-papers" in " ".join(query_tokens)) and row.get("layer") == "queries":
        score += 10.0
        title_lower = str(row.get("title", "")).lower()
        path_lower = str(row.get("path", "")).lower()
        if ("来自" in " ".join(query_tokens) or "source" in query_tokens or "papers" in query_tokens) and ("huggingface_papers_source" in path_lower or "source coverage" in title_lower):
            score += 8.0
        if any(token in {"model", "dataset", "space", "link"} for token in query_tokens) and ("huggingface_resource_links" in path_lower or "resource links" in title_lower):
            score += 8.0
    if row.get("layer") in QUERY_INTENTS[intent]["preferred_layers"]:
        score += 0.4
    if intent == "engineering_problem_analysis":
        if row.get("layer") == "queries":
            score += 20.0
            path_lower = str(row.get("path", "")).lower()
            if "agentic_sft_engineering_actions" in path_lower:
                score += 20.0
            if "agentic_sft_query_responses" in path_lower:
                score += 12.0
        if row.get("layer") in {"synthesis", "meta"}:
            score += 8.0
        if row.get("supervision_signals"):
            score += 4.0
        if row.get("data_quality_implications"):
            score += 4.0
        if row.get("engineering_hooks"):
            score += 4.0
        if row.get("evaluation_metrics"):
            score += 2.0
        if row.get("proxy_gap_signals"):
            score += 2.0
    if intent == "sft_data_problem_solution":
        if row.get("layer") == "queries":
            score += 24.0
            path_lower = str(row.get("path", "")).lower()
            if "agentic_sft_query_responses" in path_lower:
                score += 18.0
        if row.get("data_quality_implications"):
            score += 8.0
        if row.get("supervision_signals"):
            score += 6.0
        if row.get("engineering_hooks"):
            score += 5.0
        if row.get("evaluation_metrics"):
            score += 2.0
        if row.get("proxy_gap_signals"):
            score += 2.0
    if intent == "sft_data_taxonomy_conflict":
        if row.get("layer") == "queries":
            score += 28.0
            path_lower = str(row.get("path", "")).lower()
            if "agentic_sft_query_responses" in path_lower:
                score += 22.0
        if row.get("data_quality_implications"):
            score += 8.0
        if row.get("supervision_signals"):
            score += 6.0
        if row.get("engineering_hooks"):
            score += 5.0
        if row.get("proxy_gap_signals"):
            score += 4.0
    if intent == "paper_lookup" and row.get("layer") == "ir":
        score += 4.0
    if intent == "paper_lookup" and row.get("layer") in {"synthesis", "wiki", "meta"}:
        score -= 4.0
    if intent in {"stage_mapping", "metric_mapping", "proxy_gap_analysis", "sft_optimization_strategy", "sft_data_problem_solution", "sft_data_taxonomy_conflict"} and row.get("layer") == "queries":
        score += 18.0
        title_lower = str(row.get("title", "")).lower()
        path_lower = str(row.get("path", "")).lower()
        if intent == "stage_mapping" and ("latest work" in title_lower or "latest_work" in path_lower):
            score += 8.0
        if intent == "metric_mapping" and ("metrics" in title_lower or "metrics" in path_lower):
            score += 8.0
        if intent == "proxy_gap_analysis" and ("outcome gap" in title_lower or "gap" in path_lower):
            score += 8.0
        if intent == "sft_optimization_strategy" and ("query responses" in title_lower or "agentic_sft_query_responses" in path_lower):
            score += 12.0
        if intent == "sft_data_problem_solution" and ("data problems" in title_lower or "agentic_sft_query_responses" in path_lower):
            score += 12.0
        if intent == "sft_data_taxonomy_conflict" and ("taxonomy" in title_lower or "conflict" in title_lower or "agentic_sft_query_responses" in path_lower):
            score += 14.0
    if intent == "stage_mapping" and row.get("layer") == "ir" and "sft" not in row.get("training_stage", []):
        score -= 6.0
    if intent == "metric_mapping" and row.get("layer") == "ir" and not row.get("evaluation_metrics"):
        score -= 4.0
    if intent == "proxy_gap_analysis" and row.get("layer") == "ir" and not row.get("proxy_gap_signals"):
        score -= 4.0
    if stage_constraints:
        matched_stages = len(set(stage_constraints) & set(row.get("training_stage", [])))
        if matched_stages:
            score += 4.0 * matched_stages
        elif row.get("layer") == "ir":
            score -= 4.0
    if metric_constraints:
        matched_metrics = len(set(metric_constraints) & set(row.get("evaluation_metrics", [])))
        if matched_metrics:
            score += 4.0 * matched_metrics
        elif row.get("layer") == "ir":
            score -= 3.0
    if gap_constraints:
        matched_gaps = len(set(gap_constraints) & set(row.get("proxy_gap_signals", [])))
        if matched_gaps:
            score += 4.0 * matched_gaps
        elif row.get("layer") == "ir":
            score -= 3.0
    if association_constraints:
        strengths = set(field_values(row.get("hf_resource_association_strength", "")))
        matched_association = len(set(association_constraints) & strengths)
        if matched_association:
            score += 5.0 * matched_association
        elif row.get("layer") == "ir" and row.get("linked_resources"):
            score -= 2.0
    if topic_constraints:
        row_topics = set(row.get("topics", []))
        row_benchmarks = set(row.get("benchmarks", []))
        matched_topics = len(set(topic_constraints) & (row_topics | row_benchmarks))
        if matched_topics:
            score += 3.0 * matched_topics
            if row.get("layer") == "synthesis":
                score += 5.0
        elif row.get("layer") == "ir":
            score -= 5.0
    if benchmark_constraints:
        row_benchmarks = set(row.get("benchmarks", []))
        matched_benchmarks = len(set(benchmark_constraints) & row_benchmarks)
        if matched_benchmarks:
            score += 4.0 * matched_benchmarks
            if row.get("layer") == "synthesis":
                score += 6.0
            if row.get("layer") == "ir" and "terminal-bench" in str(row.get("title", "")).lower():
                score += 5.0
        elif row.get("layer") == "ir":
            score -= 6.0
    if source_constraints and row.get("layer") == "ir":
        row_sources = {row.get("source_id", "")}
        if row.get("hf_paper_url"):
            row_sources.add("huggingface-papers")
        if row_sources & set(source_constraints):
            score += 6.0
        else:
            score -= 3.0
    return score


def row_matches_constraints(
    row: dict[str, Any],
    source_constraints: list[str],
    topic_constraints: list[str],
    benchmark_constraints: list[str],
    stage_constraints: list[str],
    metric_constraints: list[str],
    gap_constraints: list[str],
    association_constraints: list[str],
) -> bool:
    if source_constraints and row.get("layer") == "ir":
        row_sources = {row.get("source_id", "")}
        if row.get("hf_paper_url"):
            row_sources.add("huggingface-papers")
        if not (row_sources & set(source_constraints)):
            return False
    row_topics = set(row.get("topics", []))
    row_benchmarks = set(row.get("benchmarks", []))
    if benchmark_constraints:
        benchmark_text = " ".join(
            [
                row.get("title", ""),
                row.get("source_title", ""),
                " ".join(row.get("terms", [])),
                row.get("topic_group", ""),
                row.get("evidence_excerpt", ""),
                row.get("search_text", ""),
            ]
        ).lower()
        if not any(
            benchmark in row_benchmarks or benchmark.lower() in benchmark_text
            for benchmark in benchmark_constraints
        ):
            return False
    if topic_constraints:
        topic_text = " ".join(
            [
                row.get("title", ""),
                row.get("source_title", ""),
                " ".join(row.get("terms", [])),
                row.get("topic_group", ""),
                row.get("evidence_excerpt", ""),
                row.get("search_text", ""),
            ]
        ).lower()
        if not any(
            topic in row_topics
            or topic in row_benchmarks
            or any(form in topic_text for form in topic_alias_forms(topic))
            for topic in topic_constraints
        ):
            return False
    if stage_constraints:
        stage_text = " ".join(row.get("training_stage", [])).lower()
        if not any(stage in row.get("training_stage", []) or stage in stage_text for stage in stage_constraints):
            return False
    if metric_constraints:
        metric_text = " ".join(row.get("evaluation_metrics", [])).lower()
        if not any(metric in row.get("evaluation_metrics", []) or metric in metric_text for metric in metric_constraints):
            return False
    if gap_constraints:
        gap_text = " ".join(row.get("proxy_gap_signals", [])).lower()
        if not any(signal in row.get("proxy_gap_signals", []) or signal in gap_text for signal in gap_constraints):
            return False
    if association_constraints:
        strengths = set(field_values(row.get("hf_resource_association_strength", "")))
        if not (strengths & set(association_constraints)):
            return False
    return True


def evidence_rank(row: dict[str, Any]) -> tuple[int, int, int]:
    metadata_status = row.get("metadata_status", "")
    source_type = row.get("source_type", "")
    download_status = row.get("download_status", "")
    return (
        1 if metadata_status == "ok" else 0,
        1 if download_status == "ok" else 0,
        1 if source_type in {"downloaded_pdf", "downloaded_html"} else 0,
    )


def dedupe_hits(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    ordered: list[dict[str, Any]] = []
    for hit in hits:
        if hit.get("layer") != "ir":
            ordered.append(hit)
            continue
        key = (
            hit.get("layer", ""),
            hit.get("title_key")
            or title_key(hit.get("title", ""), hit.get("year", ""))
            or hit.get("canonical_paper_key")
            or canonical_paper_key(hit.get("paper_link", ""), hit.get("title", "")),
        )
        prev = seen.get(key)
        if prev is None:
            seen[key] = hit
            ordered.append(hit)
            continue
        better = max([prev, hit], key=lambda row: (row.get("score", 0.0), evidence_rank(row), row.get("path", "")))
        if better is not prev:
            seen[key] = better
            ordered[ordered.index(prev)] = better
    return ordered


def fallback_file_scan(root: Path, query_tokens: list[str], limit: int) -> list[dict[str, Any]]:
    hits = []
    manifest = domain_manifest(root)
    for path in sorted(root.rglob("*.md")):
        rel = str(path.relative_to(root))
        if rel.startswith("raw/") or not allowed_domain_path(root, rel, manifest):
            continue
        text = read_text(path)
        blob = text.lower()
        score = sum(blob.count(token) for token in query_tokens)
        if score <= 0:
            continue
        title = path.stem
        for line in text.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        hits.append(
            {
                "score": score,
                "layer": rel.split("/", 1)[0] if "/" in rel else "wiki",
                "path": rel,
                "title": title,
                "evidence_excerpt": clean(text, 500),
            }
        )
    hits.sort(key=lambda row: (-row["score"], row["path"]))
    return hits[:limit]


def markdown_bullets(text: str, limit: int = 12) -> list[str]:
    bullets = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        item = stripped[2:].strip()
        if item and item not in bullets:
            bullets.append(clean(item, 500))
        if len(bullets) >= limit:
            break
    return bullets


def markdown_subsections(text: str, limit: int = 8) -> list[dict[str, Any]]:
    sections = []
    matches = list(re.finditer(r"^#{3,4}\s+(.+?)\s*$", text, re.M))
    for idx, match in enumerate(matches[:limit]):
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        bullets = markdown_bullets(body, limit=8)
        sections.append(
            {
                "title": clean(match.group(1), 160),
                "summary": clean(body, 700),
                "items": bullets,
            }
        )
    return sections


def relative_evidence_paths(root: Path, text: str) -> list[str]:
    paths = []
    for match in re.finditer(r"(?:\.\./)?((?:ir|queries|synthesis|meta|wiki|raw)/[A-Za-z0-9_.+/\-]+\.md)", text):
        candidate = match.group(1)
        if candidate not in paths and (root / candidate).exists():
            paths.append(candidate)
    return paths


def aggregate_block_for_intent(text: str, intent: str) -> str:
    title_by_intent = {
        "stage_mapping": "Agentic SFT Latest Work",
        "metric_mapping": "Agentic SFT Metrics",
        "proxy_gap_analysis": "SFT Accuracy Vs RL Outcome Gap",
        "sft_optimization_strategy": "Agentic SFT Optimization Strategies",
        "sft_data_problem_solution": "Paper SFT Data Problems And Solutions",
        "sft_data_taxonomy_conflict": "Paper SFT Data Type Taxonomy And Conflict Logic",
    }
    title = title_by_intent.get(intent, "")
    if not title:
        return ""
    return section_at_level(text, title, 2)


def query_page_answer(root: Path, hit: dict[str, Any], intent: str = "") -> dict[str, Any]:
    rel = hit.get("path", "")
    path = root / rel
    if not rel or not path.exists():
        return {}
    text = read_text(path)
    _, body = parse_frontmatter(text)
    answer_body = aggregate_block_for_intent(body, intent) if rel == "queries/agentic_sft_query_responses.md" else body
    answer_text = answer_body or body
    summary = section(answer_text, "Answer Summary") or section_at_level(answer_text, "Answer Summary", 3)
    answer_sections = markdown_subsections(section(answer_text, "Answer Sections") or section_at_level(answer_text, "Answer Sections", 3))
    supporting_text = section(answer_text, "Supporting Papers") or section_at_level(answer_text, "Supporting Papers", 3)
    supporting_papers = []
    for line in supporting_text.splitlines():
        match = re.search(r"-\s+\[([^\]]+)\]\(\.\./(ir/[^)]+\.md)\)", line.strip())
        if not match:
            continue
        supporting_papers.append({"title": clean(match.group(1), 220), "path": match.group(2)})
    evidence_text = section(answer_text, "Evidence Paths") or section_at_level(answer_text, "Evidence Paths", 3)
    remaining_gaps = markdown_bullets(section(answer_text, "Remaining Gaps") or section_at_level(answer_text, "Remaining Gaps", 3), limit=8)
    evidence_paths = relative_evidence_paths(root, evidence_text + "\n" + supporting_text)
    return {
        "summary": clean(summary, 1400),
        "sections": answer_sections,
        "supporting_papers": supporting_papers[:12],
        "evidence_paths": evidence_paths[:20],
        "remaining_gaps": remaining_gaps,
        "source_query_page": rel,
    }


def fallback_answer_sections(intent: str, hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    intent_titles = {
        "stage_mapping": ["SFT/post-training works", "SFT to RL bridge", "Weak or secondary candidates"],
        "metric_mapping": ["Local supervised metrics", "Agent task outcome metrics", "Trajectory and process metrics", "RL stability and transfer metrics"],
        "proxy_gap_analysis": ["Why SFT accuracy can diverge from RL outcome", "Metrics that expose the gap", "Supporting and weak candidates"],
        "sft_data_problem_solution": ["Data problem taxonomy", "Methods", "Engineering translation", "Evidence", "Caveats"],
        "sft_data_taxonomy_conflict": ["Type count", "Taxonomy by data type", "Method routing and conflicts", "Evidence", "Caveats"],
    }
    titles = intent_titles.get(intent, ["Top evidence", "Secondary evidence"])
    sections = []
    for title in titles:
        section_hits = []
        title_l = title.lower()
        for hit in hits:
            blob = " ".join(
                [
                    hit.get("title", ""),
                    " ".join(field_values(hit.get("training_stage", []))),
                    " ".join(field_values(hit.get("evaluation_metrics", []))),
                    " ".join(field_values(hit.get("proxy_gap_signals", []))),
                    hit.get("evidence_excerpt", ""),
                ]
            ).lower()
            if (
                ("weak" in title_l and hit.get("layer") == "ir" and hit.get("score", 0) < 16)
                or ("sft" in title_l and "sft" in blob)
                or ("rl" in title_l and "rl" in blob)
                or ("metric" in title_l and hit.get("evaluation_metrics"))
                or ("trajectory" in title_l and "trajectory" in blob)
                or ("stability" in title_l and ("stability" in blob or "reward" in blob))
                or ("gap" in title_l and hit.get("proxy_gap_signals"))
                or (not section_hits and "weak" not in title_l)
            ):
                section_hits.append(hit)
            if len(section_hits) >= 4:
                break
        if not section_hits:
            continue
        sections.append(
            {
                "title": title,
                "summary": clean("; ".join(hit.get("title", "") for hit in section_hits), 700),
                "items": [f"{hit.get('title', '')} ({hit.get('path', '')})" for hit in section_hits],
            }
        )
    return sections


def query_page_matches_intent(intent: str, path: str) -> bool:
    intent_pages = {
        "stage_mapping": ["queries/agentic_sft_query_responses.md"],
        "metric_mapping": ["queries/agentic_sft_query_responses.md"],
        "proxy_gap_analysis": ["queries/agentic_sft_query_responses.md"],
        "sft_optimization_strategy": ["queries/agentic_sft_query_responses.md"],
        "sft_data_problem_solution": ["queries/agentic_sft_query_responses.md"],
        "sft_data_taxonomy_conflict": ["queries/agentic_sft_query_responses.md"],
        "engineering_problem_analysis": ["queries/agentic_sft_query_responses.md", "queries/agentic_sft_engineering_actions.md"],
        "association_provenance": ["queries/huggingface_association_provenance.md"],
    }
    allowed = intent_pages.get(intent, [])
    return path in allowed


def engineering_actions_for_query(query_text: str, hits: list[dict[str, Any]]) -> list[dict[str, str]]:
    blob = " ".join(
        [
            query_text,
            " ".join(hit.get("title", "") for hit in hits[:8]),
            " ".join(" ".join(field_values(hit.get("evaluation_metrics", []))) for hit in hits[:8]),
            " ".join(" ".join(field_values(hit.get("proxy_gap_signals", []))) for hit in hits[:8]),
            " ".join(" ".join(field_values(hit.get("supervision_signals", []))) for hit in hits[:8]),
            " ".join(" ".join(field_values(hit.get("data_quality_implications", []))) for hit in hits[:8]),
            " ".join(" ".join(field_values(hit.get("engineering_hooks", []))) for hit in hits[:8]),
        ]
    ).lower()
    selected = []
    for action in ENGINEERING_ACTIONS:
        if any(trigger.lower() in blob for trigger in action["triggers"]):
            selected.append(action)
    if not selected:
        selected = ENGINEERING_ACTIONS[:3]
    return selected


def compose_engineering_answer(root: Path, query_text: str, hits: list[dict[str, Any]]) -> dict[str, Any]:
    actions = engineering_actions_for_query(query_text, hits)
    top_evidence = [
        {
            "title": hit.get("title", ""),
            "path": hit.get("path", ""),
        }
        for hit in hits
        if hit.get("layer") == "ir"
    ][:12]
    evidence_paths = []
    for hit in hits:
        rel = hit.get("path", "")
        if rel and rel not in evidence_paths:
            evidence_paths.append(rel)
        if rel and (root / rel).exists():
            for path in relative_evidence_paths(root, read_text(root / rel)):
                if path not in evidence_paths:
                    evidence_paths.append(path)
                if path.startswith("ir/") and len(top_evidence) < 12:
                    ir_path = root / path
                    ir_text = read_text(ir_path) if ir_path.exists() else ""
                    meta, body = parse_frontmatter(ir_text)
                    title = meta.get("title") or (re.sub(r"^#\s+", "", body.splitlines()[0]).strip() if body else Path(path).stem)
                    if not any(item["path"] == path for item in top_evidence):
                        top_evidence.append({"title": clean(title, 220), "path": path})

    sections = [
        {
            "title": "Direct Diagnosis",
            "summary": clean(
                "当前问题应按工程链路诊断：先确认训练数据/监督信号是否可用，再确认这些信号是否进入 trainer loss 或 eval harness，最后用 downstream agentic metrics 验证，而不是只返回相关 paper 列表。",
                900,
            ),
            "items": [action["problem"] for action in actions],
        },
        {
            "title": "Paper Mechanism Map",
            "summary": clean("把命中的 paper 机制映射到可执行工程原则。", 500),
            "items": [f"{action['problem']} -> {action['paper_mechanism']}" for action in actions],
        },
        {
            "title": "Action Mapping",
            "summary": clean("每个问题都必须落到目标模块和验证信号。", 500),
            "items": [
                f"{action['engineering_action']} | target={action['target']} | validation={action['validation']}"
                for action in actions
            ],
        },
        {
            "title": "Validation Plan",
            "summary": clean(
                "优先验证字段覆盖、mask/weight 是否生效、train/eval 泄漏、hard eval、verifier pass、trajectory quality 和 downstream success。",
                900,
            ),
            "items": sorted({action["validation"] for action in actions}),
        },
    ]
    return {
        "query": query_text,
        "intent": "engineering_problem_analysis",
        "summary": clean(
            "该查询被识别为工程问题分析。最有用的回答形态是：工程问题 -> paper 机制依据 -> 目标代码/数据模块 -> 验证指标。不要停在 paper hit list。",
            1200,
        ),
        "sections": sections,
        "supporting_papers": top_evidence,
        "evidence_paths": evidence_paths[:20],
        "quality_signals": {
            "durable_query_page_used": any(hit.get("path") == "queries/agentic_sft_engineering_actions.md" for hit in hits),
            "source_query_page": "queries/agentic_sft_engineering_actions.md"
            if any(hit.get("path") == "queries/agentic_sft_engineering_actions.md" for hit in hits)
            else "",
            "section_count": len(sections),
            "supporting_paper_count": len(top_evidence),
            "evidence_path_count": len(evidence_paths),
            "raw_hits_only": False,
            "engineering_action_count": len(actions),
        },
        "remaining_gaps": [
            "Engineering mappings are deterministic rules over indexed IR/query/synthesis fields; inspect full paper text before treating them as exact algorithm recipes.",
            "If evidence paths are mostly IR and not queries/synthesis, write the useful query response back into queries/ and rebuild the index.",
        ],
    }


def compose_answer(root: Path, query_text: str, intent: str, hits: list[dict[str, Any]]) -> dict[str, Any]:
    if intent == "engineering_problem_analysis":
        return compose_engineering_answer(root, query_text, hits)
    query_page_hit = next(
        (
            hit
            for hit in hits
            if hit.get("layer") == "queries" and query_page_matches_intent(intent, hit.get("path", ""))
        ),
        {},
    )
    answer = query_page_answer(root, query_page_hit, intent) if query_page_hit else {}
    summary = answer.get("summary", "")
    if not summary:
        if hits:
            top_titles = "; ".join(hit.get("title", "") for hit in hits[:5])
            summary = f"Query intent `{intent}` matched {len(hits)} evidence items. Primary candidates: {top_titles}."
        else:
            summary = f"Query intent `{intent}` did not find indexed evidence."
    sections = answer.get("sections") or fallback_answer_sections(intent, hits)
    supporting_papers = answer.get("supporting_papers") or [
        {"title": hit.get("title", ""), "path": hit.get("path", "")}
        for hit in hits
        if hit.get("layer") == "ir"
    ][:12]
    evidence_paths = answer.get("evidence_paths") or []
    for hit in hits:
        rel = hit.get("path", "")
        if rel and rel not in evidence_paths:
            evidence_paths.append(rel)
    remaining_gaps = answer.get("remaining_gaps") or [
        "This answer is compiled from the local paper wiki index and extracted evidence; inspect IR pages before treating metric labels as full-paper claims.",
    ]
    return {
        "query": query_text,
        "intent": intent,
        "summary": clean(summary, 1600),
        "sections": sections[:8],
        "supporting_papers": supporting_papers[:12],
        "evidence_paths": evidence_paths[:20],
        "quality_signals": {
            "durable_query_page_used": bool(answer.get("source_query_page")),
            "source_query_page": answer.get("source_query_page", ""),
            "section_count": len(sections),
            "supporting_paper_count": len(supporting_papers),
            "evidence_path_count": len(evidence_paths),
            "raw_hits_only": False,
        },
        "remaining_gaps": remaining_gaps[:8],
    }


def query(root: Path, query_text: str, limit: int, rebuild_index: bool) -> dict[str, Any]:
    if rebuild_index:
        rows = build_index(root)
        index_built = True
    elif not (root / "query_index.jsonl").exists():
        raise ValueError("query_index.jsonl is missing; run build-index --apply or query --rebuild-index --apply")
    else:
        rows = load_index(root)
        index_built = False
    intent = classify_intent(query_text)
    plan = build_query_plan(root, intent)
    query_tokens = tokens(query_text)
    source_constraints = query_source_constraints(query_text)
    topic_constraints = query_topic_constraints(query_text)
    benchmark_constraints = query_benchmark_constraints(query_text)
    stage_constraints = query_stage_constraints(query_text) if intent in {"stage_mapping", "metric_mapping"} else []
    metric_constraints = query_metric_constraints(query_text) if intent in {"metric_mapping", "proxy_gap_analysis"} else []
    gap_constraints = query_gap_constraints(query_text) if intent == "proxy_gap_analysis" else []
    association_constraints = query_association_constraints(query_text) if intent == "association_provenance" else []
    scored = []
    for row in rows:
        if not row_matches_constraints(
            row,
            source_constraints,
            topic_constraints,
            benchmark_constraints,
            stage_constraints,
            metric_constraints,
            gap_constraints,
            association_constraints,
        ):
            continue
        score = score_row(
            row,
            query_tokens,
            intent,
            source_constraints,
            topic_constraints,
            benchmark_constraints,
            stage_constraints,
            metric_constraints,
            gap_constraints,
            association_constraints,
        )
        if score > 0:
            item = {key: value for key, value in row.items() if key != "search_text"}
            item["score"] = round(score, 3)
            scored.append(item)
    scored.sort(key=lambda row: (-row["score"], row.get("layer", ""), row.get("path", "")))
    hits = dedupe_hits(scored)[:limit]
    used_fallback = False
    fallback_reason = ""
    if not hits:
        hits = fallback_file_scan(root, query_tokens, limit)
        used_fallback = bool(hits)
        fallback_reason = "query_index returned no hits"
    if not rows:
        fallback_reason = "query_index missing or empty"
    layer_counts = Counter(row.get("layer", "unknown") for row in hits)
    answer = compose_answer(root, query_text, intent, hits)
    domain_rows = [hit for hit in hits if hit.get("profile") == "domain"]
    answer["evidence_envelope"] = {
        "profile": "domain" if domain_profile(root) else "paper",
        "source_ids": sorted({str(hit.get("source_id")) for hit in domain_rows if hit.get("source_id")}),
        "freshness_summary": dict(Counter(str(hit.get("freshness_status") or "unknown") for hit in domain_rows)),
        "conflict_summary": dict(Counter(str(hit.get("conflict_status") or "unknown") for hit in domain_rows)),
    }
    return {
        "ontology_version": ONTOLOGY_VERSION,
        "query": query_text,
        "query_intent": intent,
        "query_plan": plan,
        "index_built": index_built,
        "answer": answer,
        "hit_count": len(hits),
        "hit_layers": dict(layer_counts),
        "hits": hits,
        "fallback_audit": {
            "used_fallback": used_fallback,
            "fallback_layer": "file-scan" if used_fallback else "",
            "reason": fallback_reason,
            "paper_wiki_gap": fallback_reason,
            "optimization_targets": optimization_targets(plan, hits, used_fallback),
        },
    }


def slugify(text: str, limit: int = 80) -> str:
    slug = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", text.lower()).strip("-")
    return slug[:limit].strip("-") or "query"


def write_query_feedback(root: Path, query_text: str, limit: int, rebuild_index: bool, output_name: str = "") -> dict[str, Any]:
    result = query(root, query_text, limit, rebuild_index)
    answer = result["answer"]
    queries_dir = root / "queries"
    queries_dir.mkdir(parents=True, exist_ok=True)
    output = queries_dir / (output_name or "agentic_sft_engineering_actions.md")

    if output.exists():
        text = read_text(output)
    else:
        text = """---
title: Agentic SFT Engineering Actions
training_stage: sft, rl
evaluation_metrics: trajectory quality, tool-use correctness, verifier pass rate, reward stability, success rate
proxy_gap_signals: accuracy-vs-rl-outcome mismatch, sparse-reward-vs-task-success, verifier-vs-final-outcome mismatch
---

# Agentic SFT Engineering Actions

This page stores durable `paper-llm-wiki` query feedback that maps paper evidence to engineering actions.
"""

    marker = f"## Query {slugify(query_text)}"
    if marker not in text:
        lines = [
            "",
            marker,
            "",
            "### Query",
            "",
            query_text,
            "",
            "### Answer Summary",
            "",
            answer.get("summary", ""),
            "",
            "### Answer Sections",
            "",
        ]
        for section_item in answer.get("sections", []):
            lines.extend(
                [
                    f"#### {section_item.get('title', '')}",
                    "",
                    section_item.get("summary", ""),
                    "",
                ]
            )
            for item in section_item.get("items", []):
                lines.append(f"- {item}")
            lines.append("")
        lines.extend(["### Supporting Papers", ""])
        for paper in answer.get("supporting_papers", []):
            lines.append(f"- [{paper.get('title', '')}](../{paper.get('path', '')})")
        lines.extend(["", "### Evidence Paths", ""])
        for path in answer.get("evidence_paths", []):
            lines.append(f"- ../{path}")
        lines.extend(["", "### Remaining Gaps", ""])
        for gap in answer.get("remaining_gaps", []):
            lines.append(f"- {gap}")
        text = text.rstrip() + "\n" + "\n".join(lines).rstrip() + "\n"
        output.write_text(text, encoding="utf-8")

    return {
        "root": str(root),
        "output": str(output),
        "query": query_text,
        "query_intent": result["query_intent"],
        "written": True,
        "answer_quality_signals": answer.get("quality_signals", {}),
    }


def optimization_targets(plan: dict[str, Any], hits: list[dict[str, Any]], used_fallback: bool) -> list[str]:
    targets = []
    if "query_index" in plan["missing_preferred_layers"]:
        targets.append("run build-index to create query_index.jsonl")
    if used_fallback:
        targets.append("enrich query_index fields for this query intent")
    if hits and all(hit.get("layer") == "ir" and not hit.get("methods") for hit in hits):
        targets.append("extract method and benchmark fields from full paper text")
    if hits and any("Not found" in str(hit.get("evidence_excerpt", "")) for hit in hits):
        targets.append("enrich PaperIR with abstracts or converted paper bodies")
    return targets


def print_text(result: dict[str, Any]) -> None:
    print(f"ontology_version={result['ontology_version']}")
    print(f"query_intent={result['query_intent']}")
    print("planned_layers=" + ",".join(result["query_plan"]["planned_layers"]))
    answer = result.get("answer") or {}
    if answer:
        print("\nanswer_summary=" + answer.get("summary", ""))
        if answer.get("sections"):
            print("\nanswer_sections:")
            for section_item in answer["sections"]:
                print(f"- {section_item.get('title', '')}: {section_item.get('summary', '')}")
        if answer.get("supporting_papers"):
            print("\nsupporting_papers:")
            for paper in answer["supporting_papers"][:8]:
                print(f"- {paper.get('title', '')} ({paper.get('path', '')})")
        if answer.get("evidence_paths"):
            print("\nevidence_paths:")
            for path in answer["evidence_paths"][:12]:
                print(f"- {path}")
        if answer.get("remaining_gaps"):
            print("\nremaining_gaps:")
            for gap in answer["remaining_gaps"]:
                print(f"- {gap}")
        print("\nretrieval_hits:")
    print(f"hit_count={result['hit_count']}")
    for idx, hit in enumerate(result["hits"], 1):
        print(f"\n[{idx}] score={hit.get('score')} layer={hit.get('layer')} path={hit.get('path')}")
        print(f"title={hit.get('title')}")
        if hit.get("topics"):
            print("topics=" + ", ".join(hit["topics"]))
        if hit.get("training_stage"):
            print("training_stage=" + ", ".join(hit["training_stage"]))
        if hit.get("paper_role"):
            print("paper_role=" + ", ".join(hit["paper_role"]))
        if hit.get("evaluation_metrics"):
            print("evaluation_metrics=" + ", ".join(hit["evaluation_metrics"]))
        if hit.get("proxy_gap_signals"):
            print("proxy_gap_signals=" + ", ".join(hit["proxy_gap_signals"]))
        if hit.get("hf_resource_association_strength"):
            print("hf_resource_association_strength=" + str(hit["hf_resource_association_strength"]))
        if hit.get("hf_resource_discovery_source"):
            print("hf_resource_discovery_source=" + str(hit["hf_resource_discovery_source"]))
        if hit.get("hf_resource_validation_source"):
            print("hf_resource_validation_source=" + str(hit["hf_resource_validation_source"]))
        if hit.get("methods"):
            print("methods=" + ", ".join(hit["methods"]))
        if hit.get("benchmarks"):
            print("benchmarks=" + ", ".join(hit["benchmarks"]))
        if hit.get("supervision_signals"):
            print("supervision_signals=" + ", ".join(hit["supervision_signals"]))
        if hit.get("data_quality_implications"):
            print("data_quality_implications=" + ", ".join(hit["data_quality_implications"]))
        if hit.get("engineering_hooks"):
            print("engineering_hooks=" + ", ".join(hit["engineering_hooks"]))
        excerpt = hit.get("evidence_excerpt", "")
        if excerpt:
            print("evidence_excerpt=" + excerpt[:500])
    audit = result["fallback_audit"]
    print("\nfallback_audit=" + json.dumps(audit, ensure_ascii=False, sort_keys=True))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build and query Paper LLM Wiki indexes.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("export-ontology", help="Print the static paper wiki ontology.")

    build = sub.add_parser("build-index", help="Build query_index.jsonl for a paper wiki.")
    build.add_argument("--root", default=str(DEFAULT_ROOT), help=f"Paper wiki root (default: {DEFAULT_ROOT})")
    build.add_argument("--json", action="store_true", help="Emit JSON summary")
    build.add_argument("--apply", action="store_true", help="Write query_index.jsonl")

    query_parser = sub.add_parser("query", help="Query a paper wiki.")
    query_parser.add_argument("--root", default=str(DEFAULT_ROOT), help=f"Paper wiki root (default: {DEFAULT_ROOT})")
    query_parser.add_argument("--limit", type=int, default=10, help="Maximum hits")
    query_parser.add_argument("--json", action="store_true", help="Emit JSON result")
    query_parser.add_argument("--rebuild-index", action="store_true", help="Rebuild query_index.jsonl before querying")
    query_parser.add_argument("--apply", action="store_true", help="Allow --rebuild-index to write query_index.jsonl")
    query_parser.add_argument("query", help="Query text")

    feedback = sub.add_parser("write-query-feedback", help="Write a durable query answer into queries/.")
    feedback.add_argument("--root", default=str(DEFAULT_ROOT), help=f"Paper wiki root (default: {DEFAULT_ROOT})")
    feedback.add_argument("--limit", type=int, default=10, help="Maximum hits")
    feedback.add_argument("--rebuild-index", action="store_true", help="Rebuild query_index.jsonl before querying")
    feedback.add_argument("--output-name", default="", help="Output markdown file name under queries/")
    feedback.add_argument("--json", action="store_true", help="Emit JSON summary")
    feedback.add_argument("--apply", action="store_true", help="Write durable query feedback and any rebuilt index")
    feedback.add_argument("query", help="Query text")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.command == "export-ontology":
        print(json.dumps({"ontology": ONTOLOGY, "layers": LAYER_DEFS, "query_intents": QUERY_INTENTS}, ensure_ascii=False, indent=2, sort_keys=True))
        return
    root = Path(args.root).expanduser().resolve()
    if args.command == "build-index":
        if not args.apply:
            raise SystemExit("build-index writes query_index.jsonl; rerun with --apply")
        rows = build_index(root)
        summary = {
            "root": str(root),
            "ontology_version": ONTOLOGY_VERSION,
            "query_index": str(root / "query_index.jsonl"),
            "row_count": len(rows),
            "layers": dict(Counter(row["layer"] for row in rows)),
        }
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
        else:
            print(f"query_index={summary['query_index']}")
            print(f"row_count={summary['row_count']}")
            print("layers=" + json.dumps(summary["layers"], ensure_ascii=False, sort_keys=True))
        return
    if args.command == "query":
        if args.rebuild_index and not args.apply:
            raise SystemExit("query --rebuild-index writes query_index.jsonl; rerun with --apply")
        result = query(root, args.query, args.limit, args.rebuild_index)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        else:
            print_text(result)
        return
    if args.command == "write-query-feedback":
        if not args.apply:
            raise SystemExit("write-query-feedback writes under queries/; rerun with --apply")
        result = write_query_feedback(root, args.query, args.limit, args.rebuild_index, args.output_name)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        else:
            print(f"query_feedback={result['output']}")
            print(f"query_intent={result['query_intent']}")


if __name__ == "__main__":
    main()
