"""Tela inicial (Home) do ERP Oficina JM."""

import streamlit as st

from config.db import test_connection
from repositories import cadastro_repo
from ui.components import get_session_user, render_header


def render() -> None:
    user = get_session_user()
    render_header(
        "🏍️ Oficina JM — Painel Operacional",
        f"Bem-vindo(a), {user['nome']} ({user['perfil']}). Visão rápida da base cadastral e alertas de estoque.",
    )

    resumo = cadastro_repo.get_resumo_cadastros()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Clientes Ativos", resumo["clientes"])
    c2.metric("Motos Cadastradas", resumo["motos"])
    c3.metric("Peças no Catálogo", resumo["pecas"])
    c4.metric("Serviços / Mecânicos", f"{resumo['servicos']} / {resumo['mecanicos']}")

    st.subheader("Alertas Imediatos de Estoque")
    a1, a2, a3 = st.columns(3)
    a1.metric(
        "Peças Zeradas (CRÍTICO)",
        resumo["pecas_zeradas"],
        delta="Reposição urgente" if resumo["pecas_zeradas"] > 0 else "Sem rupturas",
        delta_color="inverse" if resumo["pecas_zeradas"] > 0 else "normal",
    )
    a2.metric(
        "Abaixo do Mínimo (ATENÇÃO)",
        resumo["pecas_atencao"],
    )
    a3.metric("Fornecedores Ativos", resumo["fornecedores"])

    st.divider()
    with st.expander("Status da Infraestrutura (Supabase + PostgreSQL)", expanded=False):
        if st.button("Verificar conexão agora"):
            st.cache_resource.clear()
        status_db = test_connection()
        if status_db["ok"]:
            st.success("PostgreSQL (Supabase) conectado e operacional.")
            st.caption(f"Hora do servidor: {status_db['server_time']}")
        else:
            st.error(f"Falha de conexão: {status_db['error']}")

    st.info(
        "**Fase 4 ativa:** Autenticação Google + RBAC + Auditoria, Cadastros Base (CRUD completo) "
        "e Estoque (Posição, Extrato e Inventário). Próxima etapa: **Fase 5** (Compras, OS, Vendas e Financeiro)."
    )
