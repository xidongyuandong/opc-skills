"""配对评测。python3 reflection_metrics.py 输入.json 或从 - 读取标准输入。

输入对象包含 study、kind（fixture 或 real）和 rows 数组。每行必须有非空字符串
case、version（共同任务版本）、input（输入摘要）、model、acceptance（验收标准摘要）、
group 和对象 metrics。前五项完全相同且各组恰好一行才配对。组名见 GROUPS。
指标可省略或填 null 表示未知。first_pass 为布尔值，elapsed_seconds 为非负秒数，
其他单值为非负整数。corrections 为纠偏次数，另由次数大于零的任务占比计算 correction_rate。计数和耗时报告每例均值。比率为 [命中数, 机会数]：
repeat_error 为复发/可复发机会，kb_adoption、skill_reuse 为实际采用/适用机会，
acceptance_error 为错误判断/独立复核判断，duplicate_suggestions 为重复建议/建议，
两项 recall 为命中/独立标注，unsupported 为无证据结论/结论。机会数为零时
该案例退出该指标的所有组。召回的标注总数须跨组一致。比率按合计分子除以合计分母。
delta 为各组值减首组值（比例差 0.1 即 10 个百分点），不判断优劣或因果。
excluded_rows 列出未配对行号（从 1 起），每个指标另列缺失或无机会的行号。
声明 real 不代表已核实证据，fixture 仅用于验证计算。格式错误以退出码 2 拒绝。
"""
import argparse
import json
import math

GROUPS = {
    "architecture": ("original", "enhanced", "parallel"),
    "engineering": ("baseline", "kb", "skill", "both"),
}
RATES = {
    "architecture": ("duplicate_suggestions", "root_cause_recall",
                     "correction_recall", "unsupported"),
    "engineering": ("repeat_error", "kb_adoption", "skill_reuse", "acceptance_error"),
}
VALUES = {
    "architecture": ("elapsed_seconds", "main_context_tokens", "total_tokens"),
    "engineering": ("elapsed_seconds", "first_pass", "corrections", "invalid_calls"),
}
KEYS = ("case", "version", "input", "model", "acceptance")


def count(value):
    return type(value) is int and value >= 0


def observation(name, value, rates):
    if value is None:
        return None
    if name in rates:
        if (isinstance(value, list) and len(value) == 2 and all(map(count, value))
                and value[0] <= value[1]):
            return tuple(value)
    elif name == "first_pass":
        if type(value) is bool:
            return int(value), 1
    elif name == "elapsed_seconds":
        if type(value) in (float, int) and math.isfinite(value) and value >= 0:
            return value, 1
    elif count(value):
        return value, 1
    raise ValueError(f"指标 {name} 的数值或分母无效")


def summarize(pairs, groups, name):
    totals = {group: [0, 0] for group in groups}
    missing, zero = [], []
    used = 0
    for pair in pairs:
        samples = [pair[group][1].get(name) for group in groups]
        if name.endswith("_recall") and len({s[1] for s in samples if s}) > 1:
            raise ValueError(f"第 {pair[groups[0]][0]} 行所在配对的 {name} 标注总数不同")
        for group, sample in zip(groups, samples):
            if sample is None:
                missing.append(pair[group][0])
            elif sample[1] == 0:
                zero.append(pair[group][0])
        if any(s is None or s[1] == 0 for s in samples):
            continue
        used += 1
        for group, (hits, opportunities) in zip(groups, samples):
            totals[group][0] += hits
            totals[group][1] += opportunities
    results = {}
    for group, (numerator, denominator) in totals.items():
        value = numerator / denominator if denominator else None
        if value is not None and not math.isfinite(value):
            raise ValueError(f"{name} 合计溢出")
        if group == groups[0]:
            reference = value
        results[group] = dict(numerator=numerator, denominator=denominator,
                              value=value, delta=value - reference if used else None)
    return dict(status="observed" if used else "unknown", paired_cases=used,
                missing_rows=missing, zero_denominator_rows=zero, groups=results)


def evaluate(data):
    if not isinstance(data, dict) or set(data) != {"study", "kind", "rows"}:
        raise ValueError("需要 study、kind 和 rows")
    study, kind, rows = data["study"], data["kind"], data["rows"]
    if not isinstance(study, str) or study not in GROUPS or kind not in ("fixture", "real"):
        raise ValueError("study 或 kind 无效")
    if not isinstance(rows, list):
        raise ValueError("rows 必须为数组")
    groups = GROUPS[study]
    names = VALUES[study] + RATES[study]
    buckets = {}
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict) or set(row) != {*KEYS, "group", "metrics"}:
            raise ValueError(f"第 {index} 行字段不完整或含未知字段")
        key = tuple(row[k] for k in KEYS)
        if any(not isinstance(v, str) or not v.strip() for v in key):
            raise ValueError(f"第 {index} 行配对条件无效")
        group, values = row["group"], row["metrics"]
        if group not in groups or not isinstance(values, dict) or set(values).difference(names):
            raise ValueError(f"第 {index} 行组名或指标无效")
        pair = buckets.setdefault(key, {})
        if group in pair:
            raise ValueError(f"第 {index} 行重复")
        pair[group] = index, {n: observation(n, v, RATES[study]) for n, v in values.items()}
    if study == "engineering":
        for pair in buckets.values():
            for _, metrics in pair.values():
                if metrics.get("corrections") is not None:
                    metrics["correction_rate"] = int(metrics["corrections"][0] > 0), 1
        names += ("correction_rate",)
    pairs = [p for p in buckets.values() if len(p) == len(groups)]
    excluded = sorted(i for p in buckets.values() if len(p) != len(groups)
                      for i, _ in p.values())
    return dict(study=study, kind=kind, reference=groups[0], paired_cases=len(pairs),
                excluded_rows=excluded, benefit="unknown",
                scope="仅验证计算" if kind == "fixture" else "仅描述配对观察，未核实来源和因果",
                metrics={n: summarize(pairs, groups, n) for n in names})


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"JSON 重复键 {key}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", type=argparse.FileType("r", encoding="utf-8"))
    args = parser.parse_args()
    try:
        report = evaluate(json.load(args.input, object_pairs_hook=unique_object))
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, OverflowError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
