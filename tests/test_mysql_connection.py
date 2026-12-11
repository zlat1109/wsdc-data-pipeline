"""Unit tests for read-only MySQL helpers (mocked; no live RDS)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from db import mysql_connection as mc


def test_assert_select_only_rejects_writes():
    with pytest.raises(ValueError, match="SELECT only"):
        mc._assert_select_only("DELETE FROM competitions")
    with pytest.raises(ValueError, match="SELECT only"):
        mc._assert_select_only("UPDATE competitions SET id=1")
    with pytest.raises(ValueError, match="multi-statement"):
        mc._assert_select_only("SELECT 1; DROP TABLE competitions")


def test_assert_select_only_allows_select():
    mc._assert_select_only("SELECT id FROM competitions WHERE dancetype_id = 1")
    mc._assert_select_only(
        "  select c.id, IFNULL(c.leader_count,'') FROM competitions c"
    )


def test_cell_to_tsv_formats():
    assert mc._cell_to_tsv(None) == ""
    assert mc._cell_to_tsv(datetime(2024, 8, 1, 12, 30, 0)) == "2024-08-01 12:30:00"
    assert mc._cell_to_tsv(date(2024, 8, 1)) == "2024-08-01"
    assert mc._cell_to_tsv(Decimal("12.50")) == "12.50"
    assert mc._cell_to_tsv("a\tb\nc") == "a b c"


def test_loopback_ssl_disabled(monkeypatch):
    monkeypatch.setenv("WSDC_MYSQL_USER", "denis")
    monkeypatch.setenv("WSDC_MYSQL_PASSWORD", "secret")
    monkeypatch.setenv("WSDC_MYSQL_HOST", "127.0.0.1")
    kwargs = mc.get_mysql_connection_kwargs()
    assert kwargs["ssl_disabled"] is True
    assert "ALLOW_INVALID_DATES" in kwargs["init_command"]
    assert kwargs["conv"] is not None


def test_remote_host_keeps_ssl(monkeypatch):
    monkeypatch.setenv("WSDC_MYSQL_USER", "denis")
    monkeypatch.setenv("WSDC_MYSQL_PASSWORD", "secret")
    monkeypatch.setenv("WSDC_MYSQL_HOST", "wsdc-alpha.example.rds.amazonaws.com")
    kwargs = mc.get_mysql_connection_kwargs()
    assert "ssl_disabled" not in kwargs


def test_zero_date_converters_return_none():
    conv = mc._pymysql_converters()
    from pymysql.constants import FIELD_TYPE

    assert conv[FIELD_TYPE.DATE](b"0000-00-00") is None
    assert conv[FIELD_TYPE.DATETIME]("0000-00-00 00:00:00") is None
    assert conv[FIELD_TYPE.DATE](b"2024-08-01") == date(2024, 8, 1)


def test_query_tsv_select_only_before_connect():
    with patch.object(mc, "connect") as connect_mock:
        with pytest.raises(ValueError, match="SELECT only"):
            mc.query_tsv("INSERT INTO competitions VALUES (1)")
        connect_mock.assert_not_called()


def test_query_tsv_formats_rows():
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cur
    mock_cur.fetchall.return_value = [
        (1, 10, "Event A", date(2024, 1, 5), None),
        (2, 11, "Event\tB", datetime(2024, 2, 1, 0, 0, 0), date(2024, 2, 3)),
    ]

    with patch.object(mc, "connect", return_value=mock_conn):
        out = mc.query_tsv(
            "SELECT id, event_id, IFNULL(event_name,''), "
            "IFNULL(start_date,''), IFNULL(end_date,'') FROM competitionevents"
        )

    assert out == (
        "1\t10\tEvent A\t2024-01-05\t\n"
        "2\t11\tEvent B\t2024-02-01 00:00:00\t2024-02-03\n"
    )
    mock_cur.execute.assert_called_once()
    mock_conn.close.assert_called_once()


def test_run_mysql_live_delegates(monkeypatch):
    import importlib.util
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    path = root / "scripts" / "load_competitions_from_dump.py"
    spec = importlib.util.spec_from_file_location("load_comp_dump", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    called: list[str] = []

    def fake_query_tsv(sql: str) -> str:
        called.append(sql)
        return "1\t2\n"

    monkeypatch.setattr(
        "mysql_connection.query_tsv", fake_query_tsv, raising=False
    )
    # _run_mysql imports mysql_connection inside the live branch
    import sys

    fake_mod = MagicMock()
    fake_mod.query_tsv = fake_query_tsv
    monkeypatch.setitem(sys.modules, "mysql_connection", fake_mod)

    text = mod._run_mysql("SELECT 1", source="live")
    assert text == "1\t2\n"
    assert called and called[0].startswith("SELECT")
