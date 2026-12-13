"""Validate the four reflection answers against supplied evidence, without scoring."""
import argparse
import json
import re
import sys
from pathlib import Path

REFERENCE = Path(__file__).resolve().parents[1] / "reference.md"
KNOWLEDGE = "valuable_new_knowledge"
ERROR = "error_then_fixed"
HUMAN = "human_correction_and_fix"
WORKFLOW = "missing_skill_workflow"
STATES = {
    KNOWLEDGE: {"applied", "needs-user-confirmation", "no-action"},
    ERROR: {"applied", "no-action", "blocked-with-reason"},
    HUMAN: {"applied", "needs-user-confirmation"},
    WORKFLOW: {"needs-user-confirmation", "rejected", "no-action"},
}
PROSE = ("first_answer", "counter_question", "revised_answer", "value_point")
CHECK = "novelty_or_root_cause_check"


def normalized(value):
    return re.sub(r'[\W_]+', '', value.casefold()) if isinstance(value, str) else ""


def substantive(value):
    word = normalized(value)
    return bool(word) and word not in {
        "na", "none", "null", "todo", "tbd", "unknown", "无", "略", "不适用",
        "暂无", "待补充", "待定", "同上", "已完成", "已解决", "已确认", "已验证",
        "下次注意", "以后注意", "继续优化", "加强验证", "避免再犯", "提升效率",
        "提高质量", "有价值", "为什么", "是否正确", "有无证据", "见上文",
    }


def categories():
    # The reference table owns the taxonomy, including future additions.
    text = REFERENCE.read_text(encoding="utf-8")
    table = text.partition("### 根因分类表")[2].partition("| 根因类型 |")[2]
    return {row.split("|")[1].strip() for row in table.split("\n\n", 1)[0].splitlines()
            if row.startswith("|") and not row.startswith("|-")}


def search_record(text):
    if re.search(r"未检索|未查重|检索失败|未执行|memory|memories|记忆存储", text, re.I):
        return False
    command = re.search(r"search-vault|query-session-history|检索|查重|搜索|\brg\b|\bgrep\b|\bsearch\b", text, re.I)
    if not command:
        return False
    query = text[command.end():]
    result = re.search(r"未?命中|条结果|无结果|已存在|未找到|零结果|\bhits?\b|\bmatches\b", query, re.I)
    return bool(result and substantive(query[:result.start()]))


def issues(row, records):
    key, check, state = row["question_key"], row[CHECK], row["terminal_state"]
    if state not in STATES[key]:
        yield "terminal_state 与问题不匹配"
    if len({normalized(row[field]) for field in PROSE}) != len(PROSE):
        yield "初答、反问、修正和价值点不可照抄"
    if key == KNOWLEDGE:
        if check == "novelty=unverified":
            if row["destination"] != "case" or state != "no-action":
                yield "未验证知识只能 case + no-action"
        elif check not in ("novelty=verified", "already-known"):
            yield "未知 novelty 分类"
        elif not any(map(search_record, records)):
            yield "缺少检索命令及命中结果"
        if row["destination"] not in ("case", "knowledge-base"):
            yield "未知知识 destination"
    elif key == ERROR:
        if check == "symptom-only":
            if state != "blocked-with-reason":
                yield "只有表象需继续追问或 blocked-with-reason"
        else:
            category = re.fullmatch(r"root-cause(?:\s*[:：=]\s*(.+))?", check)
            names = categories()
            if not category or not (category[1] in names if category[1] else
                                    any(name in row["revised_answer"] for name in names)):
                yield "缺少 reference.md 根因分类表中的 root-cause 类别"
    elif key == WORKFLOW:
        if not any(re.search(r"skill|技能", text, re.I) and
                   re.search(r"列表|检索|查找|搜索|description|描述|SKILL\.md|清单", text, re.I)
                   for text in records):
            yield "缺少已有 skill 覆盖检查证据"
        if state == "needs-user-confirmation":
            occurrences = {normalized(text) for text in records if
                           re.search(r"任务|会话|第.+次|session|task", text, re.I)}
            if len(occurrences) < 2:
                yield "工作流提议需两条不同的任务出现证据"


def validate(data):
    """Return errors. References prove local traceability, not source authenticity."""
    if not isinstance(data, dict) or not all(isinstance(data.get(k), list)
                                             for k in ("evidence", "answers")):
        return ["需要 JSON 对象和 evidence、answers 数组"]
    errors, index, seen, na = [], {}, {}, set()
    for i, item in enumerate(data["evidence"]):
        if not isinstance(item, dict) or not normalized(item.get("id")) or not substantive(item.get("text")):
            errors.append(f"evidence[{i}] 需要有效 id 和具体 text")
        elif item["id"] in index:
            errors.append(f"evidence[{i}] 重复 id")
        else:
            index[item["id"]] = item["text"]
    for i, row in enumerate(data["answers"]):
        key = row.get("question_key") if isinstance(row, dict) else None
        if not isinstance(key, str) or key not in STATES:
            errors.append(f"answers[{i}] 未知 question_key")
            continue
        label = f"answers[{i}] {key}"
        seen[key] = seen.get(key, 0) + 1
        if "na_reason" in row:
            na.add(key)
            if set(row) != {"question_key", "na_reason"} or not substantive(row["na_reason"]):
                errors.append(f"{label} 仅填 na_reason 及具体理由，不可混填答案")
            continue
        fields = (*PROSE, CHECK, "destination", "terminal_state")
        missing = [field for field in fields if not substantive(row.get(field))]
        if missing:
            errors.append(f"{label} 缺失或套话 {', '.join(missing)}")
        refs = row.get("evidence")
        if (not isinstance(refs, list) or not refs or
                any(not isinstance(ref, str) or ref not in index for ref in refs)
                or len(set(refs)) != len(refs)):
            errors.append(f"{label} evidence 需引用存在且不重复的证据 id")
        elif not missing:
            errors.extend(f"{label} {issue}" for issue in issues(row, [index[r] for r in refs]))
    for key in STATES:
        if key not in seen:
            errors.append(f"缺少 {key}")
        elif key in na and seen[key] > 1:
            errors.append(f"{key} 不可重复或混用 N/A")
        elif key in (KNOWLEDGE, ERROR) and seen[key] > 5:
            errors.append(f"{key} 最多五条")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="JSON 文件或 - 读取标准输入")
    filename = parser.parse_args(argv).file
    try:
        raw = sys.stdin.read() if filename == "-" else Path(filename).read_text(encoding="utf-8")
        errors = validate(json.loads(raw))
    except (ValueError, OSError) as exc:
        errors = [str(exc)]
    print(json.dumps({"ok": not errors, "errors": errors}, ensure_ascii=False))
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
