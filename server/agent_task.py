"""考研英语每日学习任务执行器（Beta B1）。

固定 5 个有序步骤：diagnose -> select -> evidence -> compose -> persist。
事实、引用与工具调用全部由确定性工具产生，LLM 只能润色组装后的文字。
任何业务步骤异常：该步 failed、后续业务步骤 skipped、任务 degraded 并记录原因，
接口层始终返回结构化结果而不是 500。
"""
import json
import sqlite3
import time
import uuid
from datetime import datetime
from typing import Any, Callable

from db import (
    create_agent_task,
    find_today_agent_task,
    get_agent_task,
    list_agent_tasks,
    update_agent_task_steps,
)
from llm import is_configured, polish_chat
from tools import check_syllabus_vocab, get_report, search_past_exams

TASK_TYPE_DAILY = "daily_study"
SUPPORTED_TASK_TYPES = {TASK_TYPE_DAILY}
EVIDENCE_TOOL = "search_past_exams+check_syllabus_vocab"


class AgentTaskError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _step(
    name: str,
    tool: str,
    args: dict[str, Any],
    started: float,
    *,
    status: str = "ok",
    summary: str = "",
    citations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "step": name,
        "tool": tool,
        "args": args,
        "summary": summary,
        "duration_ms": max(1, int((time.perf_counter() - started) * 1000))
        if status != "skipped"
        else 0,
        "status": status,
        "citations": citations or [],
    }


def _skipped(name: str, tool: str, reason: str) -> dict[str, Any]:
    return {
        "step": name,
        "tool": tool,
        "args": {},
        "summary": reason,
        "duration_ms": 0,
        "status": "skipped",
        "citations": [],
    }


def _execute(
    name: str,
    tool: str,
    args: dict[str, Any],
    func: Callable[[], tuple[Any, str, list[dict[str, Any]]]],
) -> tuple[dict[str, Any], Any]:
    started = time.perf_counter()
    try:
        value, summary, citations = func()
        return _step(name, tool, args, started, summary=summary, citations=citations), value
    except Exception as exc:
        message = str(exc) if isinstance(exc, AgentTaskError) else f"{type(exc).__name__}: {exc}"
        return _step(name, tool, args, started, status="failed", summary=message), None


def _diagnose(conn: sqlite3.Connection):
    report = get_report(conn)
    weak = report.get("weak_types") or []
    due = report.get("due_words") or []
    summary = (
        f"累计 {report.get('total', 0)} 题，正确率 {int(report.get('accuracy', 0) * 100)}%，"
        f"薄弱题型 {len(weak)} 类，到期词 {len(due)} 个"
    )
    return report, summary, []


def _select_words(conn: sqlite3.Connection, report: dict[str, Any]) -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = []
    for item in (report.get("due_words") or [])[:5]:
        words.append(
            {
                "spelling": item.get("spelling", ""),
                "meaning": item.get("meaning", ""),
                "source": "单词本到期",
            }
        )
    if words:
        return words

    rows = conn.execute(
        "SELECT spelling, meaning FROM user_vocab_book "
        "ORDER BY created_at DESC, id DESC LIMIT 3"
    ).fetchall()
    for row in rows:
        words.append(
            {"spelling": row["spelling"], "meaning": row["meaning"], "source": "单词本最近"}
        )
    if words:
        return words

    rows = conn.execute(
        "SELECT word, basic_meaning, rare_meaning FROM syllabus_vocabulary "
        "WHERE enabled = 1 ORDER BY exam_frequency DESC, word LIMIT 3"
    ).fetchall()
    for row in rows:
        meaning = row["basic_meaning"]
        if row["rare_meaning"]:
            meaning = f"{meaning}；熟词僻义：{row['rare_meaning']}"
        words.append({"spelling": row["word"], "meaning": meaning, "source": "大纲高频词"})
    return words


