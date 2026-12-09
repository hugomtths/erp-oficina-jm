"""Rotina automatizada de manutenção de atividade (keep-alive) do PostgreSQL no Supabase.

Executada periodicamente via GitHub Actions (.github/workflows/supabase-keepalive.yml)
para evitar suspensão automática do projeto no plano gratuito do Supabase por inatividade.

Uso:
  - Em CI / GitHub Actions: define a variável de ambiente DATABASE_URL (ou SUPABASE_DB_URL).
  - Localmente: se nenhuma variável de ambiente estiver definida, lê [database].url de
    .streamlit/secrets.toml.
"""

from __future__ import annotations

import os
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

import psycopg


def _normalize_psycopg_url(raw_url: str) -> str:
    """Converte a URI (postgres://, postgresql:// ou postgresql+psycopg://) para psycopg v3 com SSL."""
    url = raw_url.strip()
    if url.startswith("postgresql+psycopg://"):
        url = "postgresql://" + url[len("postgresql+psycopg://") :]
    elif url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]

    if "sslmode=" not in url:
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}sslmode=require"
    return url


def _load_database_url() -> str:
    """Obtém a string de conexão da variável de ambiente ou do .streamlit/secrets.toml local."""
    for env_name in ("DATABASE_URL", "SUPABASE_DB_URL"):
        env_val = os.getenv(env_name, "").strip()
        if env_val:
            return _normalize_psycopg_url(env_val)

    secrets_path = Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"
    if secrets_path.exists():
        data = tomllib.loads(secrets_path.read_text(encoding="utf-8"))
        local_url = str(data.get("database", {}).get("url", "")).strip()
        if local_url and "SEU_REF" not in local_url and "SUA_SENHA" not in local_url:
            return _normalize_psycopg_url(local_url)

    raise RuntimeError(
        "Variável de ambiente DATABASE_URL / SUPABASE_DB_URL não configurada "
        "(e .streamlit/secrets.toml local indisponível). "
        "Cadastre o secret SUPABASE_DB_URL em GitHub → Settings → Secrets and variables → Actions."
    )


def run_keep_alive() -> None:
    """Executa consultas leves somente leitura no Supabase para manter a instância ativa."""
    db_url = _load_database_url()
    started_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"[{started_utc}] Iniciando keep-alive do PostgreSQL (Supabase)...")

    with psycopg.connect(db_url, connect_timeout=15, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT NOW() AT TIME ZONE 'UTC', current_database();")
            server_utc, db_name = cur.fetchone()

            cur.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM usuarios) AS total_usuarios,
                    (SELECT COUNT(*) FROM ordens_servico) AS total_os,
                    (SELECT COUNT(*) FROM vendas) AS total_vendas,
                    (SELECT COUNT(*) FROM pecas) AS total_pecas;
                """
            )
            total_usuarios, total_os, total_vendas, total_pecas = cur.fetchone()

    print(
        f"KEEP_ALIVE_OK | db={db_name} | server_utc={server_utc} | "
        f"usuarios={total_usuarios} | os={total_os} | vendas={total_vendas} | pecas={total_pecas}"
    )


if __name__ == "__main__":
    try:
        run_keep_alive()
    except Exception as exc:
        print(f"KEEP_ALIVE_ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
