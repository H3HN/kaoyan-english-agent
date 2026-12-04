import json
import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.getenv("DB_PATH", str(DATA_DIR / "app.db"))).resolve()

SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS syllabus_vocabulary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word TEXT NOT NULL UNIQUE,
    phonetic TEXT NOT NULL DEFAULT '',
    basic_meaning TEXT NOT NULL,
    rare_meaning TEXT,
    exam_frequency INTEGER NOT NULL DEFAULT 0,
    level TEXT NOT NULL DEFAULT '基础',
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS exam_passages (
    id TEXT PRIMARY KEY,
    year INTEGER NOT NULL,
    exam_type TEXT NOT NULL,
    text_number INTEGER NOT NULL,
    text TEXT NOT NULL,
    publication_status TEXT NOT NULL DEFAULT 'draft',
    revision INTEGER NOT NULL DEFAULT 1,
    reviewed_by TEXT NOT NULL DEFAULT '',
    reviewed_at TEXT NOT NULL DEFAULT '',
    published_at TEXT NOT NULL DEFAULT '',
    source_note TEXT NOT NULL DEFAULT '',
    UNIQUE(year, exam_type, text_number)
);

CREATE TABLE IF NOT EXISTS exam_sentences (
    id TEXT PRIMARY KEY,
    passage_id TEXT NOT NULL REFERENCES exam_passages(id),
    year INTEGER NOT NULL,
    exam_type TEXT NOT NULL,
    text_number INTEGER NOT NULL,
    paragraph INTEGER NOT NULL DEFAULT 1,
    sentence_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    grammar_tags TEXT NOT NULL DEFAULT '[]',
    source_label TEXT NOT NULL,
    char_start INTEGER,
    char_end INTEGER
);