def _select(conn: sqlite3.Connection, report: dict[str, Any]):
    passage = conn.execute(
        "SELECT id, year, exam_type, text_number, source_note FROM exam_passages "
        "WHERE publication_status = 'published' "
        "ORDER BY year DESC, text_number, id LIMIT 1"
    ).fetchone()
    if not passage:
        raise AgentTaskError("empty_bank", "当前没有已发布的真题篇章")
    sentence = conn.execute(
        "SELECT id, text, grammar_tags, source_label FROM exam_sentences "
        "WHERE passage_id = ? ORDER BY length(text) DESC, sentence_index LIMIT 1",
        (passage["id"],),
    ).fetchone()
    question = conn.execute(
        "SELECT id, number, content, question_type, options_json, source_sentence_id "
        "FROM exam_questions WHERE passage_id = ? ORDER BY number LIMIT 1",
        (passage["id"],),
    ).fetchone()
    if not sentence or not question:
        raise AgentTaskError("empty_bank", "当前篇章缺少可用句子或题目")
    material = {
        "passage": dict(passage),
        "sentence": dict(sentence),
        "question": dict(question),
        "words": _select_words(conn, report),
    }
    summary = (
        f"选定 {passage['year']} {passage['exam_type']} Text {passage['text_number']}："
        f"1 个长难句、第 {question['number']} 题、{len(material['words'])} 个词"
    )
    return material, summary, []


def _evidence(conn: sqlite3.Connection, material: dict[str, Any]):
    entries, vocab_trace = check_syllabus_vocab(conn, material["sentence"]["text"])
    hits = [entry for entry in entries if entry["in_syllabus"]][:12]
    material["vocabulary"] = hits
    tags = json.loads(material["sentence"].get("grammar_tags") or "[]")
    citations, citation_trace = search_past_exams(conn, grammar=tags[:2], limit=3)
    own = {
        "id": material["sentence"]["id"],
        "source": material["sentence"]["source_label"],
        "year": material["passage"]["year"],
        "exam_type": material["passage"]["exam_type"],
        "text": material["sentence"]["text"],
        "grammar_tags": tags,
    }
    ordered = [own] + [item for item in citations if item["id"] != own["id"]]
    ordered = ordered[:4]
    material["citations"] = ordered
    summary = (
        f"{vocab_trace['summary']}；{citation_trace['summary']}，"
        f"绑定当前句共 {len(ordered)} 条"
    )
    return ordered, summary, ordered


def _compose(conn: sqlite3.Connection, report: dict[str, Any], material: dict[str, Any]):
    words = material["words"]
    sentence = material["sentence"]
    question = material["question"]
    weak = report.get("weak_types") or []
    sections = [
        {
            "title": "今日诊断",
            "items": [
                f"累计练习 {report.get('total', 0)} 题，正确率 {int(report.get('accuracy', 0) * 100)}%",
                "薄弱题型：" + (", ".join(item["type"] for item in weak) if weak else "暂无，保持节奏"),
                f"到期词 {len(report.get('due_words') or [])} 个",
            ],
        },
        {
            "title": "今日词汇",
            "items": [f"{item['spelling']}：{item['meaning']}（{item['source']}）" for item in words],
        },
        {
            "title": "长难句精炼",
            "body": sentence["text"],
            "code": " / ".join(json.loads(sentence.get("grammar_tags") or "[]")) or "未标注语法标签",
        },
        {
            "title": "真题演练",
            "body": f"第 {question['number']} 题（{question['question_type']}）：{question['content']}",
            "items": [
                f"{key}. {value}"
                for key, value in json.loads(question.get("options_json") or "{}").items()
            ],
        },
        {
            "title": "引用出处",
            "items": [
                f"[出处：{item['source']}] {item['text'][:110]}"
                for item in material.get("citations", [])
            ],
        },
    ]
    result = {
        "intro": (
            f"今天的考研英语学习任务已生成：{len(words)} 个词、1 个长难句、1 道真题，"
            "全部结论可回溯到工具结果。"
        ),
        "sections": sections,
        "citations": material.get("citations", []),
    }
    return result, f"组装 {len(sections)} 个板块，引用 {len(result['citations'])} 条", result["citations"]


