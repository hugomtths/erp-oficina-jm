"""Administração de Usuários (RBAC) e Trilha de Auditoria."""

import pandas as pd
import streamlit as st

from config.constants import PERFIS_USUARIO
from repositories import cadastro_repo, usuario_repo
from services import auth_service
from ui.components import (
    fmt_bool,
    fmt_datetime,
    get_session_user,
    mostrar_erro,
    notificar_sucesso,
    render_header,
)


def render() -> None:
    user = get_session_user()
    if not auth_service.has_permission(user["perfil"], "usuarios_logs"):
        st.error("Acesso restrito a administradores.", icon=":material/lock:")
        return

    render_header(
        "Usuários, Perfis e Auditoria",
        "Controle de acesso vinculado às contas Google e registro imutável de ações do sistema.",
    )

    tab_users, tab_logs = st.tabs(["Usuários e Permissões", "Trilha de Auditoria"])

    with tab_users:
        usuarios = usuario_repo.list_usuarios()
        mecanicos = cadastro_repo.list_mecanicos(somente_ativos=True)

        if usuarios:
            with st.container(border=True):
                st.markdown("#### Contas Registradas")
                df = pd.DataFrame(usuarios)[
                    ["id", "nome", "email_google", "perfil", "mecanico_nome", "ativo", "ultimo_login_at"]
                ].copy()
                df["ativo"] = df["ativo"].apply(fmt_bool)
                df["ultimo_login_at"] = df["ultimo_login_at"].apply(fmt_datetime)
                df["mecanico_nome"] = df["mecanico_nome"].fillna("-")
                df.columns = ["ID", "Nome", "E-mail Google", "Perfil", "Mecânico Vinculado", "Ativo", "Último Acesso"]
                st.dataframe(df, use_container_width=True, hide_index=True)

            st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
            with st.container(border=True):
                st.markdown("#### Gerenciar Permissões de Acesso")
                opcoes = {f"#{u['id']} - {u['nome']} ({u['email_google']})": u for u in usuarios}
                sel = st.selectbox("Selecione o usuário", list(opcoes.keys()), key="sel_admin_user")
                alvo = opcoes[sel]

                mec_opcoes = {"Nenhum vínculo": None} | {
                    f"#{m['id']} - {m['nome']}": m["id"] for m in mecanicos
                }
                mec_labels = list(mec_opcoes.keys())
                mec_vals = list(mec_opcoes.values())
                idx_mec = mec_vals.index(alvo["mecanico_id"]) if alvo["mecanico_id"] in mec_vals else 0

                # Key vinculada ao ID + estado atual garante que o form nunca retenha valores antigos
                rev = st.session_state.get("user_perm_rev", 0)
                form_key = f"form_edit_usuario_{alvo['id']}_{rev}"

                with st.form(form_key, border=False):
                    c1, c2, c3 = st.columns([1.2, 2, 1.1], vertical_alignment="bottom")
                    perfil = c1.selectbox(
                        "Perfil RBAC",
                        list(PERFIS_USUARIO),
                        index=list(PERFIS_USUARIO).index(alvo["perfil"]),
                        key=f"u_perfil_{alvo['id']}_{rev}",
                    )
                    mec_label = c2.selectbox(
                        "Vincular Mecânico (se perfil MECANICO)",
                        mec_labels,
                        index=idx_mec,
                        key=f"u_mec_{alvo['id']}_{rev}",
                    )
                    situacao = c3.selectbox(
                        "Situação",
                        ["Ativo", "Inativo"],
                        index=0 if alvo["ativo"] else 1,
                        key=f"u_sit_{alvo['id']}_{rev}",
                    )
                    ativo = situacao == "Ativo"

                    if st.form_submit_button("Salvar Permissões", type="primary", icon=":material/save:"):
                        try:
                            with st.spinner("Salvando permissões no banco de dados..."):
                                auth_service.atualizar_acesso_usuario(
                                    admin_user_id=user["id"],
                                    target_user_id=alvo["id"],
                                    perfil=perfil,
                                    mecanico_id=mec_opcoes[mec_label],
                                    ativo=ativo,
                                )
                            st.session_state["user_perm_rev"] = rev + 1
                            notificar_sucesso(
                                f"Permissões de {alvo['nome']} atualizadas para {perfil} ({situacao})."
                            )
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)

    with tab_logs:
        with st.container(border=True):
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
                df_l["payload_json"] = df_l["payload_json"].apply(lambda x: str(x) if x is not None else "-")
                df_l.columns = ["ID", "Data/Hora", "Usuário", "Módulo", "Entidade", "Reg. ID", "Ação", "Detalhes"]
                st.dataframe(df_l, use_container_width=True, hide_index=True)
