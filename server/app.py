import json
import os
import re
import secrets
import sqlite3
import sys
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from db import connect, init_db
import auth
import rate_limit
from agent_compare import compare as compare_agent_modes
from agent_task import (
    SUPPORTED_TASK_TYPES,
    get_task,
    iter_daily_study,
    list_tasks,
    run_daily_study,
)
from admin_api import (
    create_trap_rule as admin_create_trap,
    create_vocab_entry as admin_create_vocab,
    expected_admin_token,
    get_stats as admin_stats,
    get_vocab_entry as admin_get_vocab,
    get_monitor as admin_get_monitor,
    import_document as admin_import_document,
    list_events as admin_list_events,
    list_passages as admin_list_passages,
    list_trap_rules as admin_list_traps,
    list_vocab_entries as admin_list_vocab,
    passage_detail as admin_passage_detail,
    run_transition as admin_run_transition,
    set_vocab_enabled as admin_set_vocab_enabled,
    update_trap_rule as admin_update_trap,
    update_vocab_entry as admin_update_vocab,
)
from exam_import import LETTERS
from llm import (
    analyze_sentence_breakdown,
    status as llm_status,
)
from plan import (
    generate_plan,
    get_insights,
    get_or_create_settings,
    get_plan,
    mark_item_done,
    update_settings,
)
from question_bank import BankError
from tools import (
    add_to_vocab_book,
    check_syllabus_vocab,
    get_meta,
    get_question,
    get_rare_words,
    get_report,
    get_state,
    get_trap_rules,
    list_questions,
    list_sentences,
    list_vocab,
    record_option_attempt,
    remove_word,
    review_word,
    search_past_exams,
    search_vocab,
)
from workflows import run_chat_workflow, run_options_workflow, run_sentence_workflow


BASE_DIR = Path(__file__).resolve().parent
WEB_DIST = BASE_DIR.parent / "web" / "dist"


def _security_warnings() -> None:
    if os.getenv("ADMIN_TOKEN", "dev-admin").strip() == "dev-admin":
        print(
            "[SECURITY] ADMIN_TOKEN 仍为默认值 dev-admin；公网部署前必须修改 server/.env。",
            file=sys.stderr,
        )
    if os.getenv("DEFAULT_USER_PASSWORD", "demo123456") == "demo123456":
        print(
            "[SECURITY] 默认演示账号密码仍为 demo123456；公网部署前请修改。",
            file=sys.stderr,
        )
    print(
        "[SECURITY] 当前会话使用随机 Token + 数据库存储，无需签名密钥；"
        "如改用 JWT 再配置 SESSION_SECRET。",
        file=sys.stderr,
    )
    if COOKIE_SECURE is False:
        print(
            "[SECURITY] Cookie Secure 未启用：纯 http://IP:8000 可用；"
            "HTTPS 域名部署请设 COOKIE_SECURE=1。",
            file=sys.stderr,
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    _security_warnings()
    yield


app = FastAPI(
    title="研英智学 Agent API",
    description="考研英语领域知识库、工具调用与工作流服务",
    version="1.1.0-beta",
    lifespan=lifespan,
)


def _rate_limit_value() -> int:
    raw = os.getenv("LLM_RATE_LIMIT_PER_MIN", "30").strip()
    try:
        return int(raw)
    except ValueError:
        return 30


LIMITER = rate_limit.SlidingWindowLimiter(_rate_limit_value())


def _cors_origins() -> list[str]:
    raw = os.getenv(
        "CORS_ORIGINS",
        "http://127.0.0.1:8000,http://localhost:8000,"
        "http://127.0.0.1:5173,http://localhost:5173",
    ).strip()
    return [item.strip() for item in raw.split(",") if item.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    request_id = getattr(request.state, "request_id", "")
    # Keep the retired import routes' 410 contract unchanged.
    if exc.status_code == 410:
        return JSONResponse(
            status_code=410,
            content={"detail": exc.detail},
            headers=exc.headers,
        )
    detail = exc.detail
    if isinstance(detail, dict):
        detail = {**detail, "request_id": request_id}
    else:
        detail = {"message": detail, "request_id": request_id}
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": detail},
        headers=exc.headers,
    )


def get_db():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


DB = Annotated[sqlite3.Connection, Depends(get_db)]

SESSION_COOKIE = "kaoyan_session"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "0").strip().lower() in ("1", "true", "yes")
ALLOW_REGISTRATION = os.getenv("ALLOW_REGISTRATION", "1").strip().lower() in (
    "1",
    "true",
    "yes",
)


class AuthRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=6, max_length=72)


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=auth.SESSION_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )


def require_user(
    conn: DB,
    session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict[str, Any]:
    if not session:
        raise HTTPException(status_code=401, detail="请先登录")
    user = auth.get_user_by_session(conn, session)
    if user is None:
        raise HTTPException(status_code=401, detail="登录已失效，请重新登录")
    return user


USER = Annotated[dict[str, Any], Depends(require_user)]


def require_llm_quota_user(user: USER) -> None:
    if not LIMITER.allow(f"user:{user['id']}"):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")


def require_llm_quota_ip(request: Request) -> None:
    host = request.client.host if request.client else "unknown"
    if not LIMITER.allow(f"ip:{host}"):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")


@app.post("/api/auth/register")
def auth_register(payload: AuthRequest, response: Response, conn: DB):
    if not ALLOW_REGISTRATION:
        raise HTTPException(status_code=403, detail="当前未开放注册")
    try:
        user = auth.create_user(conn, payload.username.strip(), payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    token = auth.create_session(conn, user["id"])
    _set_session_cookie(response, token)
    return {"user": user}


@app.post("/api/auth/login")
def auth_login(payload: AuthRequest, response: Response, conn: DB):
    user = auth.authenticate(conn, payload.username.strip(), payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    auth.purge_expired_sessions(conn)
    token = auth.create_session(conn, user["id"])
    _set_session_cookie(response, token)
    return {"user": user}


@app.post("/api/auth/logout")
def auth_logout(
    response: Response,
    conn: DB,
    session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
):
    if session:
        auth.delete_session(conn, session)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def auth_me(user: USER):
    return {"user": user}


def _team_cli_only():
    raise HTTPException(status_code=410, detail="题库管理已迁移到团队离线命令行 scripts/question_bank.py，学生接口不接受导入或管理操作")



class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    context_id: str = Field(default="", max_length=80)
    history: list[dict[str, str]] = Field(default_factory=list)


class SentenceRequest(BaseModel):
    sentence_id: str = Field(min_length=1, max_length=80)


class CustomSentenceRequest(BaseModel):
    text: str = Field(min_length=3, max_length=1200)


class OptionsRequest(BaseModel):
    question_id: str = Field(min_length=1, max_length=80)
    user_answer: str | None = Field(default=None, max_length=4)


class WordCreateRequest(BaseModel):
    spelling: str = Field(min_length=1, max_length=80)
    meaning: str = Field(min_length=1, max_length=500)
    source: str = Field(default="", max_length=200)
    context: str = Field(default="", max_length=1000)


class ReviewRequest(BaseModel):
    spelling: str = Field(min_length=1, max_length=80)
    remembered: bool


class RecordRequest(BaseModel):
    question_id: str
    question_type: str
    user_answer: str
    correct_answer: str


class VocabCheckRequest(BaseModel):
    text: str | None = None
    words: list[str] | None = None


class PlanSettingsRequest(BaseModel):
    exam_type: str = Field(default="", max_length=10)
    exam_date: str = Field(default="", max_length=10)
    daily_minutes: int = Field(default=60, ge=10, le=480)
    target_score: int = Field(default=70, ge=0, le=100)


class PlanItemDoneRequest(BaseModel):
    done: bool = True


class AgentTaskRequest(BaseModel):
    task_type: str = Field(default="daily_study", max_length=40)
    force: bool = False


class AgentCompareRequest(BaseModel):
    kind: str = Field(pattern="^(sentence|option)$")
    id: str = Field(min_length=1, max_length=80)


class AdminImportRequest(BaseModel):
    document: dict[str, Any]
    actor: str = Field(default="管理员", max_length=40)


class AdminTransitionRequest(BaseModel):
    action: str = Field(min_length=1, max_length=20)
    actor: str = Field(default="管理员", max_length=40)


class AdminVocabRequest(BaseModel):
    word: str = Field(default="", max_length=120)
    phonetic: str = Field(default="", max_length=120)
    basic_meaning: str = Field(default="", max_length=500)
    rare_meaning: str = Field(default="", max_length=500)
    exam_frequency: int = Field(default=0, ge=0, le=999)
    level: str = Field(default="基础", max_length=20)
    enabled: bool = True


class AdminVocabToggleRequest(BaseModel):
    enabled: bool


class AdminTrapRequest(BaseModel):
    name: str = Field(default="", max_length=60)
    definition: str = Field(default="", max_length=1000)
    signals: str = Field(default="", max_length=2000)
    example: str = Field(default="", max_length=2000)
    tone: str = Field(default="red", max_length=20)



@app.get("/")
def root():
    if WEB_DIST.exists():
        return FileResponse(WEB_DIST / "index.html")
    return {
        "service": "研英智学 Agent API",
        "version": "1.1.0-beta",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health")
def health(conn: DB):
    meta = get_meta(conn)
    return {"status": "ok", "database": "connected", **meta, **llm_status()}


@app.get("/api/meta")
def meta(conn: DB):
    return get_meta(conn)


@app.get("/api/state")
def state(conn: DB, user: USER):
    return get_state(conn, user["id"])


@app.get("/api/sentences")
def sentences(conn: DB):
    return {"items": list_sentences(conn)}


@app.get("/api/passages")
def passages(conn: DB):
    rows = conn.execute(
        """
        SELECT p.id, p.year, p.exam_type, p.text_number,
               LENGTH(p.text) AS char_count,
               SUBSTR(p.text, 1, 160) AS preview,
               (SELECT COUNT(*) FROM exam_sentences s WHERE s.passage_id = p.id) AS sentence_count,
               (SELECT COUNT(*) FROM exam_questions q WHERE q.passage_id = p.id) AS question_count
        FROM exam_passages p
        WHERE p.publication_status = 'published'
        ORDER BY p.year DESC, p.text_number, p.id
        """
    ).fetchall()
    groups: dict[tuple[int, str, int], dict[str, Any]] = {}
    for row in rows:
        item = {
            "id": row["id"],
            "year": row["year"],
            "exam_type": row["exam_type"],
            "text_number": row["text_number"],
            "char_count": row["char_count"],
            "preview": row["preview"],
            "sentence_count": row["sentence_count"],
            "question_count": row["question_count"],
            "imported": str(row["id"]).startswith("auto_"),
        }
        key = (item["year"], item["exam_type"], item["text_number"])
        current = groups.get(key)
        if current is None:
            groups[key] = item
            continue
        if item["imported"] and not current["imported"]:
            groups[key] = item
        elif item["imported"] == current["imported"] and item["question_count"] > current["question_count"]:
            groups[key] = item
    items = sorted(
        groups.values(),
        key=lambda item: (-item["year"], item["exam_type"], item["text_number"]),
    )
    return {"items": items}


@app.get("/api/passages/{passage_id}/sentences")
def passage_sentences(passage_id: str, conn: DB):
    passage = conn.execute(
        "SELECT id, year, exam_type, text_number, text FROM exam_passages WHERE id = ? AND publication_status = 'published'",
        (passage_id,),
    ).fetchone()
    if not passage:
        raise HTTPException(status_code=404, detail="passage not found")
    rows = conn.execute(
        """
        SELECT id, sentence_index, paragraph, text, source_label
        FROM exam_sentences WHERE passage_id = ?
        ORDER BY paragraph, sentence_index
        """,
        (passage_id,),
    ).fetchall()
    items = []
    for row in rows:
        word_count = len([word for word in re.split(r"\s+", row["text"]) if word])
        items.append(
            {
                "id": row["id"],
                "index": row["sentence_index"],
                "paragraph": row["paragraph"],
                "text": row["text"],
                "source": row["source_label"],
                "word_count": word_count,
                "is_long": word_count >= 25,
            }
        )
    return {
        "passage": {
            "id": passage["id"],
            "year": passage["year"],
            "exam_type": passage["exam_type"],
            "text_number": passage["text_number"],
        },
        "items": items,
    }


@app.get(
    "/api/sentences/{sentence_id}/breakdown",
    dependencies=[Depends(require_llm_quota_ip)],
)
def sentence_breakdown(sentence_id: str, conn: DB):
    row = conn.execute(
        "SELECT s.* FROM exam_sentences s JOIN exam_passages p ON p.id=s.passage_id WHERE s.id = ? AND p.publication_status='published'", (sentence_id,)
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="sentence not found")
    cached = conn.execute(
        "SELECT data_json, llm_used FROM sentence_breakdowns WHERE sentence_id = ?",
        (sentence_id,),
    ).fetchone()
    if cached:
        data = json.loads(cached["data_json"])
        llm_used = bool(cached["llm_used"])
        # 旧版本把降级兜底结果也写进了缓存；配置 Key 后必须重新生成，
        # 否则该句会一直停留在“第 2–5 步不可用”。
        if llm_used or not llm_status()["llm_configured"]:
            data["llmUsed"] = llm_used
            return data

    text = row["text"]
    words = [word for word in re.split(r"\s+", text) if word]
    generated = analyze_sentence_breakdown(text)
    llm_used = bool(generated)
    if generated:
        data = generated
    else:
        data = {
            "isLong": len(words) >= 25,
            "main": text,
            "mainNote": "当前为工具兜底拆解：先保留整句，再按标点与连接词人工核对从句和修饰。",
            "clauseNote": "后端未返回结构化语法树，请结合下方工具链中的词库与真题切片核对。",
            "clauses": [],
            "modifiers": [],
            "translation": "",
            "translationLayers": [],
            "grammar": [],
            "examPoints": ["先找谓语，再判断从句修饰对象。"],
            "tree": [{"role": "整句", "label": text}],
            "segments": [{"text": text, "tone": "slate", "label": ""}],
        }
    data.update(
        {
            "id": row["id"],
            "index": row["sentence_index"],
            "source": row["source_label"],
            "original": text,
            "wordCount": len(words),
            "isLong": bool(data.get("isLong", len(words) >= 25)),
        }
    )
    # 只缓存模型生成的成功结果；降级兜底不落库，配置 Key 或恢复网络后
    # 下一次打开同一句仍会重试，而不是永久返回兜底内容。
    if llm_used:
        conn.execute(
            "INSERT OR REPLACE INTO sentence_breakdowns (sentence_id, data_json, llm_used) VALUES (?, ?, 1)",
            (sentence_id, json.dumps(data, ensure_ascii=False)),
        )
        conn.commit()
    data["llmUsed"] = llm_used
    return data


@app.post("/api/sentences/custom/breakdown")
def custom_sentence_breakdown(payload: CustomSentenceRequest, user: USER):
    """拆解用户自行输入的句子；不写题库，也不落缓存。"""
    text = " ".join(payload.text.split())
    words = [word for word in text.split(" ") if word]
    if not 3 <= len(words) <= 80:
        raise HTTPException(status_code=422, detail="请输入 3–80 个单词的英文句子")

    generated = analyze_sentence_breakdown(text)
    llm_used = bool(generated)
    if generated:
        data = generated
    else:
        data = {
            "isLong": len(words) >= 25,
            "main": text,
            "mainNote": (
                "模型暂时没有返回有效拆解，请稍后重试。"
                if llm_status()["llm_configured"]
                else "自定义句子需要配置 LLM_API_KEY 后才能生成完整拆解。"
            ),
            "clauseNote": "兜底模式不提供从句与修饰划分。",
            "clauses": [],
            "modifiers": [],
            "translation": "",
            "translationLayers": [],
            "grammar": [],
            "examPoints": ["先找谓语，再判断从句修饰对象。"],
            "tree": [{"role": "整句", "label": text}],
            "segments": [{"text": text, "tone": "slate", "label": ""}],
        }
    data.update(
        {
            "id": "custom",
            "index": 0,
            "source": "自定义输入",
            "original": text,
            "wordCount": len(words),
            "isLong": bool(data.get("isLong", len(words) >= 25)),
            "llmUsed": llm_used,
        }
    )
    return data


@app.get("/api/questions")
def questions(conn: DB):
    return {"items": list_questions(conn)}


@app.get("/api/knowledge")
def knowledge(conn: DB):
    return {
        "traps": get_trap_rules(conn),
        "rare_words": get_rare_words(conn),
        "meta": get_meta(conn),
    }


@app.post("/api/workflow/sentence")
def sentence_workflow(payload: SentenceRequest, conn: DB):
    result = run_sentence_workflow(conn, payload.sentence_id)
    if not result:
        raise HTTPException(status_code=404, detail="sentence not found")
    return result


@app.post("/api/workflow/options")
def options_workflow(payload: OptionsRequest, conn: DB, user: USER):
    result = run_options_workflow(conn, user["id"], payload.question_id, payload.user_answer)
    if not result:
        raise HTTPException(status_code=404, detail="question not found")
    return result


@app.post("/api/workflow/chat", dependencies=[Depends(require_llm_quota_user)])
def chat_workflow(payload: ChatRequest, conn: DB, user: USER):
    return run_chat_workflow(
        conn, user["id"], payload.message, payload.context_id, payload.history
    )


@app.get("/api/wordbook")
def wordbook(conn: DB, user: USER):
    return {"items": get_state(conn, user["id"])["words"]}


@app.post("/api/wordbook")
def create_word(payload: WordCreateRequest, conn: DB, user: USER):
    word, trace = add_to_vocab_book(
        conn,
        user["id"],
        payload.spelling,
        context=payload.context,
        source=payload.source,
    )
    return {"ok": bool(word), "word": word, "tool_trace": trace}


@app.delete("/api/wordbook/{spelling}")
def delete_word(spelling: str, conn: DB, user: USER):
    removed = remove_word(conn, user["id"], spelling)
    if not removed:
        raise HTTPException(status_code=404, detail="word not found")
    return {"ok": True, "spelling": spelling}


@app.post("/api/wordbook/review")
def review_vocab(payload: ReviewRequest, conn: DB, user: USER):
    updated = review_word(conn, user["id"], payload.spelling, payload.remembered)
    if not updated:
        raise HTTPException(status_code=404, detail="word not found")
    return {"ok": True, "word": updated}


@app.post("/api/records")
def create_record(payload: RecordRequest, conn: DB, user: USER):
    question = get_question(conn, payload.question_id)
    if not question:
        raise HTTPException(status_code=404, detail="published question not found")
    if payload.user_answer not in LETTERS:
        raise HTTPException(status_code=422, detail="answer must be A/B/C/D")
    record, _ = record_option_attempt(conn, user["id"], question, payload.user_answer)
    return {"ok": True, "record": record}



@app.get("/api/report")
def report(conn: DB, user: USER):
    return get_report(conn, user["id"])


@app.get("/api/insights")
def insights(conn: DB, user: USER):
    return get_insights(conn, user["id"])


@app.get("/api/plan")
def plan(
    conn: DB,
    user: USER,
    week_offset: int = Query(default=0, ge=-8, le=8),
):
    return get_plan(conn, user["id"], week_offset)


@app.post("/api/plan/generate")
def plan_generate(
    conn: DB,
    user: USER,
    force: bool = Query(default=False),
):
    return generate_plan(conn, user["id"], force=force)


@app.post("/api/plan/items/{item_id}/done")
def plan_item_done(item_id: int, payload: PlanItemDoneRequest, conn: DB, user: USER):
    result = mark_item_done(conn, user["id"], item_id, payload.done)
    if result is None:
        raise HTTPException(status_code=404, detail="plan item not found")
    return result


@app.get("/api/plan/settings")
def plan_settings(conn: DB, user: USER):
    return get_or_create_settings(conn, user["id"])


@app.put("/api/plan/settings")
def plan_settings_update(payload: PlanSettingsRequest, conn: DB, user: USER):
    try:
        return update_settings(
            conn,
            user["id"],
            payload.exam_date,
            payload.daily_minutes,
            payload.target_score,
            payload.exam_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


def _assemble_full_question(
    question_row: sqlite3.Row,
    sentence_rows: dict[str, sqlite3.Row],
    passage_text: str,
) -> dict[str, Any]:
    """Assemble one /api/questions/full item from prefetched rows.

    Field contract matches the previous per-question implementation exactly,
    including the exact_quote-only display rule for the source sentence.
    """
    source = sentence_rows.get(question_row["source_sentence_id"])
    exact = question_row["location_status"] == "exact_quote"
    return {
        "id": question_row["id"],
        "number": question_row["number"],
        "questionType": question_row["question_type"],
        "content": question_row["content"],
        "options": json.loads(question_row["options_json"]),
        "correctAnswer": question_row["correct_answer"],
        "analysis": {
            key: {
                "trapType": value.get("trapType") or value.get("trap_type", ""),
                "explanation": value.get("explanation", ""),
            }
            for key, value in json.loads(question_row["analysis_json"]).items()
        },
        "steps": json.loads(question_row["steps_json"]),
        "location": source["source_label"] if source and exact else "待人工定位",
        "sourceSentence": source["text"] if source and exact else "",
        "sourceSentenceId": question_row["source_sentence_id"] if exact else None,
        "answerSource": question_row["answer_source"],
        "answerSourceNote": question_row["answer_source_note"],
        "reviewStatus": question_row["review_status"],
        "locationStatus": question_row["location_status"],
        "sourceQuote": question_row["source_quote"],
        "sourceHighlights": [],
        "passage": passage_text,
        "passageId": question_row["passage_id"],
        "year": question_row["year"],
        "examType": question_row["exam_type"],
        "textNumber": question_row["text_number"],
    }


@app.get("/api/questions/full")
def questions_full(
    conn: DB,
    year: int | None = Query(default=None, ge=2000, le=2100),
    exam_type: str = Query(default="", max_length=16),
    text_number: int | None = Query(default=None, ge=1, le=4),
    include_passage: bool = Query(default=True),
):
    """List published questions in three fixed queries (no per-question N+1).

    Optional filters mirror the reading-train cascade (year / exam_type /
    text_number). include_passage=false omits passage bodies from each item so
    a full-catalog listing stays lightweight; the passage text is then fetched
    per passage on demand instead of being repeated once per question.
    """
    clauses = ["p.publication_status='published'"]
    params: list[Any] = []
    if year is not None:
        clauses.append("q.year=?")
        params.append(year)
    if exam_type.strip():
        clauses.append("q.exam_type=?")
        params.append(exam_type.strip())
    if text_number is not None:
        clauses.append("q.text_number=?")
        params.append(text_number)
    question_rows = conn.execute(
        "SELECT q.* FROM exam_questions q JOIN exam_passages p ON p.id=q.passage_id "
        f"WHERE {' AND '.join(clauses)} "
        "ORDER BY q.year DESC, q.passage_id, q.number",
        params,
    ).fetchall()

    sentence_ids = sorted({r["source_sentence_id"] for r in question_rows if r["source_sentence_id"]})
    sentence_rows: dict[str, sqlite3.Row] = {}
    if sentence_ids:
        placeholders = ",".join("?" for _ in sentence_ids)
        for row in conn.execute(
            f"SELECT s.* FROM exam_sentences s WHERE s.id IN ({placeholders})",
            sentence_ids,
        ):
            sentence_rows[row["id"]] = row

    passage_texts: dict[str, str] = {}
    if include_passage:
        passage_ids = sorted({r["passage_id"] for r in question_rows})
        if passage_ids:
            placeholders = ",".join("?" for _ in passage_ids)
            for row in conn.execute(
                f"SELECT id, text FROM exam_passages WHERE id IN ({placeholders})",
                passage_ids,
            ):
                passage_texts[row["id"]] = row["text"]

    return {
        "items": [
            _assemble_full_question(row, sentence_rows, passage_texts.get(row["passage_id"], ""))
            for row in question_rows
        ]
    }


# The team CLI (scripts/question_bank.py) is the only ingestion path. These
# retired student-facing routes keep their 410 contract so old clients and
# documentation links keep receiving an explicit migration notice.
@app.post("/api/exams/import", dependencies=[Depends(_team_cli_only)])
def import_exam_retired():
    raise HTTPException(status_code=410, detail="题库管理已迁移到团队离线命令行 scripts/question_bank.py，学生接口不接受导入或管理操作")


@app.post("/api/exams/auto-import", dependencies=[Depends(_team_cli_only)])
def auto_import_exam_retired():
    raise HTTPException(status_code=410, detail="题库管理已迁移到团队离线命令行 scripts/question_bank.py，学生接口不接受导入或管理操作")


@app.get("/api/vocab/search")
def vocab_search(
    conn: DB,
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=20, ge=1, le=100),
):
    if not q.strip():
        return {"items": []}
    return {"items": search_vocab(conn, q.strip(), limit)}


@app.get("/api/vocab")
def vocab_browse(
    conn: DB,
    q: str = Query(default="", max_length=80),
    level: str = Query(default="", max_length=16),
    sort: str = Query(default="freq", pattern="^(freq|alpha)$"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    return list_vocab(conn, q.strip(), level.strip(), sort, offset, limit)


@app.post("/api/tools/check-vocab")
def tool_check_vocab(payload: VocabCheckRequest, conn: DB):
    if payload.words:
        entries, trace = check_syllabus_vocab(conn, payload.words)
    elif payload.text:
        entries, trace = check_syllabus_vocab(conn, payload.text)
    else:
        raise HTTPException(status_code=400, detail="text or words is required")
    return {"items": entries, "tool_trace": trace}


@app.get("/api/tools/search-exams")
def tool_search_exams(
    conn: DB,
    q: str = Query(default="", max_length=300),
    grammar: str = Query(default="", max_length=200),
    limit: int = Query(default=5, ge=1, le=20),
):
    citations, trace = search_past_exams(conn, query=q, grammar=grammar, limit=limit)
    return {"items": citations, "tool_trace": trace}


@app.post("/api/agent/compare", dependencies=[Depends(require_llm_quota_user)])
def agent_compare(payload: AgentCompareRequest, conn: DB, user: USER):
    try:
        return compare_agent_modes(conn, payload.kind, payload.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/agent/tasks", dependencies=[Depends(require_llm_quota_user)])
def agent_task_create(payload: AgentTaskRequest, conn: DB, user: USER):
    if payload.task_type not in SUPPORTED_TASK_TYPES:
        raise HTTPException(status_code=422, detail=f"unsupported task_type: {payload.task_type}")
    return run_daily_study(conn, user["id"], force=payload.force)


@app.post(
    "/api/agent/tasks/stream",
    dependencies=[Depends(require_llm_quota_user)],
)
def agent_task_stream(payload: AgentTaskRequest, conn: DB, user: USER):
    if payload.task_type not in SUPPORTED_TASK_TYPES:
        raise HTTPException(status_code=422, detail=f"unsupported task_type: {payload.task_type}")

    def event_stream():
        for kind, data in iter_daily_study(conn, user["id"], force=payload.force):
            yield f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/agent/tasks")
def agent_task_list(
    conn: DB,
    user: USER,
    status: str = Query(default="", max_length=20),
    limit: int = Query(default=20, ge=1, le=100),
):
    return list_tasks(conn, user["id"], status.strip(), limit)


@app.get("/api/agent/tasks/{task_id}")
def agent_task_detail(task_id: str, conn: DB, user: USER):
    task = get_task(conn, user["id"], task_id)
    if not task:
        raise HTTPException(status_code=404, detail="agent task not found")
    return task


@app.get("/api/agent/runs", dependencies=[Depends(_team_cli_only)])
def agent_runs_retired():
    # agent_runs rows are inspectable offline via SQLite / team tooling.
    raise HTTPException(status_code=410, detail="题库管理已迁移到团队离线命令行 scripts/question_bank.py，学生接口不接受导入或管理操作")

# ---------------------------------------------------------------------------
# B-end content console (admin gate). Student routes above stay read-only; the
# admin token only unlocks the console, it never broadens the student surface.
# ---------------------------------------------------------------------------
def require_admin(x_admin_token: str = Header(default="", alias="X-Admin-Token")):
    """Single-admin token gate; override the token with ADMIN_TOKEN."""
    if not x_admin_token or not secrets.compare_digest(
        x_admin_token, expected_admin_token()
    ):
        raise HTTPException(status_code=401, detail="管理员令牌无效，请重新解锁")
    return True


ADMIN = Annotated[bool, Depends(require_admin)]


@app.get("/api/admin/stats", dependencies=[Depends(require_admin)])
def admin_workbench_stats(conn: DB):
    return admin_stats(conn)


@app.get("/api/admin/passages", dependencies=[Depends(require_admin)])
def admin_passages(
    conn: DB,
    status: str = Query(default="", max_length=20),
    q: str = Query(default="", max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return admin_list_passages(conn, status.strip(), q, page, page_size)


@app.get("/api/admin/passages/{passage_id}", dependencies=[Depends(require_admin)])
def admin_passage(passage_id: str, conn: DB):
    detail = admin_passage_detail(conn, passage_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="passage not found")
    return detail


@app.get(
    "/api/admin/passages/{passage_id}/events",
    dependencies=[Depends(require_admin)],
)
def admin_passage_events(passage_id: str, conn: DB):
    return {"items": admin_list_events(conn, passage_id)}


@app.post("/api/admin/passages/import", dependencies=[Depends(require_admin)])
def admin_import(payload: AdminImportRequest, conn: DB):
    try:
        return admin_import_document(conn, payload.document, payload.actor)
    except BankError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post(
    "/api/admin/passages/{passage_id}/transition",
    dependencies=[Depends(require_admin)],
)
def admin_transition(passage_id: str, payload: AdminTransitionRequest, conn: DB):
    try:
        return admin_run_transition(conn, passage_id, payload.action, payload.actor)
    except BankError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/admin/vocab", dependencies=[Depends(require_admin)])
def admin_vocab_list(
    conn: DB,
    keyword: str = Query(default="", max_length=80),
    level: str = Query(default="", max_length=20),
    enabled: str = Query(default="", max_length=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return admin_list_vocab(conn, keyword, level, enabled, page, page_size)


@app.get("/api/admin/vocab/{word}", dependencies=[Depends(require_admin)])
def admin_vocab_detail(word: str, conn: DB):
    detail = admin_get_vocab(conn, word)
    if detail is None:
        raise HTTPException(status_code=404, detail="vocab entry not found")
    return detail


@app.post("/api/admin/vocab", dependencies=[Depends(require_admin)])
def admin_vocab_create(payload: AdminVocabRequest, conn: DB):
    try:
        return admin_create_vocab(conn, payload.model_dump())
    except BankError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.put("/api/admin/vocab/{word}", dependencies=[Depends(require_admin)])
def admin_vocab_update(word: str, payload: AdminVocabRequest, conn: DB):
    try:
        return admin_update_vocab(conn, word, payload.model_dump())
    except BankError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post(
    "/api/admin/vocab/{word}/toggle", dependencies=[Depends(require_admin)]
)
def admin_vocab_toggle(word: str, payload: AdminVocabToggleRequest, conn: DB):
    try:
        return admin_set_vocab_enabled(conn, word, payload.enabled)
    except BankError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/admin/trap-rules", dependencies=[Depends(require_admin)])
def admin_trap_list(conn: DB):
    return {"items": admin_list_traps(conn)}


@app.post("/api/admin/trap-rules", dependencies=[Depends(require_admin)])
def admin_trap_create(payload: AdminTrapRequest, conn: DB):
    try:
        return admin_create_trap(conn, payload.model_dump())
    except BankError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.put(
    "/api/admin/trap-rules/{rule_id}", dependencies=[Depends(require_admin)]
)
def admin_trap_update(rule_id: int, payload: AdminTrapRequest, conn: DB):
    try:
        return admin_update_trap(conn, rule_id, payload.model_dump())
    except BankError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/admin/monitor", dependencies=[Depends(require_admin)])
def admin_monitor(conn: DB):
    return admin_get_monitor(conn)

if WEB_DIST.exists():
    assets_dir = WEB_DIST / "assets"
    if assets_dir.exists():
        app.mount(
            "/assets",
            StaticFiles(directory=str(assets_dir)),
            name="assets",
        )

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="not found")
        candidate = (WEB_DIST / full_path).resolve()
        if candidate.is_file() and WEB_DIST.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(WEB_DIST / "index.html")
