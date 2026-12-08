"""Tela inicial (Home) do ERP Oficina JM."""

from datetime import date

import streamlit as st

from config.db import test_connection
from repositories import cadastro_repo, financeiro_repo, os_repo, venda_repo
from services import auth_service
from ui.components import fmt_moeda, get_session_user, render_header


def render() -> None:
    user = get_session_user()
    render_header(
        "🏍️ Oficina JM — Painel Operacional",
        f"Bem-vindo(a), {user['nome']} ({user['perfil']}). Visão consolidada da operação, estoque e financeiro.",
    )

    resumo = cadastro_repo.get_resumo_cadastros()
    todas_os = os_repo.list_ordens_servico()
    os_abertas = sum(1 for o in todas_os if o["status"] in ("ABERTA", "ORCAMENTO", "APROVADA", "EM_EXECUCAO"))
    os_concluidas = sum(1 for o in todas_os if o["status"] == "CONCLUIDA")

    inicio_mes = date.today().replace(day=1)
    vendas_mes = venda_repo.list_vendas(status="CONCLUIDA", data_inicio=inicio_mes, data_fim=date.today())
    fat_mes = sum(float(v["valor_liquido"]) for v in vendas_mes)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("OS em Andamento", os_abertas, delta=f"{os_concluidas} aguardando faturamento")
    c2.metric("Faturamento do Mês", fmt_moeda(fat_mes), delta=f"{len(vendas_mes)} vendas/OS")
    c3.metric("Clientes / Motos", f"{resumo['clientes']} / {resumo['motos']}")
    c4.metric(
        "Alertas de Estoque",
        resumo["pecas_zeradas"] + resumo["pecas_atencao"],
        delta=f"{resumo['pecas_zeradas']} zeradas | {resumo['pecas_atencao']} baixas",
        delta_color="inverse" if (resumo["pecas_zeradas"] + resumo["pecas_atencao"]) > 0 else "normal",
    )

    if auth_service.has_permission(user["perfil"], "financeiro"):
        st.subheader("Resumo Financeiro Rápido")
        fc = financeiro_repo.get_resumo_fluxo_caixa(data_inicio=inicio_mes, data_fim=date.today())
        f1, f2, f3, f4 = st.columns(4)
        f1.metric("Entradas no Mês", fmt_moeda(fc["entradas"]))
        f2.metric("Saídas no Mês", fmt_moeda(fc["saidas"]))
        f3.metric("Saldo Realizado em Caixa", fmt_moeda(fc["saldo_realizado"]))
        f4.metric("Saldo Previsto (c/ CR - CP)", fmt_moeda(fc["saldo_previsto"]))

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

    st.success(
        "**ERP Completo da 1ª VA Operacional (Fases 1–5 concluídas):** "
        "Cadastros, Estoque/Inventário, Compras, Ordens de Serviço, Vendas e Financeiro (CP, CR, Fluxo e Conciliação) "
        "totalmente integrados. Próxima etapa: **Fase 6** (Massa de Dados Real + Documentação Técnica da 1ª VA)."
    )
