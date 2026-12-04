#!/usr/bin/env python3
"""重置某个账号的密码（上线前请修改默认 demo 账号的密码）。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import db  # noqa: E402
import auth  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    error = auth.validate_credentials(args.username, args.password)
    if error:
        parser.error(error)

    conn = db.connect()
    try:
        db.init_db()
        row = conn.execute(
            "SELECT id FROM users WHERE username = ?", (args.username,)
        ).fetchone()
        if row is None:
            parser.error(f"账号不存在：{args.username}")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (auth.hash_password(args.password), row["id"]),
        )
        conn.execute("DELETE FROM auth_sessions WHERE user_id = ?", (row["id"],))
        conn.commit()
    finally:
        conn.close()
    print(f"已重置 {args.username} 的密码，并让该账号的其他登录会话失效。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
