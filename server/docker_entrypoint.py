"""容器启动入口：初始化数据库，空库时自动导入完整题库，再启动 uvicorn。"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent
DATA_DIR = SERVER_DIR / "data"
SNAPSHOT = DATA_DIR / "demo_snapshot.json"
IMPORTED_WHERE = (
    "id LIKE 'auto_%' OR id LIKE 'bank_%' OR id LIKE 'custom_%'"
)


def _published_count(conn) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM exam_passages WHERE publication_status = 'published'"
    ).fetchone()[0]


def main() -> int:
    default_db = DATA_DIR / "app.db"
    db_path = Path(os.getenv("DB_PATH", str(default_db))).resolve()
    os.environ["DB_PATH"] = str(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    from db import connect, init_db

    init_db()
    conn = connect()
    try:
        published = _published_count(conn)
    finally:
        conn.close()

    if published == 0 and SNAPSHOT.exists():
        print(f"[entrypoint] importing full question bank from {SNAPSHOT}")
        subprocess.run(
            [
                sys.executable,
                str(SERVER_DIR / "scripts" / "load_demo.py"),
                "--snapshot",
                str(SNAPSHOT),
                "--reset",
            ],
            check=True,
        )
        conn = connect()
        try:
            conn.execute(
                "UPDATE exam_passages SET publication_status = 'published', "
                "published_at = datetime('now') WHERE " + IMPORTED_WHERE
            )
            conn.commit()
            published = _published_count(conn)
        finally:
            conn.close()
        print(f"[entrypoint] published passages: {published}")
    else:
        print(f"[entrypoint] published passages already present: {published}")

    print(f"[entrypoint] database: {db_path}")
    os.chdir(SERVER_DIR)
    os.execv(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
        ],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())