CREATE TABLE IF NOT EXISTS exam_questions (
    id TEXT PRIMARY KEY,
    passage_id TEXT NOT NULL REFERENCES exam_passages(id),
    year INTEGER NOT NULL,
    exam_type TEXT NOT NULL,
    text_number INTEGER NOT NULL,
    number INTEGER NOT NULL,
    question_type TEXT NOT NULL,
    content TEXT NOT NULL,
    options_json TEXT NOT NULL,
    correct_answer TEXT NOT NULL,
    analysis_json TEXT NOT NULL,
    steps_json TEXT NOT NULL,
    source_sentence_id TEXT REFERENCES exam_sentences(id),
    answer_source TEXT NOT NULL DEFAULT 'unknown',
    answer_source_note TEXT NOT NULL DEFAULT '',
    review_status TEXT NOT NULL DEFAULT 'pending',
    source_quote TEXT NOT NULL DEFAULT '',
    location_status TEXT NOT NULL DEFAULT 'unverified',
    evidence_note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS bank_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    passage_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    snapshot_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sentence_breakdowns (
    sentence_id TEXT PRIMARY KEY REFERENCES exam_sentences(id),
    data_json TEXT NOT NULL,
    llm_used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS trap_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    definition TEXT NOT NULL,
    signals TEXT NOT NULL,
    example TEXT NOT NULL,
    tone TEXT NOT NULL DEFAULT 'red'
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS auth_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_hash TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS ix_auth_sessions_user
ON auth_sessions(user_id);

CREATE TABLE IF NOT EXISTS user_vocab_book (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    spelling TEXT NOT NULL,
    phonetic TEXT NOT NULL DEFAULT '',
    meaning TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    context TEXT NOT NULL DEFAULT '',
    is_outline INTEGER NOT NULL DEFAULT 1,
    familiarity REAL NOT NULL DEFAULT 0,
    review_count INTEGER NOT NULL DEFAULT 0,
    easiness REAL NOT NULL DEFAULT 2.5,
    interval_days INTEGER NOT NULL DEFAULT 1,
    repetition INTEGER NOT NULL DEFAULT 0,
    next_review TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, spelling)
);

CREATE TABLE IF NOT EXISTS practice_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    question_id TEXT NOT NULL,
    question_type TEXT NOT NULL,
    user_answer TEXT NOT NULL,
    correct_answer TEXT NOT NULL,
    is_correct INTEGER NOT NULL,
    trap_type TEXT,
    agent_feedback TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS agent_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workflow TEXT NOT NULL,
    input_json TEXT NOT NULL,
    output_json TEXT NOT NULL,
    tool_trace_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS agent_tasks (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    task_type TEXT NOT NULL,
    status TEXT NOT NULL,
    input_json TEXT NOT NULL,
    steps_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    llm_used INTEGER NOT NULL DEFAULT 0,
    reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS ix_agent_tasks_created_at
ON agent_tasks(created_at DESC);

CREATE TABLE IF NOT EXISTS study_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plan_date TEXT NOT NULL,
    task_type TEXT NOT NULL,
    title TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    target_count INTEGER NOT NULL DEFAULT 1,
    done_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    link TEXT NOT NULL DEFAULT '',
    source_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS plan_settings (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    exam_type TEXT NOT NULL DEFAULT '',
    exam_date TEXT NOT NULL DEFAULT '',
    daily_minutes INTEGER NOT NULL DEFAULT 60,
    target_score INTEGER NOT NULL DEFAULT 70,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def _passage_practice_count(conn: sqlite3.Connection, passage_id: str) -> int:
    if not _table_exists(conn, "practice_records"):
        return 0
    return conn.execute(
        """
        SELECT COUNT(*)
        FROM practice_records AS pr
        JOIN exam_questions AS q ON q.id = pr.question_id
        WHERE q.passage_id = ?
        """,
        (passage_id,),
    ).fetchone()[0]


def _delete_passage_tree(conn: sqlite3.Connection, passage_id: str) -> None:
    conn.execute(
        "DELETE FROM sentence_breakdowns WHERE sentence_id IN "
        "(SELECT id FROM exam_sentences WHERE passage_id = ?)",
        (passage_id,),
    )
    conn.execute("DELETE FROM exam_questions WHERE passage_id = ?", (passage_id,))
    conn.execute("DELETE FROM exam_sentences WHERE passage_id = ?", (passage_id,))
    if _table_exists(conn, "bank_events"):
        conn.execute("DELETE FROM bank_events WHERE passage_id = ?", (passage_id,))
    conn.execute("DELETE FROM exam_passages WHERE id = ?", (passage_id,))


def delete_draft_passage(conn: sqlite3.Connection, passage_id: str) -> bool:
    """Delete one draft passage and its children if it has no practice history."""
    row = conn.execute(
        "SELECT publication_status FROM exam_passages WHERE id = ?", (passage_id,)
    ).fetchone()
    if row is None:
        return False
    if row["publication_status"] != "draft":
        raise RuntimeError(f"refusing to delete non-draft passage {passage_id}")
    if _passage_practice_count(conn, passage_id):
        raise RuntimeError(
            f"cannot remove draft passage {passage_id}: "
            "practice records reference its questions"
        )
    _delete_passage_tree(conn, passage_id)
    return True


def delete_draft_slot(
    conn: sqlite3.Connection, year: int, exam_type: str, text_number: int
) -> list[str]:
    """Remove unreferenced draft passages occupying one exam slot.

    This is used by the migration and by snapshot restore. A draft with
    practice records is never removed; the caller must fail loudly instead of
    silently destroying learning history.
    """
    rows = conn.execute(
        "SELECT id FROM exam_passages "
        "WHERE year = ? AND exam_type = ? AND text_number = ? "
        "AND publication_status = 'draft'",
        (year, exam_type, text_number),
    ).fetchall()
    removed: list[str] = []
    for row in rows:
        passage_id = row["id"]
        delete_draft_passage(conn, passage_id)
        removed.append(passage_id)
    return removed


def _ensure_unique_passage_slot(conn: sqlite3.Connection) -> None:
    """Clean legacy duplicate draft passages and enforce one row per slot."""
    duplicates = conn.execute(
        """
        SELECT year, exam_type, text_number, COUNT(*) AS c
        FROM exam_passages
        GROUP BY year, exam_type, text_number
        HAVING c > 1
        """
    ).fetchall()
    for row in duplicates:
        removed = delete_draft_slot(
            conn, row["year"], row["exam_type"], row["text_number"]
        )
        if not removed:
            raise RuntimeError(
                "duplicate exam passage slot without a removable draft: "
                f"{row['year']}/{row['exam_type']}/{row['text_number']}"
            )
    remaining = conn.execute(
        """
        SELECT year, exam_type, text_number, COUNT(*) AS c
        FROM exam_passages
        GROUP BY year, exam_type, text_number
        HAVING c > 1
        """
    ).fetchall()
    if remaining:
        details = ", ".join(
            f"{row['year']}/{row['exam_type']}/{row['text_number']}"
            for row in remaining
        )
        raise RuntimeError(f"duplicate exam passage slots cannot be cleaned: {details}")
    try:
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_exam_passages_slot "
            "ON exam_passages(year, exam_type, text_number)"
        )
    except sqlite3.IntegrityError as exc:
        raise RuntimeError(
            "failed to create ux_exam_passages_slot; resolve duplicate "
            "exam passages before migrating"
        ) from exc


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def _migrate_user_scope(conn: sqlite3.Connection) -> None:
    """把旧的单用户表迁移为带 user_id 的多用户表。

    已有学习数据统一归入默认账号（默认 demo），迁移前请先备份 app.db。
    """
    scoped = (
        "user_vocab_book",
        "practice_records",
        "agent_tasks",
        "study_plans",
        "plan_settings",
    )
    pending = [
        table
        for table in scoped
        if _table_exists(conn, table) and "user_id" not in _columns(conn, table)
    ]
    if not pending:
        return

    from auth import ensure_legacy_user

    user_id = ensure_legacy_user(conn)
    conn.commit()
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        with conn:
            if "user_vocab_book" in pending:
                conn.execute(
                    """
                    CREATE TABLE user_vocab_book_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        spelling TEXT NOT NULL,
                        phonetic TEXT NOT NULL DEFAULT '',
                        meaning TEXT NOT NULL,
                        source TEXT NOT NULL DEFAULT '',
                        context TEXT NOT NULL DEFAULT '',
                        is_outline INTEGER NOT NULL DEFAULT 1,
                        familiarity REAL NOT NULL DEFAULT 0,
                        review_count INTEGER NOT NULL DEFAULT 0,
                        easiness REAL NOT NULL DEFAULT 2.5,
                        interval_days INTEGER NOT NULL DEFAULT 1,
                        repetition INTEGER NOT NULL DEFAULT 0,
                        next_review TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT (datetime('now')),
                        UNIQUE(user_id, spelling)
                    )
                    """
                )
                conn.execute(
                    """
                    INSERT INTO user_vocab_book_new
                        (user_id, id, spelling, phonetic, meaning, source, context,
                         is_outline, familiarity, review_count, easiness,
                         interval_days, repetition, next_review, created_at)
                    SELECT ?, id, spelling, phonetic, meaning, source, context,
                           is_outline, familiarity, review_count, easiness,
                           interval_days, repetition, next_review, created_at
                    FROM user_vocab_book
                    """,
                    (user_id,),
                )
                conn.execute("DROP TABLE user_vocab_book")
                conn.execute(
                    "ALTER TABLE user_vocab_book_new RENAME TO user_vocab_book"
                )

            if "practice_records" in pending:
                conn.execute(
                    """
                    CREATE TABLE practice_records_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        question_id TEXT NOT NULL,
                        question_type TEXT NOT NULL,
                        user_answer TEXT NOT NULL,
                        correct_answer TEXT NOT NULL,
                        is_correct INTEGER NOT NULL,
                        trap_type TEXT,
                        agent_feedback TEXT,
                        created_at TEXT NOT NULL DEFAULT (datetime('now'))
                    )
                    """
                )
                conn.execute(
                    """
                    INSERT INTO practice_records_new
                        (user_id, id, question_id, question_type, user_answer,
                         correct_answer, is_correct, trap_type, agent_feedback, created_at)
                    SELECT ?, id, question_id, question_type, user_answer,
                           correct_answer, is_correct, trap_type, agent_feedback, created_at
                    FROM practice_records
                    """,
                    (user_id,),
                )
                conn.execute("DROP TABLE practice_records")
                conn.execute(
                    "ALTER TABLE practice_records_new RENAME TO practice_records"
                )

            if "agent_tasks" in pending:
                conn.execute(
                    """
                    CREATE TABLE agent_tasks_new (
                        id TEXT PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        task_type TEXT NOT NULL,
                        status TEXT NOT NULL,
                        input_json TEXT NOT NULL,
                        steps_json TEXT NOT NULL,
                        result_json TEXT NOT NULL,
                        llm_used INTEGER NOT NULL DEFAULT 0,
                        reason TEXT NOT NULL DEFAULT '',
                        created_at TEXT NOT NULL DEFAULT (datetime('now')),
                        finished_at TEXT NOT NULL DEFAULT ''
                    )
                    """
                )
                conn.execute(
                    """
                    INSERT INTO agent_tasks_new
                        (user_id, id, task_type, status, input_json, steps_json,
                         result_json, llm_used, reason, created_at, finished_at)
                    SELECT ?, id, task_type, status, input_json, steps_json,
                           result_json, llm_used, reason, created_at, finished_at
                    FROM agent_tasks
                    """,
                    (user_id,),
                )
                conn.execute("DROP TABLE agent_tasks")
                conn.execute("ALTER TABLE agent_tasks_new RENAME TO agent_tasks")
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS ix_agent_tasks_created_at "
                    "ON agent_tasks(created_at DESC)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS ix_agent_tasks_user "
                    "ON agent_tasks(user_id, created_at DESC)"
                )

            if "study_plans" in pending:
                conn.execute(
                    """
                    CREATE TABLE study_plans_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        plan_date TEXT NOT NULL,
                        task_type TEXT NOT NULL,
                        title TEXT NOT NULL,
                        detail TEXT NOT NULL DEFAULT '',
                        target_count INTEGER NOT NULL DEFAULT 1,
                        done_count INTEGER NOT NULL DEFAULT 0,
                        status TEXT NOT NULL DEFAULT 'pending',
                        link TEXT NOT NULL DEFAULT '',
                        source_json TEXT NOT NULL DEFAULT '{}',
                        created_at TEXT NOT NULL DEFAULT (datetime('now'))
                    )
                    """
                )
                conn.execute(
                    """
                    INSERT INTO study_plans_new
                        (user_id, id, plan_date, task_type, title, detail,
                         target_count, done_count, status, link, source_json, created_at)
                    SELECT ?, id, plan_date, task_type, title, detail,
                           target_count, done_count, status, link, source_json, created_at
                    FROM study_plans
                    """,
                    (user_id,),
                )
                conn.execute("DROP TABLE study_plans")
                conn.execute("ALTER TABLE study_plans_new RENAME TO study_plans")
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS ix_study_plans_user_date "
                    "ON study_plans(user_id, plan_date, id)"
                )

            if "plan_settings" in pending:
                conn.execute(
                    """
                    CREATE TABLE plan_settings_new (
                        user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                        exam_type TEXT NOT NULL DEFAULT '',
                        exam_date TEXT NOT NULL DEFAULT '',
                        daily_minutes INTEGER NOT NULL DEFAULT 60,
                        target_score INTEGER NOT NULL DEFAULT 70,
                        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                    )
                    """
                )
                conn.execute(
                    """
                    INSERT INTO plan_settings_new
                        (user_id, exam_type, exam_date, daily_minutes, target_score, updated_at)
                    SELECT ?, exam_type, exam_date, daily_minutes, target_score, updated_at
                    FROM plan_settings
                    LIMIT 1
                    """,
                    (user_id,),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO plan_settings_new (user_id) VALUES (?)",
                    (user_id,),
                )
                conn.execute("DROP TABLE plan_settings")
                conn.execute(
                    "ALTER TABLE plan_settings_new RENAME TO plan_settings"
                )

            conn.execute(
                "CREATE INDEX IF NOT EXISTS ix_practice_records_user "
                "ON practice_records(user_id, created_at DESC)"
            )
        conn.execute("PRAGMA foreign_keys = ON")
        problems = conn.execute("PRAGMA foreign_key_check").fetchall()
        if problems:
            raise RuntimeError(f"user scope migration failed foreign_key_check: {problems}")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def _ensure_user_indexes(conn: sqlite3.Connection) -> None:
    if _table_exists(conn, "practice_records"):
        conn.execute(
            "CREATE INDEX IF NOT EXISTS ix_practice_records_user "
            "ON practice_records(user_id, created_at DESC)"
        )
    if _table_exists(conn, "agent_tasks"):
        conn.execute(
            "CREATE INDEX IF NOT EXISTS ix_agent_tasks_user "
            "ON agent_tasks(user_id, created_at DESC)"
        )
    if _table_exists(conn, "study_plans"):
        conn.execute(
            "CREATE INDEX IF NOT EXISTS ix_study_plans_user_date "
            "ON study_plans(user_id, plan_date, id)"
        )
    conn.commit()


