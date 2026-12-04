#!/usr/bin/env python3
"""Demo readiness self-check: environment, dependencies, database, LLM key, ports.

Read-only: never creates or modifies the demo database.
Exit code 0 means the demo can start; 1 means a blocking problem was found.
"""
from __future__ import annotations

import argparse
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parent
DB_PATH = BASE / "data" / "app.db"
ENV_PATH = BASE / ".env"
WEB_DIR = ROOT / "web"

OK = "[ OK ]"
WARN = "[WARN]"
FAIL = "[FAIL]"

problems: list[str] = []
warnings: list[str] = []


def report(mark: str, title: str, detail: str = "") -> None:
    line = f"{mark} {title}"
    if detail:
        line += f" — {detail}"
    print(line)


def check_python() -> None:
    version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if sys.version_info < (3, 11):
        report(FAIL, "Python 版本", f"{version}，需要 3.11 或更高")
        problems.append("Python 版本过低")
    else:
        report(OK, "Python 版本", version)


def check_backend_deps() -> None:
    missing = []
    for module in ("fastapi", "uvicorn", "pydantic", "openai", "dotenv", "pypdf", "httpx"):
        try:
            __import__(module)
        except ImportError:
            missing.append(module)
    if missing:
        report(FAIL, "后端依赖", "缺少 " + ", ".join(missing) + "，请运行 DEMO-START.bat")
        problems.append("后端依赖缺失")
    else:
        report(OK, "后端依赖", "fastapi / uvicorn / openai / pypdf 等已安装")


def check_node() -> None:
    node = shutil.which("node")
    npm = shutil.which("npm")
    if not node or not npm:
        report(FAIL, "Node.js", "未找到 node/npm，前端需要 Node 20+")
        problems.append("Node.js 缺失")
        return
    try:
        node_version = subprocess.run(
            [node, "-v"], capture_output=True, text=True, timeout=10
        ).stdout.strip()
        npm_version = subprocess.run(
            [npm, "-v"], capture_output=True, text=True, timeout=20
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        report(FAIL, "Node.js", "版本读取失败")
        problems.append("Node.js 不可用")
        return
    report(OK, "Node.js", f"{node_version} / npm {npm_version}")


def check_frontend_deps() -> None:
    if not (WEB_DIR / "node_modules").exists():
        report(WARN, "前端依赖", "web/node_modules 缺失，首次启动需联网安装（约 1-3 分钟）")
        warnings.append("前端依赖需要首次安装")
    else:
        report(OK, "前端依赖", "web/node_modules 已存在")


def check_env() -> None:
    if not ENV_PATH.exists():
        report(WARN, "server/.env", "不存在，首次启动会自动从 .env.example 复制")
        warnings.append("尚未生成 .env")
        return
    values: dict[str, str] = {}
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    api_key = values.get("LLM_API_KEY", "")
    admin_token = values.get("ADMIN_TOKEN", "dev-admin")
    if api_key:
        report(OK, "LLM_API_KEY", f"已填写（{len(api_key)} 位）")
    else:
        report(WARN, "LLM_API_KEY", "未填写，AI 讲解/新句拆解会降级，其余功能可用")
        warnings.append("LLM_API_KEY 未填写")
    report(OK, "ADMIN_TOKEN", admin_token if admin_token else "空（后台将无法登录）")
    if not admin_token:
        problems.append("ADMIN_TOKEN 为空")
    if admin_token == "dev-admin":
        warnings.append("ADMIN_TOKEN 仍是演示默认值 dev-admin（仅本地演示可用）")


def check_database() -> None:
    if not DB_PATH.exists():
        report(WARN, "演示数据库", "不存在，首次启动会自动从快照恢复")
        warnings.append("数据库待初始化")
        return
    try:
        conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
        try:
            counts = {}
            for table in ("exam_passages", "exam_sentences", "exam_questions"):
                counts[table] = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            published = conn.execute(
                "SELECT count(*) FROM exam_passages WHERE publication_status='published'"
            ).fetchone()[0]
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        report(FAIL, "演示数据库", f"读取失败：{exc}")
        problems.append("数据库不可读")
        return
    if integrity != "ok" or fk_errors:
        report(FAIL, "演示数据库", "完整性/外键校验未通过，建议删除后重建")
        problems.append("数据库校验失败")
        return
    report(
        OK,
        "演示数据库",
        f"{counts['exam_passages']} 篇 / {counts['exam_sentences']} 句 / "
        f"{counts['exam_questions']} 题，已发布 {published} 篇",
    )
    if published < counts["exam_passages"]:
        warnings.append("有文章尚未发布，练习页可能看不到")


def check_port(port: int, name: str) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        busy = sock.connect_ex(("127.0.0.1", port)) == 0
    if busy:
        report(WARN, f"端口 {port}", f"{name} 已在运行（重复启动前先运行 DEMO-STOP.bat）")
    else:
        report(OK, f"端口 {port}", "空闲")


def ensure_pytest() -> bool:
    try:
        import pytest  # noqa: F401
        return True
    except ImportError:
        pass
    print("未安装 pytest，尝试自动安装（需要联网）...")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "pytest"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def run_tests() -> None:
    if not ensure_pytest():
        report(WARN, "后端测试", "pytest 不可用且自动安装失败，已跳过（不影响演示）")
        warnings.append("未执行自动化测试")
        return
    print("\n正在运行后端全量测试（约 5-8 秒）...")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "tests", "-q"],
            cwd=str(BASE),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        report(FAIL, "后端测试", f"无法执行：{exc}")
        problems.append("测试未执行")
        return
    tail = [line for line in result.stdout.strip().splitlines() if line.strip()][-1:]
    if result.returncode == 0:
        report(OK, "后端测试", tail[0] if tail else "全部通过")
    else:
        report(FAIL, "后端测试", tail[0] if tail else "存在失败用例")
        problems.append("后端测试失败")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-tests", action="store_true", help="跑一遍后端全量测试")
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    print("=" * 62)
    print("  福大智联 · 考研英语智学 Agent —— 演示就绪自检")
    print("=" * 62)
    check_python()
    check_backend_deps()
    check_node()
    check_frontend_deps()
    check_env()
    check_database()
    check_port(8000, "后端")
    check_port(5173, "前端")
    if args.run_tests:
        run_tests()

    print("-" * 62)
    for item in warnings:
        print(f"{WARN} {item}")
    if problems:
        print(f"{FAIL} 存在阻塞问题，处理后再开始演示：")
        for item in problems:
            print(f"       - {item}")
        return 1

    if warnings:
        print(f"{OK} 可以演示；上面的警告项不影响核心流程，但要心里有数。")
    else:
        print(f"{OK} 全部就绪，可以开始演示。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())