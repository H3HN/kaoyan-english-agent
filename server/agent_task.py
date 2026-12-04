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
from plan import get_or_create_settings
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


def _diagnose(conn: sqlite3.Connection, user_id: int):
    report = get_report(conn, user_id)
    weak = report.get("weak_types") or []
    due = report.get("due_words") or []
    summary = (
        f"累计 {report.get('total', 0)} 题，正确率 {int(report.get('accuracy', 0) * 100)}%，"
        f"薄弱题型 {len(weak)} 类，到期词 {len(due)} 个"
    )
    return report, summary, []


def _select_words(
    conn: sqlite3.Connection, user_id: int, report: dict[str, Any]
) -> list[dict[str, Any]]:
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
        "SELECT spelling, meaning FROM user_vocab_book WHERE user_id = ? "
        "ORDER BY created_at DESC, id DESC LIMIT 3",
        (user_id,),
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


def _recent_question_ids(
    conn: sqlite3.Connection, user_id: int, limit: int = 3
) -> list[str]:
    ids: list[str] = []
    try:
        rows = conn.execute(
            "SELECT result_json FROM agent_tasks WHERE user_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    except sqlite3.OperationalError:
        return ids
    for row in rows:
        try:
            payload = json.loads(row["result_json"])
        except (json.JSONDecodeError, TypeError):
            continue
        question_id = (payload.get("targets") or {}).get("question_id")
        if question_id:
            ids.append(str(question_id))
    return ids


def _select(
    conn: sqlite3.Connection,
    user_id: int,
    report: dict[str, Any],
    exclude_question_ids: list[str] | set[str] | None = None,
):
    settings = get_or_create_settings(conn, user_id)
    preferred_exam = (settings.get("exam_type") or "").strip()
    excluded = {str(item) for item in (exclude_question_ids or []) if item}

    base_sql = (
        "SELECT q.id, q.number, q.question_type, q.content, q.options_json, "
        "q.source_sentence_id, p.id AS passage_id, p.year, p.exam_type, "
        "p.text_number, p.source_note "
        "FROM exam_questions q JOIN exam_passages p ON p.id = q.passage_id "
        "WHERE p.publication_status = 'published'"
    )
    if preferred_exam:
        rows = conn.execute(
            base_sql + " AND p.exam_type = ?", (preferred_exam,)
        ).fetchall()
        if not rows:
            rows = conn.execute(base_sql).fetchall()
    else:
        rows = conn.execute(base_sql).fetchall()
    if not rows:
        raise AgentTaskError("empty_bank", "当前没有已发布的真题篇章")

    attempted = {
        row["question_id"]
        for row in conn.execute("SELECT question_id FROM practice_records").fetchall()
    }
    weak_types = {item["type"] for item in (report.get("weak_types") or [])}
    candidates = [dict(row) for row in rows if str(row["id"]) not in excluded]
    if not candidates:
        candidates = [dict(row) for row in rows]

    def rank(item: dict[str, Any]) -> tuple[int, int, int, int, str]:
        untried = item["id"] not in attempted
        weak = item["question_type"] in weak_types
        tier = 0 if (untried and weak) else 1 if untried else 2
        return (tier, -item["year"], item["text_number"], item["number"], item["id"])

    candidates.sort(key=rank)
    chosen = candidates[0]

    sentence = None
    if chosen.get("source_sentence_id"):
        sentence = conn.execute(
            "SELECT id, text, grammar_tags, source_label FROM exam_sentences "
            "WHERE id = ?",
            (chosen["source_sentence_id"],),
        ).fetchone()
    if sentence is None:
        sentence = conn.execute(
            "SELECT id, text, grammar_tags, source_label FROM exam_sentences "
            "WHERE passage_id = ? ORDER BY length(text) DESC, sentence_index LIMIT 1",
            (chosen["passage_id"],),
        ).fetchone()
    if sentence is None:
        raise AgentTaskError("empty_bank", "该篇章缺少可用句子")

    material = {
        "passage": {
            "id": chosen["passage_id"],
            "year": chosen["year"],
            "exam_type": chosen["exam_type"],
            "text_number": chosen["text_number"],
            "source_note": chosen["source_note"],
        },
        "sentence": dict(sentence),
        "question": {
            "id": chosen["id"],
            "number": chosen["number"],
            "content": chosen["content"],
            "question_type": chosen["question_type"],
            "options_json": chosen["options_json"],
            "source_sentence_id": chosen["source_sentence_id"],
        },
        "words": _select_words(conn, user_id, report),
    }
    summary = (
        f"选定 {chosen['year']} {chosen['exam_type']} Text {chosen['text_number']}："
        f"第 {chosen['number']} 题（{chosen['question_type']}）"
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
        "targets": {
            "passage_id": material["passage"]["id"],
            "passage_label": (
                f"{material['passage']['year']} {material['passage']['exam_type']} "
                f"Text {material['passage']['text_number']}"
            ),
            "sentence_id": material["sentence"]["id"],
            "sentence_preview": material["sentence"]["text"][:80],
            "question_id": material["question"]["id"],
            "question_number": material["question"]["number"],
            "question_type": material["question"]["question_type"],
            "words": material["words"],
        },
    }
    return result, f"组装 {len(sections)} 个板块，引用 {len(result['citations'])} 条", result["citations"]


def _finish(
    conn: sqlite3.Connection,
    user_id: int,
    task_id: str,
    created_at: str,
    status: str,
    steps: list[dict[str, Any]],
    result: dict[str, Any],
    llm_used: bool,
    input_payload: dict[str, Any],
    reason: str = "",
    step_sink: Callable[[dict[str, Any]], None] | None = None,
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
            user_id=user_id,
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
    if step_sink is not None:
        step_sink(persist_step)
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


def iter_daily_study(
    conn: sqlite3.Connection, user_id: int, *, force: bool = False
):
    """Yield ("step", step) after each completed step, then ("done", task)."""
    if not force:
        try:
            existing = find_today_agent_task(
                conn, user_id, TASK_TYPE_DAILY, datetime.now().date().isoformat()
            )
        except sqlite3.OperationalError:
            existing = None
        if existing:
            yield ("done", {**existing, "reused": True})
            return

    task_id = f"task_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
    created_at = _now()
    input_payload = {"force": force}
    steps: list[dict[str, Any]] = []

    diagnose_step, report = _execute(
        "diagnose", "get_report", {}, lambda: _diagnose(conn, user_id)
    )
    steps.append(diagnose_step)
    yield ("step", diagnose_step)
    if report is None:
        for skipped in (
            _skipped("select", "select_material", "诊断失败，任务降级"),
            _skipped("evidence", EVIDENCE_TOOL, "诊断失败，任务降级"),
            _skipped("compose", "compose_study_result", "诊断失败，任务降级"),
        ):
            steps.append(skipped)
            yield ("step", skipped)
        result = {"intro": "任务降级：无法读取学习报告。", "sections": [], "citations": []}
        events: list[dict[str, Any]] = []
        task = _finish(
            conn, user_id, task_id, created_at, "degraded", steps, result, False,
            input_payload, diagnose_step["summary"], step_sink=events.append,
        )
        for event in events:
            yield ("step", event)
        yield ("done", task)
        return

    exclude_ids = _recent_question_ids(conn, user_id) if force else []
    select_step, material = _execute(
        "select", "select_material", {},
        lambda: _select(conn, user_id, report, exclude_ids),
    )
    steps.append(select_step)
    yield ("step", select_step)
    if material is None:
        for skipped in (
            _skipped("evidence", EVIDENCE_TOOL, "选题失败，任务降级"),
            _skipped("compose", "compose_study_result", "选题失败，任务降级"),
        ):
            steps.append(skipped)
            yield ("step", skipped)
        result = {"intro": "任务降级：当前没有可用的已发布真题。", "sections": [], "citations": []}
        events = []
        task = _finish(
            conn, user_id, task_id, created_at, "degraded", steps, result, False,
            input_payload, select_step["summary"], step_sink=events.append,
        )
        for event in events:
            yield ("step", event)
        yield ("done", task)
        return

    evidence_step, _ = _execute("evidence", EVIDENCE_TOOL, {}, lambda: _evidence(conn, material))
    evidence_step["args"] = {"sentence_id": material["sentence"]["id"]}
    steps.append(evidence_step)
    yield ("step", evidence_step)
    if evidence_step["status"] != "ok":
        skipped = _skipped("compose", "compose_study_result", "取证失败，任务降级")
        steps.append(skipped)
        yield ("step", skipped)
        result = {"intro": "任务降级：取证步骤失败。", "sections": [], "citations": []}
        events = []
        task = _finish(
            conn, user_id, task_id, created_at, "degraded", steps, result, False,
            input_payload, evidence_step["summary"], step_sink=events.append,
        )
        for event in events:
            yield ("step", event)
        yield ("done", task)
        return

    compose_step, result = _execute(
        "compose", "compose_study_result", {}, lambda: _compose(conn, report, material)
    )
    steps.append(compose_step)
    yield ("step", compose_step)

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
    events = []
    task = _finish(
        conn, user_id, task_id, created_at, status, steps, result, llm_used, input_payload, reason,
        step_sink=events.append,
    )
    for event in events:
        yield ("step", event)
    yield ("done", task)


def run_daily_study(
    conn: sqlite3.Connection, user_id: int, *, force: bool = False
) -> dict[str, Any]:
    final_task: dict[str, Any] | None = None
    for event_type, payload in iter_daily_study(conn, user_id, force=force):
        if event_type == "done":
            final_task = payload
    if final_task is None:
        raise AgentTaskError("task_failed", "任务未产生结果")
    return final_task


def list_tasks(
    conn: sqlite3.Connection, user_id: int, status: str = "", limit: int = 20
) -> dict[str, Any]:
    return {"items": list_agent_tasks(conn, user_id, status, limit)}


def get_task(
    conn: sqlite3.Connection, user_id: int, task_id: str
) -> dict[str, Any] | None:
    return get_agent_task(conn, user_id, task_id)