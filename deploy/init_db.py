"""
初始化云上 / 本地 Postgres：执行 init/01_schema.sql 建表。

用法（在项目根或 deploy 目录）：
  1) 设置环境变量 DATABASE_URL，或同目录 .env / 项目根 .env
  2) pip install psycopg2-binary python-dotenv
  3) python deploy/init_db.py

示例：
  set DATABASE_URL=postgresql://risk:密码@39.97.243.204:5432/risk_control
  python deploy/init_db.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

try:
    import psycopg2
except ImportError:
    print("请先安装: pip install psycopg2-binary")
    sys.exit(1)

DEPLOY_DIR = Path(__file__).resolve().parent
SQL_FILE = DEPLOY_DIR / "init" / "01_schema.sql"
ROOT_DIR = DEPLOY_DIR.parent


def load_dotenv() -> None:
    try:
        from dotenv import load_dotenv as _load
    except ImportError:
        return
    for path in (DEPLOY_DIR / ".env", ROOT_DIR / ".env"):
        if path.is_file():
            _load(path)
            print(f"已加载环境文件: {path}")


def get_database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip().strip('"').strip("'")
    # 兼容误写成 DATABASE_URL=DATABASE_URL=postgresql://...
    if url.startswith("DATABASE_URL="):
        url = url.split("=", 1)[1].strip().strip('"').strip("'")
    if url:
        # SQLAlchemy 风格转成 psycopg2 可识别
        if url.startswith("postgresql+psycopg2://"):
            url = url.replace("postgresql+psycopg2://", "postgresql://", 1)
        if not url.startswith("postgresql://") and not url.startswith("postgres://"):
            print(
                "DATABASE_URL 格式不对。正确示例（整行只有一次 DATABASE_URL=）：\n"
                "  DATABASE_URL=postgresql://risk:你的密码@39.97.243.204:5432/risk_control\n"
                f"当前解析到的值开头为: {url[:32]!r}..."
            )
            sys.exit(1)
        return url

    user = os.getenv("POSTGRES_USER", "risk")
    password = os.getenv("POSTGRES_PASSWORD", "")
    host = os.getenv("POSTGRES_HOST", "39.97.243.204")
    port = os.getenv("POSTGRES_PORT", "5432")
    db = os.getenv("POSTGRES_DB", "risk_control")
    if not password:
        print(
            "未找到 DATABASE_URL，且 POSTGRES_PASSWORD 为空。\n"
            "请在项目根或 deploy/.env 中配置，例如：\n"
            "  DATABASE_URL=postgresql://risk:你的密码@39.97.243.204:5432/risk_control\n"
            "或设置 POSTGRES_PASSWORD=..."
        )
        sys.exit(1)
    return f"postgresql://{user}:{password}@{host}:{port}/{db}"


def main() -> None:
    load_dotenv()
    if not SQL_FILE.is_file():
        print(f"找不到 SQL 文件: {SQL_FILE}")
        sys.exit(1)

    sql = SQL_FILE.read_text(encoding="utf-8")
    url = get_database_url()
    # 日志里隐藏密码
    safe = url
    if "@" in url:
        head, tail = url.split("@", 1)
        if ":" in head:
            scheme_user, _ = head.rsplit(":", 1)
            safe = f"{scheme_user}:***@{tail}"
    print(f"连接: {safe}")
    print(f"执行: {SQL_FILE}")

    conn = psycopg2.connect(url)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            cur.execute(
                """
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public'
                ORDER BY tablename
                """
            )
            tables = [row[0] for row in cur.fetchall()]
    finally:
        conn.close()

    print("建表完成，当前 public 表：")
    for name in tables:
        print(f"  - {name}")
    expected = {
        "risk_events",
        "risk_assessments",
        "feature_snapshots",
        "risk_rules",
        "rule_hits",
        "risk_cases",
        "blacklists",
        "review_logs",
    }
    missing = expected - set(tables)
    if missing:
        print(f"警告：缺少表 {sorted(missing)}")
        sys.exit(2)
    print("八张业务表均已就绪。")


if __name__ == "__main__":
    main()
