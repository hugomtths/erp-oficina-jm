"""Tela inicial (Painel Operacional) do ERP Oficina JM."""

from datetime import date

import pandas as pd
import streamlit as st

from config.db import test_connection
from repositories import cadastro_repo, estoque_repo, financeiro_repo, os_repo, venda_repo
from services import auth_service
from ui.components import fmt_datetime, fmt_moeda, get_session_user, render_header


def render() -> None:
    user = get_session_user()
    render_header(
        "Painel Operacional",
        f"Olá, {user['nome']}. Acompanhe os indicadores imediatos de operação, estoque e caixa da Oficina JM.",
    )

    resumo = cadastro_repo.get_resumo_cadastros()
    todas_os = os_repo.list_ordens_servico()
    os_abertas = [o for o in todas_os if o["status"] in ("ABERTA", "ORCAMENTO", "APROVADA", "EM_EXECUCAO")]
    os_concluidas = [o for o in todas_os if o["status"] == "CONCLUIDA"]

    inicio_mes = date.today().replace(day=1)
    vendas_mes = venda_repo.list_vendas(status="CONCLUIDA", data_inicio=inicio_mes, data_fim=date.today())
    fat_mes = sum(float(v["valor_liquido"]) for v in vendas_mes)

    # Linha principal de KPIs operacionais
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("OS em Andamento", len(os_abertas), delta=f"{len(os_concluidas)} aguardando faturamento")
    c2.metric("Faturamento no Mês", fmt_moeda(fat_mes), delta=f"{len(vendas_mes)} vendas/OS")
    c3.metric("Base Ativa", f"{resumo['clientes']} clientes", delta=f"{resumo['motos']} motos")
    alertas_est = resumo["pecas_zeradas"] + resumo["pecas_atencao"]
    c4.metric(
        "Alertas de Estoque",
        alertas_est,
        delta=f"{resumo['pecas_zeradas']} zeradas | {resumo['pecas_atencao']} baixas",
        delta_color="inverse" if alertas_est > 0 else "normal",
    )

    # Resumo Financeiro (apenas ADMIN)
    if auth_service.has_permission(user["perfil"], "financeiro"):
        st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
        st.subheader("Posição Financeira do Mês")
        fc = financeiro_repo.get_resumo_fluxo_caixa(data_inicio=inicio_mes, data_fim=date.today())
        f1, f2, f3, f4 = st.columns(4)
        f1.metric("Entradas no Mês", fmt_moeda(fc["entradas"]))
        f2.metric("Saídas no Mês", fmt_moeda(fc["saidas"]))
        f3.metric("Saldo Realizado em Caixa", fmt_moeda(fc["saldo_realizado"]))
        f4.metric(
            "Saldo Previsto",
            fmt_moeda(fc["saldo_previsto"]),
            delta=f"CR {fmt_moeda(fc['cr_aberto'])} | CP -{fmt_moeda(fc['cp_aberto'])}",
        )

    # Listas acionáveis lado a lado
    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)
    col_os, col_est = st.columns(2)

    with col_os:
        with st.container(border=True):
            st.markdown("#### Ordens de Serviço Pendentes")
            pendentes_os = [o for o in todas_os if o["status"] not in ("FATURADA", "CANCELADA")][:8]
            if not pendentes_os:
                st.caption("Nenhuma ordem de serviço pendente no momento.")
            else:
                df_os = pd.DataFrame(pendentes_os)[
                    ["numero_os", "status", "cliente_nome", "placa", "mecanico_nome", "valor_total"]
                ].copy()
                df_os["valor_total"] = df_os["valor_total"].apply(fmt_moeda)
                df_os.columns = ["OS", "Status", "Cliente", "Placa", "Mecânico", "Total"]
                st.dataframe(df_os, use_container_width=True, hide_index=True)

    with col_est:
        with st.container(border=True):
            st.markdown("#### Peças Críticas ou Abaixo do Mínimo")
            pecas_crit = estoque_repo.list_posicao_estoque(status_alerta="CRITICO")
            pecas_aten = estoque_repo.list_posicao_estoque(status_alerta="ATENCAO")
            pecas_alerta = (pecas_crit + pecas_aten)[:8]
            if not pecas_alerta:
                st.caption("Todos os itens estão acima do estoque mínimo.")
            else:
                df_e = pd.DataFrame(pecas_alerta)[
                    ["sku", "nome", "estoque_atual", "estoque_minimo", "status_estoque"]
                ].copy()
                df_e.columns = ["SKU", "Peça", "Saldo", "Mínimo", "Situação"]
                st.dataframe(df_e, use_container_width=True, hide_index=True)

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    with st.expander("Diagnóstico da Infraestrutura (Supabase + PostgreSQL)"):
        if st.button("Verificar conexão", icon=":material/refresh:"):
            st.cache_resource.clear()
        status_db = test_connection()
        if status_db["ok"]:
            st.success("PostgreSQL (Supabase) conectado e operacional.", icon=":material/check_circle:")
            st.caption(f"Hora do servidor: {fmt_datetime(status_db['server_time'])}")
        else:
            st.error(f"Falha de conexão: {status_db['error']}", icon=":material/error:")
