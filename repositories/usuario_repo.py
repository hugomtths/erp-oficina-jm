"""Repositório de usuários (Google OAuth + RBAC) e trilha de auditoria."""

import json
from typing import Any

from sqlalchemy.engine import Connection

from repositories.base import execute_returning, fetch_all, fetch_one


def get_by_email(email_google: str, conn: Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT u.*, m.nome AS mecanico_nome
        FROM usuarios u
        LEFT JOIN mecanicos m ON m.id = u.mecanico_id
        WHERE LOWER(u.email_google) = LOWER(:email_google);
        """,
        {"email_google": email_google},
        conn=conn,
    )


def get_by_id(usuario_id: int, conn: Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT u.*, m.nome AS mecanico_nome
        FROM usuarios u
        LEFT JOIN mecanicos m ON m.id = u.mecanico_id
        WHERE u.id = :id;
        """,
        {"id": usuario_id},
        conn=conn,
    )


def upsert_google_user(
    email_google: str,
    nome: str,
    perfil_inicial: str,
    forcar_admin: bool,
    conn: Connection,
) -> dict[str, Any]:
    """Cria ou atualiza o usuário autenticado pelo Google e registra ultimo_login_at."""
    existing = get_by_email(email_google, conn=conn)
    if existing is None:
        row = execute_returning(
            """
            INSERT INTO usuarios (email_google, nome, perfil, ultimo_login_at)
            VALUES (:email_google, :nome, :perfil, NOW())
            RETURNING *;
            """,
            {
                "email_google": email_google.strip().lower(),
                "nome": nome.strip(),
                "perfil": perfil_inicial,
            },
            conn=conn,
        )
        assert row is not None
        return row

    novo_perfil = "ADMIN" if forcar_admin else existing["perfil"]
    row = execute_returning(
        """
        UPDATE usuarios
        SET nome = :nome,
            perfil = :perfil,
            ultimo_login_at = NOW()
        WHERE id = :id
        RETURNING *;
        """,
        {
            "id": existing["id"],
            "nome": nome.strip() or existing["nome"],
            "perfil": novo_perfil,
        },
        conn=conn,
    )
    assert row is not None
    return row


def list_usuarios(conn: Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT u.id, u.email_google, u.nome, u.perfil, u.mecanico_id,
               m.nome AS mecanico_nome, u.ativo, u.ultimo_login_at, u.created_at
        FROM usuarios u
        LEFT JOIN mecanicos m ON m.id = u.mecanico_id
        ORDER BY u.perfil, u.nome;
        """,
        conn=conn,
    )


def update_usuario_acesso(
    usuario_id: int,
    perfil: str,
    mecanico_id: int | None,
    ativo: bool,
    conn: Connection,
) -> dict[str, Any] | None:
    return execute_returning(
        """
        UPDATE usuarios
        SET perfil = :perfil,
            mecanico_id = :mecanico_id,
            ativo = :ativo
        WHERE id = :id
        RETURNING *;
        """,
        {
            "id": usuario_id,
            "perfil": perfil,
            "mecanico_id": mecanico_id,
            "ativo": ativo,
        },
        conn=conn,
    )


def insert_audit_log(
    usuario_id: int | None,
    modulo: str,
    entidade: str,
    registro_id: int | None,
    acao: str,
    payload: dict[str, Any] | None,
    conn: Connection,
) -> None:
    execute_returning(
        """
        INSERT INTO audit_logs (usuario_id, modulo, entidade, registro_id, acao, payload_json)
        VALUES (:usuario_id, :modulo, :entidade, :registro_id, :acao, CAST(:payload_json AS JSONB))
        RETURNING id;
        """,
        {
            "usuario_id": usuario_id,
            "modulo": modulo,
            "entidade": entidade,
            "registro_id": registro_id,
            "acao": acao,
            "payload_json": json.dumps(payload, default=str, ensure_ascii=False)
            if payload is not None
            else None,
        },
        conn=conn,
    )


def list_audit_logs(
    modulo: str | None = None,
    limit: int | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    where_clause = "WHERE a.modulo = :modulo" if modulo and modulo != "TODOS" else ""
    params: dict[str, Any] = {}
    if modulo and modulo != "TODOS":
        params["modulo"] = modulo
    limit_clause = ""
    if limit is not None:
        limit_clause = "LIMIT :limit"
        params["limit"] = limit
    return fetch_all(
        f"""
        SELECT a.id, a.created_at, u.nome AS usuario_nome, u.email_google,
               a.modulo, a.entidade, a.registro_id, a.acao, a.payload_json
        FROM audit_logs a
        LEFT JOIN usuarios u ON u.id = a.usuario_id
        {where_clause}
        ORDER BY a.created_at DESC, a.id DESC
        {limit_clause};
        """,
        params,
        conn=conn,
    )