def _finish(
    conn: sqlite3.Connection,
    task_id: str,
    created_at: str,
    status: str,
    steps: list[dict[str, Any]],
    result: dict[str, Any],
    llm_used: bool,
    input_payload: dict[str, Any],
    reason: str = "",
) -> dict[str, Any]:
    persist_started = time.perf_counter()
    persist_step = _step(
        "persist",
        "persist_task",
        {"task_id": task_id},
        persist_started,
        summary=f"任务落库，共 {len(steps) + 1} 步",
    )
    all_steps = [*steps, persist_step]
    final_status = status
    final_reason = reason
    try:
        create_agent_task(
            conn,
            task_id=task_id,
            task_type=TASK_TYPE_DAILY,
            status=status,
            input_payload=input_payload,
            steps=all_steps,
            result=result,
            llm_used=llm_used,
            reason=reason,
            created_at=created_at,
            finished_at=_now(),
        )
        persist_step["duration_ms"] = max(
            1, int((time.perf_counter() - persist_started) * 1000)
        )
        persist_step["summary"] = f"任务已落库，共 {len(all_steps)} 步"
        update_agent_task_steps(conn, task_id, all_steps)
    except Exception as exc:
        persist_step["status"] = "failed"
        persist_step["summary"] = f"{type(exc).__name__}: {exc}"
        final_status = "degraded"
        final_reason = (final_reason + "；" if final_reason else "") + f"落库失败：{exc}"
    return {
        "task_id": task_id,
        "task_type": TASK_TYPE_DAILY,
        "status": final_status,
        "input": input_payload,
        "steps": all_steps,
        "result": result,
        "llm_used": llm_used,
        "reason": final_reason,
        "created_at": created_at,
        "finished_at": _now(),
        "reused": False,
    }


def run_daily_study(conn: sqlite3.Connection, *, force: bool = False) -> dict[str, Any]:
    if not force:
        try:
            existing = find_today_agent_task(
                conn, TASK_TYPE_DAILY, datetime.now().date().isoformat()
            )
        except sqlite3.OperationalError:
            existing = None
        if existing:
            return {**existing, "reused": True}

    task_id = f"task_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
    created_at = _now()
    input_payload = {"force": force}
    steps: list[dict[str, Any]] = []

    diagnose_step, report = _execute("diagnose", "get_report", {}, lambda: _diagnose(conn))
    steps.append(diagnose_step)
    if report is None:
        steps.extend(
            [
                _skipped("select", "select_material", "诊断失败，任务降级"),
                _skipped("evidence", EVIDENCE_TOOL, "诊断失败，任务降级"),
                _skipped("compose", "compose_study_result", "诊断失败，任务降级"),
            ]
        )
        result = {"intro": "任务降级：无法读取学习报告。", "sections": [], "citations": []}
        return _finish(
            conn, task_id, created_at, "degraded", steps, result, False,
            input_payload, diagnose_step["summary"],
        )

    select_step, material = _execute("select", "select_material", {}, lambda: _select(conn, report))
    steps.append(select_step)
    if material is None:
        steps.extend(
            [
                _skipped("evidence", EVIDENCE_TOOL, "选题失败，任务降级"),
                _skipped("compose", "compose_study_result", "选题失败，任务降级"),
            ]
        )
        result = {"intro": "任务降级：当前没有可用的已发布真题。", "sections": [], "citations": []}
        return _finish(
            conn, task_id, created_at, "degraded", steps, result, False,
            input_payload, select_step["summary"],
        )

    evidence_step, _ = _execute("evidence", EVIDENCE_TOOL, {}, lambda: _evidence(conn, material))
    evidence_step["args"] = {"sentence_id": material["sentence"]["id"]}
    steps.append(evidence_step)
    if evidence_step["status"] != "ok":
        steps.append(_skipped("compose", "compose_study_result", "取证失败，任务降级"))
        result = {"intro": "任务降级：取证步骤失败。", "sections": [], "citations": []}
        return _finish(
            conn, task_id, created_at, "degraded", steps, result, False,
            input_payload, evidence_step["summary"],
        )

    compose_step, result = _execute(
        "compose", "compose_study_result", {}, lambda: _compose(conn, report, material)
    )
    steps.append(compose_step)

    llm_used = False
    reason = ""
    if result is None:
        result = {"intro": "任务降级：组装步骤失败。", "sections": [], "citations": []}
        reason = compose_step["summary"]
    elif is_configured():
        try:
            polished = polish_chat("生成今日考研英语学习任务", result)
        except Exception:
            polished = None
        if polished:
            result["intro"] = polished["intro"]
            result["sections"] = polished["sections"]
            llm_used = True

    status = "degraded" if reason else "succeeded"
    return _finish(
        conn, task_id, created_at, status, steps, result, llm_used, input_payload, reason
    )


def list_tasks(conn: sqlite3.Connection, status: str = "", limit: int = 20) -> dict[str, Any]:
    return {"items": list_agent_tasks(conn, status, limit)}


def get_task(conn: sqlite3.Connection, task_id: str) -> dict[str, Any] | None:
    return get_agent_task(conn, task_id)