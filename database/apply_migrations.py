"""Aplica os scripts SQL da pasta database/ no PostgreSQL (Supabase)."""

from pathlib import Path
import sys
import tomllib

import psycopg


ROOT_DIR = Path(__file__).resolve().parent.parent
SECRETS_PATH = ROOT_DIR / ".streamlit" / "secrets.toml"
DATABASE_DIR = ROOT_DIR / "database"


def load_database_url() -> str:
    """Lê a URL do banco PostgreSQL em .streamlit/secrets.toml."""
    if not SECRETS_PATH.exists():
        raise FileNotFoundError(
            f"Arquivo de segredos não encontrado em {SECRETS_PATH}."
        )
    data = tomllib.loads(SECRETS_PATH.read_text(encoding="utf-8"))
    url = str(data.get("database", {}).get("url", "")).strip()
    if not url:
        raise ValueError("Chave [database].url não encontrada em secrets.toml.")
    if "sslmode=" not in url:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}sslmode=require"
    return url


def apply_sql_files(file_names: list[str]) -> None:
    """Executa sequencialmente os arquivos SQL no PostgreSQL."""
    db_url = load_database_url()
    with psycopg.connect(db_url, autocommit=True) as conn:
        for name in file_names:
            sql_path = DATABASE_DIR / name
            if not sql_path.exists():
                raise FileNotFoundError(f"Script SQL não encontrado: {sql_path}")
            sql = sql_path.read_text(encoding="utf-8")
            print(f"Aplicando {name}...")
            conn.execute(sql)
            print(f"  -> {name} aplicado com sucesso!")

        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                ORDER BY table_name;
                """
            )
            tables = [row[0] for row in cur.fetchall()]
            print(f"\nTotal de tabelas no schema public: {len(tables)}")
            for tbl in tables:
                print(f"  - {tbl}")

            cur.execute("SELECT COUNT(*) FROM contas_financeiras;")
            n_contas = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM categorias_financeiras;")
            n_cat_fin = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM categorias_item;")
            n_cat_item = cur.fetchone()[0]
            print(
                f"\nCarga base validada -> Contas Financeiras: {n_contas} | "
                f"Categorias Financeiras: {n_cat_fin} | Categorias de Itens: {n_cat_item}"
            )


if __name__ == "__main__":
    default_files = ["001_schema.sql", "002_seed_base.sql"]
    targets = sys.argv[1:] if len(sys.argv) > 1 else default_files
    apply_sql_files(targets)
