"""Utilitários base para execução de consultas SQL parametrizadas."""

from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from config.db import get_engine


def fetch_all(
    sql: str,
    params: dict[str, Any] | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    """Executa SELECT e retorna lista de dicionários."""
    stmt = text(sql)
    if conn is not None:
        return [dict(row) for row in conn.execute(stmt, params or {}).mappings().all()]

    with get_engine().connect() as local_conn:
        return [
            dict(row) for row in local_conn.execute(stmt, params or {}).mappings().all()
        ]


def fetch_one(
    sql: str,
    params: dict[str, Any] | None = None,
    conn: Connection | None = None,
) -> dict[str, Any] | None:
    """Executa SELECT e retorna um único dicionário ou None."""
    stmt = text(sql)
    if conn is not None:
        row = conn.execute(stmt, params or {}).mappings().first()
        return dict(row) if row is not None else None

    with get_engine().connect() as local_conn:
        row = local_conn.execute(stmt, params or {}).mappings().first()
        return dict(row) if row is not None else None


def execute_returning(
    sql: str,
    params: dict[str, Any],
    conn: Connection,
) -> dict[str, Any] | None:
    """Executa INSERT/UPDATE com RETURNING dentro de uma transação aberta."""
    row = conn.execute(text(sql), params).mappings().first()
    return dict(row) if row is not None else None


def execute_non_query(
    sql: str,
    params: dict[str, Any],
    conn: Connection,
) -> int:
    """Executa UPDATE/DELETE sem RETURNING dentro de uma transação aberta."""
    result = conn.execute(text(sql), params)
    return int(result.rowcount or 0)
