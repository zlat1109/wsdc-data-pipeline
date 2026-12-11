"""Read-only MySQL helpers for live WSDC RDS (via local SSH tunnel).

Expects an operator-opened tunnel, e.g. localhost:3307 → RDS:3306.
Credentials come from ``WSDC_MYSQL_*`` in repo-root ``.env`` (never commit).
"""

from __future__ import annotations

import os
import re
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

_SELECT_ONLY_RE = re.compile(r"^\s*SELECT\b", re.IGNORECASE | re.DOTALL)
_MULTI_STMT_RE = re.compile(r";\s*\S", re.DOTALL)
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _load_env() -> None:
    load_dotenv(Path(__file__).parent.parent / ".env")


def _is_loopback(host: str) -> bool:
    return host.strip().lower() in _LOOPBACK_HOSTS


def _pymysql_converters() -> dict:
    """Map MySQL zero-dates to None (WSDC dump/RDS can store 0000-00-00)."""
    import pymysql.converters
    from pymysql.constants import FIELD_TYPE

    convert_date = pymysql.converters.convert_date
    convert_datetime = pymysql.converters.convert_datetime
    conv = pymysql.converters.conversions.copy()

    def _safe_date(value: Any) -> date | None:
        if value is None:
            return None
        text = value.decode("ascii", "replace") if isinstance(value, bytes) else str(value)
        if text.startswith("0000"):
            return None
        try:
            return convert_date(value)
        except Exception:
            return None

    def _safe_datetime(value: Any) -> datetime | None:
        if value is None:
            return None
        text = value.decode("ascii", "replace") if isinstance(value, bytes) else str(value)
        if text.startswith("0000"):
            return None
        try:
            return convert_datetime(value)
        except Exception:
            return None

    conv[FIELD_TYPE.DATE] = _safe_date
    conv[FIELD_TYPE.DATETIME] = _safe_datetime
    conv[FIELD_TYPE.TIMESTAMP] = _safe_datetime
    return conv


def get_mysql_connection_kwargs() -> dict[str, Any]:
    """Build PyMySQL connect kwargs from ``WSDC_MYSQL_*`` env vars."""
    _load_env()
    user = os.getenv("WSDC_MYSQL_USER", "").strip()
    password = os.getenv("WSDC_MYSQL_PASSWORD", "").strip().strip('"').strip("'")
    if not user or not password:
        sys.exit(
            "WSDC_MYSQL_USER / WSDC_MYSQL_PASSWORD not set in .env.\n"
            "For live extract: open SSH tunnel to RDS, then set host=127.0.0.1 port=3307."
        )
    host = os.getenv("WSDC_MYSQL_HOST", "127.0.0.1").strip() or "127.0.0.1"
    kwargs: dict[str, Any] = {
        "host": host,
        "port": int(os.getenv("WSDC_MYSQL_PORT", "3307")),
        "user": user,
        "password": password,
        "database": os.getenv("WSDC_MYSQL_DATABASE", "wsdc").strip() or "wsdc",
        "charset": "utf8mb4",
        # Same sql_mode as Docker dump reload — tolerate legacy zero-dates.
        "init_command": (
            "SET SESSION sql_mode='ALLOW_INVALID_DATES,NO_ENGINE_SUBSTITUTION'"
        ),
        "conv": _pymysql_converters(),
    }
    # Tunnel already encrypts localhost; never cleartext to a remote host.
    if _is_loopback(host):
        kwargs["ssl_disabled"] = True
    return kwargs


def connect():
    """Open a PyMySQL connection and set the session read-only."""
    import pymysql

    kwargs = get_mysql_connection_kwargs()
    conn = pymysql.connect(**kwargs)
    try:
        with conn.cursor() as cur:
            cur.execute("SET SESSION TRANSACTION READ ONLY")
    except Exception:
        conn.close()
        raise
    return conn


def _assert_select_only(sql: str) -> None:
    if not _SELECT_ONLY_RE.match(sql):
        raise ValueError("mysql_connection.query_tsv allows SELECT only")
    if _MULTI_STMT_RE.search(sql):
        raise ValueError("mysql_connection.query_tsv refuses multi-statement SQL")


def _cell_to_tsv(value: Any) -> str:
    """Format a cell like ``mysql -N -B`` (NULLs already IFNULL'd in SQL → '')."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.strftime("%H:%M:%S")
    if isinstance(value, timedelta):
        total = int(value.total_seconds())
        sign = "-" if total < 0 else ""
        total = abs(total)
        h, rem = divmod(total, 3600)
        m, s = divmod(rem, 60)
        return f"{sign}{h}:{m:02d}:{s:02d}"
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    text = str(value)
    # Tab/newline would break -N -B TSV; strip to keep extract parseable.
    return text.replace("\t", " ").replace("\n", " ").replace("\r", " ")


def query_tsv(sql: str) -> str:
    """Run a single SELECT and return tab-separated rows (no header), like ``mysql -N -B``."""
    _assert_select_only(sql)
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
        lines = ["\t".join(_cell_to_tsv(c) for c in row) for row in rows]
        return "\n".join(lines) + ("\n" if lines else "")
    finally:
        conn.close()