def _ensure_auth_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS auth_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token_hash TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        """
    )
    conn.commit()


def migrate_schema(conn: sqlite3.Connection) -> None:
    """Add import provenance without reclassifying or rewriting legacy data.

    Sentence offsets are nullable Python string character indices into the
    passage text, using the half-open interval [char_start, char_end).
    """
    _ensure_auth_tables(conn)
    additions = {
        "syllabus_vocabulary": {
            "phonetic": "TEXT NOT NULL DEFAULT ''",
            "enabled": "INTEGER NOT NULL DEFAULT 1",
        },
        "exam_passages": {
            "publication_status": "TEXT NOT NULL DEFAULT 'draft'",
            "revision": "INTEGER NOT NULL DEFAULT 1",
            "reviewed_by": "TEXT NOT NULL DEFAULT ''",
            "reviewed_at": "TEXT NOT NULL DEFAULT ''",
            "published_at": "TEXT NOT NULL DEFAULT ''",
            "source_note": "TEXT NOT NULL DEFAULT ''",
        },
        "exam_sentences": {
            "char_start": "INTEGER",
            "char_end": "INTEGER",
        },
        "exam_questions": {
            "answer_source": "TEXT NOT NULL DEFAULT 'unknown'",
            "answer_source_note": "TEXT NOT NULL DEFAULT ''",
            "review_status": "TEXT NOT NULL DEFAULT 'pending'",
            "source_quote": "TEXT NOT NULL DEFAULT ''",
            "location_status": "TEXT NOT NULL DEFAULT 'unverified'",
            "evidence_note": "TEXT NOT NULL DEFAULT ''",
        },
        "agent_tasks": {
            "reason": "TEXT NOT NULL DEFAULT ''",
        },
        "plan_settings": {
            "exam_type": "TEXT NOT NULL DEFAULT ''",
        },
    }
    for table, columns in additions.items():
        if not conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        ).fetchone():
            # Legacy fixtures may predate a table entirely; SCHEMA handles it.
            continue
        existing = {
            row[1] for row in conn.execute(f"PRAGMA table_info({table})")
        }
        for name, definition in columns.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
    _ensure_unique_passage_slot(conn)
    _migrate_user_scope(conn)
    _ensure_user_indexes(conn)
    from auth import ensure_legacy_user

    ensure_legacy_user(conn)


def _agent_task_row(row: sqlite3.Row) -> dict:
    return {
        "task_id": row["id"],
        "task_type": row["task_type"],
        "status": row["status"],
        "input": json.loads(row["input_json"]),
        "steps": json.loads(row["steps_json"]),
        "result": json.loads(row["result_json"]),
        "llm_used": bool(row["llm_used"]),
        "reason": row["reason"],
        "created_at": row["created_at"],
        "finished_at": row["finished_at"],
    }


def create_agent_task(
    conn: sqlite3.Connection,
    *,
    user_id: int,
    task_id: str,
    task_type: str,
    status: str,
    input_payload: dict,
    steps: list[dict],
    result: dict,
    llm_used: bool = False,
    reason: str = "",
    created_at: str = "",
    finished_at: str = "",
) -> None:
    conn.execute(
        "INSERT INTO agent_tasks "
        "(id, user_id, task_type, status, input_json, steps_json, result_json, "
        "llm_used, reason, created_at, finished_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            task_id,
            user_id,
            task_type,
            status,
            json.dumps(input_payload, ensure_ascii=False),
            json.dumps(steps, ensure_ascii=False),
            json.dumps(result, ensure_ascii=False),
            1 if llm_used else 0,
            reason,
            created_at,
            finished_at,
        ),
    )
    conn.commit()


def update_agent_task_steps(
    conn: sqlite3.Connection, task_id: str, steps: list[dict]
) -> None:
    conn.execute(
        "UPDATE agent_tasks SET steps_json = ? WHERE id = ?",
        (json.dumps(steps, ensure_ascii=False), task_id),
    )
    conn.commit()


def list_agent_tasks(
    conn: sqlite3.Connection, user_id: int, status: str = "", limit: int = 20
) -> list[dict]:
    clause = "WHERE user_id = ?"
    params: list = [user_id]
    if status:
        clause += " AND status = ?"
        params.append(status)
    rows = conn.execute(
        f"SELECT * FROM agent_tasks {clause} ORDER BY created_at DESC, id DESC LIMIT ?",
        (*params, max(1, min(limit, 100))),
    ).fetchall()
    return [_agent_task_row(row) for row in rows]


def get_agent_task(
    conn: sqlite3.Connection, user_id: int, task_id: str
) -> dict | None:
    row = conn.execute(
        "SELECT * FROM agent_tasks WHERE id = ? AND user_id = ?",
        (task_id, user_id),
    ).fetchone()
    return _agent_task_row(row) if row else None


def find_today_agent_task(
    conn: sqlite3.Connection, user_id: int, task_type: str, day: str
) -> dict | None:
    row = conn.execute(
        "SELECT * FROM agent_tasks WHERE user_id = ? AND task_type = ? "
        "AND substr(created_at, 1, 10) = ? "
        "AND status IN ('succeeded', 'degraded') ORDER BY created_at DESC LIMIT 1",
        (user_id, task_type, day),
    ).fetchone()
    return _agent_task_row(row) if row else None


def init_db() -> None:
    from seed import seed_database

    conn = connect()
    try:
        conn.executescript(SCHEMA)
        migrate_schema(conn)
        seed_database(conn)
        conn.commit()
    finally:
        conn.close()
