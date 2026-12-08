"""Serviço de autenticação, sincronização de usuários Google, RBAC e auditoria."""

from typing import Any

import streamlit as st
from sqlalchemy.engine import Connection

from config.auth import resolve_initial_profile
from config.constants import PERFIS_USUARIO, PERMISSOES_MODULOS
from config.db import get_transaction
from repositories import usuario_repo
from services.exceptions import RegraNegocioError


def has_permission(perfil: str, modulo: str) -> bool:
    """Verifica se o perfil possui permissão para acessar determinado módulo."""
    allowed = PERMISSOES_MODULOS.get(modulo, {"ADMIN"})
    return perfil.upper() in allowed


def sync_google_user(email: str, nome: str) -> dict[str, Any]:
    """Sincroniza o usuário Google autenticado com a tabela `usuarios` do PostgreSQL."""
    email_norm = email.strip().lower()
    if not email_norm:
        raise RegraNegocioError("Conta Google sem e-mail válido.")

    perfil_cfg = resolve_initial_profile(email_norm)
    forcar_admin = perfil_cfg == "ADMIN"

    with get_transaction() as conn:
        user_row = usuario_repo.upsert_google_user(
            email_google=email_norm,
            nome=nome or email_norm,
            perfil_inicial=perfil_cfg,
            forcar_admin=forcar_admin,
            conn=conn,
        )
        if not user_row["ativo"]:
            raise RegraNegocioError(
                "Sua conta está inativada no ERP da Oficina JM. Contate o administrador."
            )
    return user_row


def registrar_auditoria(
    usuario_id: int | None,
    modulo: str,
    entidade: str,
    registro_id: int | None,
    acao: str,
    payload: dict[str, Any] | None = None,
    conn: Connection | None = None,
) -> None:
    """Registra evento imutável em `audit_logs`."""
    if conn is not None:
        usuario_repo.insert_audit_log(
            usuario_id=usuario_id,
            modulo=modulo,
            entidade=entidade,
            registro_id=registro_id,
            acao=acao,
            payload=payload,
            conn=conn,
        )
        return

    with get_transaction() as local_conn:
        usuario_repo.insert_audit_log(
            usuario_id=usuario_id,
            modulo=modulo,
            entidade=entidade,
            registro_id=registro_id,
            acao=acao,
            payload=payload,
            conn=local_conn,
        )


def atualizar_acesso_usuario(
    admin_user_id: int,
    target_user_id: int,
    perfil: str,
    mecanico_id: int | None,
    ativo: bool,
) -> dict[str, Any]:
    """Atualiza perfil RBAC, vínculo de mecânico e status de um usuário."""
    perfil_norm = perfil.strip().upper()
    if perfil_norm not in PERFIS_USUARIO:
        raise RegraNegocioError(f"Perfil inválido: {perfil}.")

    if target_user_id == admin_user_id and (not ativo or perfil_norm != "ADMIN"):
        raise RegraNegocioError(
            "Você não pode inativar nem remover o perfil ADMIN da sua própria conta."
        )

    if perfil_norm != "MECANICO":
        mecanico_id = None

    with get_transaction() as conn:
        updated = usuario_repo.update_usuario_acesso(
            usuario_id=target_user_id,
            perfil=perfil_norm,
            mecanico_id=mecanico_id,
            ativo=ativo,
            conn=conn,
        )
        if updated is None:
            raise RegraNegocioError("Usuário não encontrado.")

        registrar_auditoria(
            usuario_id=admin_user_id,
            modulo="ADMINISTRACAO",
            entidade="usuarios",
            registro_id=target_user_id,
            acao="ATUALIZAR_ACESSO",
            payload={"perfil": perfil_norm, "mecanico_id": mecanico_id, "ativo": ativo},
            conn=conn,
        )

    st.cache_data.clear()
    return updated
