"""Administração de Usuários (RBAC) e Trilha de Auditoria."""

import pandas as pd
import streamlit as st

from config.constants import PERFIS_USUARIO
from repositories import cadastro_repo, usuario_repo
from services import auth_service
from ui.components import fmt_datetime, get_session_user, mostrar_erro, render_header


def render() -> None:
    user = get_session_user()
    if not auth_service.has_permission(user["perfil"], "usuarios_logs"):
        st.error("Acesso restrito a administradores.")
        return

    render_header(
        "🔐 Usuários, Perfis (RBAC) e Auditoria",
        "Controle de acesso vinculado às contas Google e histórico de ações rastreadas no sistema.",
    )

    tab_users, tab_logs = st.tabs(["Usuários e Permissões", "Trilha de Auditoria"])

    with tab_users:
        usuarios = usuario_repo.list_usuarios()
        mecanicos = cadastro_repo.list_mecanicos(somente_ativos=True)
        if usuarios:
            df = pd.DataFrame(usuarios)[
                ["id", "nome", "email_google", "perfil", "mecanico_nome", "ativo", "ultimo_login_at"]
            ].copy()
            df["ultimo_login_at"] = df["ultimo_login_at"].apply(fmt_datetime)
            st.dataframe(df, use_container_width=True, hide_index=True)

            st.subheader("Alterar Perfil / Status de Usuário")
            opcoes = {f"#{u['id']} - {u['nome']} ({u['email_google']})": u for u in usuarios}
            sel = st.selectbox("Selecione o usuário", list(opcoes.keys()))
            alvo = opcoes[sel]

            mec_opcoes = {"Nenhum vínculo": None} | {
                f"#{m['id']} - {m['nome']}": m["id"] for m in mecanicos
            }
            mec_labels = list(mec_opcoes.keys())
            mec_vals = list(mec_opcoes.values())
            idx_mec = mec_vals.index(alvo["mecanico_id"]) if alvo["mecanico_id"] in mec_vals else 0

            with st.form("form_edit_usuario"):
                c1, c2, c3 = st.columns(3)
                perfil = c1.selectbox(
                    "Perfil RBAC",
                    list(PERFIS_USUARIO),
                    index=list(PERFIS_USUARIO).index(alvo["perfil"]),
                )
                mec_label = c2.selectbox("Vincular Mecânico (se perfil MECANICO)", mec_labels, index=idx_mec)
                ativo = c3.checkbox("Usuário ativo", value=bool(alvo["ativo"]))

                if st.form_submit_button("Salvar Permissões", type="primary"):
                    try:
                        auth_service.atualizar_acesso_usuario(
                            admin_user_id=user["id"],
                            target_user_id=alvo["id"],
                            perfil=perfil,
                            mecanico_id=mec_opcoes[mec_label],
                            ativo=ativo,
                        )
                        st.success("Permissões atualizadas com sucesso!")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with tab_logs:
        mod_sel = st.selectbox(
            "Filtrar por módulo",
            ["TODOS", "ADMINISTRACAO", "CADASTRO", "ESTOQUE", "COMPRAS", "OPERACIONAL", "VENDAS", "FINANCEIRO"],
        )
        logs = usuario_repo.list_audit_logs(modulo=mod_sel, limit=200)
        if not logs:
            st.info("Nenhum evento de auditoria encontrado.")
        else:
            df_l = pd.DataFrame(logs)[
                ["id", "created_at", "usuario_nome", "modulo", "entidade", "registro_id", "acao", "payload_json"]
            ].copy()
            df_l["created_at"] = df_l["created_at"].apply(fmt_datetime)
            st.dataframe(df_l, use_container_width=True, hide_index=True)
