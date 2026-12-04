"""领域定制前后对比实验（Beta B2）。

同一份材料分别交给通用提示词与领域提示词生成，四项指标全部由代码统计：
term_hits（领域术语命中）、structure_score（结构完整度）、citation_count（引用条数）、
json_valid（是否可解析为 JSON）。未配置模型 Key 时返回 skipped，不做任何估算。
"""
import json
import re
import sqlite3
from typing import Any, Callable

from llm import complete_json, is_configured
from prompts import COMPARE_PROMPTS, COMPARE_REQUIREMENT
from tools import get_question, get_sentence

SENTENCE_FIELDS = ["main", "clauses", "modifiers", "translation", "grammar"]
OPTION_FIELDS = ["question_type", "location", "analysis", "steps"]

SENTENCE_CONTRACT = """输出 JSON 字段：
{"main": "句子主干", "clauses": ["从句及类型"], "modifiers": ["修饰成分"], "translation": "中文翻译", "grammar": ["语法点"]}"""

OPTION_CONTRACT = """输出 JSON 字段：
{"question_type": "题型", "location": "原文定位", "analysis": {"A": "说明", "B": "说明", "C": "说明", "D": "说明"}, "steps": ["解题步骤"]}"""

DOMAIN_TERMS = [
    "主干", "从句", "修饰", "同义替换", "干扰项", "陷阱", "出处", "定位",
    "正确选项", "排除", "语法", "长难句", "偷换概念", "扩大范围", "缩小范围",
    "正反混淆", "无中生有", "过度推理", "张冠李戴", "熟词僻义", "考频",
]

CITATION_RE = re.compile(r"\[出处：[^\]]+\]|第\s*\d+\s*段第\s*\d+\s*句")


def _parse_json(raw: str) -> dict[str, Any] | None:
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            parsed = json.loads(text[start : end + 1])
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def _count_terms(text: str) -> int:
    lowered = (text or "").lower()
    return sum(lowered.count(term.lower()) for term in DOMAIN_TERMS)


def _structure_score(parsed: dict[str, Any] | None, fields: list[str]) -> int:
    if not isinstance(parsed, dict):
        return 0
    present = 0
    for field in fields:
        value = parsed.get(field)
        if value not in (None, "", [], {}):
            present += 1
    return int(round(present / len(fields) * 100))


def _citation_count(text: str) -> int:
    return len(CITATION_RE.findall(text or ""))


def _evaluate(raw: str | None, fields: list[str]) -> dict[str, Any]:
    text = raw or ""
    parsed = _parse_json(text)
    return {
        "raw": text[:2000],
        "parsed": parsed,
        "metrics": {
            "term_hits": _count_terms(text),
            "structure_score": _structure_score(parsed, fields),
            "citation_count": _citation_count(text),
            "json_valid": parsed is not None,
        },
    }



def _material(
    conn: sqlite3.Connection, kind: str, item_id: str
) -> tuple[str, str, list[str]]:
    if kind == "sentence":
        sentence = get_sentence(conn, item_id)
        if not sentence:
            raise LookupError("sentence not found")
        tags = "、".join(sentence["grammar_tags"]) or "无"
        return (
            f"材料类型：考研英语长难句\n出处：{sentence['source']}\n句子：{sentence['text']}\n语法标签：{tags}",
            SENTENCE_CONTRACT,
            SENTENCE_FIELDS,
        )
    question = get_question(conn, item_id)
    if not question:
        raise LookupError("question not found")
    options = "\n".join(f"{key}. {value}" for key, value in question["options"].items())
    return (
        f"材料类型：考研英语阅读理解题\n出处：{question['year']} {question['exam_type']} Text {question['text_number']} 第 {question['number']} 题\n"
        f"题干：{question['content']}\n{options}\n正确答案：{question['correct_answer']}",
        OPTION_CONTRACT,
        OPTION_FIELDS,
    )


def compare(
    conn: sqlite3.Connection,
    kind: str,
    item_id: str,
    generator: Callable[[str, str], str | None] | None = None,
) -> dict[str, Any]:
    if kind not in ("sentence", "option"):
        raise ValueError("kind must be sentence or option")
    material, contract, fields = _material(conn, kind, item_id)
    if not is_configured():
        return {
            "status": "skipped",
            "kind": kind,
            "id": item_id,
            "reason": "未配置 LLM_API_KEY，无法执行真实对比；指标不做估算。",
            "generic": None,
            "domain": None,
            "delta": None,
        }

    generate = generator or complete_json
    user_prompt = f"{material}\n\n{contract}\n\n{COMPARE_REQUIREMENT}"
    generic_raw = generate(COMPARE_PROMPTS["generic"][kind], user_prompt)
    domain_raw = generate(COMPARE_PROMPTS["domain"][kind], user_prompt)
    if generic_raw is None or domain_raw is None:
        return {
            "status": "failed",
            "kind": kind,
            "id": item_id,
            "reason": "至少一组生成失败，未产出对比指标。",
            "generic": None,
            "domain": None,
            "delta": None,
        }

    generic = _evaluate(generic_raw, fields)
    domain = _evaluate(domain_raw, fields)
    delta = {
        key: domain["metrics"][key] - generic["metrics"][key]
        if isinstance(generic["metrics"][key], int) and isinstance(domain["metrics"][key], int)
        else (domain["metrics"][key] and not generic["metrics"][key])
        for key in ("term_hits", "structure_score", "citation_count", "json_valid")
    }
    return {
        "status": "ok",
        "kind": kind,
        "id": item_id,
        "generic": generic,
        "domain": domain,
        "delta": delta,
    }