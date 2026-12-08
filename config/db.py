"""Conexão centralizada com PostgreSQL (Supabase) via SQLAlchemy + psycopg."""

from contextlib import contextmanager
from typing import Any, Iterator

import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine


def _normalize_database_url(raw_url: str) -> str:
    """Normaliza a URI do Supabase para usar o driver psycopg v3 com SSL."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]

    if "sslmode=" not in url:
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}sslmode=require"
    return url


def is_database_configured() -> bool:
    """Indica se a URL do banco está presente e preenchida em st.secrets."""
    try:
        db_section = st.secrets.get("database", {})
        url = str(db_section.get("url", "")).strip()
        return bool(url) and "SEU_REF" not in url and "SUA_SENHA" not in url
    except Exception:
        return False


@st.cache_resource(show_spinner=False)
def get_engine() -> Engine:
    """Retorna o Engine SQLAlchemy reutilizável com pool seguro para Supabase."""
    if not is_database_configured():
        raise RuntimeError(
            "Banco de dados não configurado. Preencha [database].url em .streamlit/secrets.toml."
        )

    db_url = _normalize_database_url(st.secrets["database"]["url"])
    return create_engine(
        db_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_recycle=300,
    )


@contextmanager
def get_transaction() -> Iterator[Connection]:
    """Abre uma transação atômica (COMMIT automático em sucesso, ROLLBACK em erro)."""
    engine = get_engine()
    with engine.begin() as conn:
        yield conn


def test_connection() -> dict[str, Any]:
    """Executa consulta simples no PostgreSQL para validar conectividade."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT NOW() AS server_time, version() AS pg_version;")
            ).mappings().first()
        return {
            "ok": True,
            "server_time": str(row["server_time"]) if row else None,
            "pg_version": str(row["pg_version"]) if row else None,
            "error": None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "server_time": None,
            "pg_version": None,
            "error": str(exc),
        }
