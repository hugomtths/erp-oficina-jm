"""Interface do Módulo Financeiro (CP, CR, Fluxo de Caixa e Conciliação)."""

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from config.constants import (
    CP_STATUS,
    CR_STATUS,
    FORMAS_PAGAMENTO_COMPRA,
    FORMAS_PAGAMENTO_VENDA,
)
from repositories import cadastro_repo, financeiro_repo
from services import financeiro_service
from ui.components import (
    fmt_bool,
    fmt_data,
    fmt_moeda,
    get_session_user,
    mostrar_erro,
    notificar_sucesso,
    render_header,
    render_paginated_dataframe,
    to_date_col,
)


def _tab_contas_pagar(usuario_id: int) -> None:
    contas = cadastro_repo.list_contas_financeiras(somente_ativos=True)
    cats_desp = cadastro_repo.list_categorias_financeiras(tipo="DESPESA", somente_ativos=True)
    fornecedores = cadastro_repo.list_fornecedores(somente_ativos=True)

    with st.container(border=True):
        f1, f2, f3 = st.columns([1.4, 1.5, 1.5], vertical_alignment="bottom")
        st_sel = f1.selectbox("Status", ["TODOS", *CP_STATUS], key="cp_st")
        dt_ini = f2.date_input("Vencimento de", value=date.today() - timedelta(days=180), format="DD/MM/YYYY", key="cp_ini")
        dt_fim = f3.date_input("Vencimento até", value=date.today() + timedelta(days=180), format="DD/MM/YYYY", key="cp_fim")

    lista = financeiro_repo.list_contas_pagar(status=st_sel, data_inicio=dt_ini, data_fim=dt_fim)

    aberto = sum(float(x["valor_original"]) for x in lista if x["status"] == "ABERTA")
    vencido = sum(float(x["valor_original"]) for x in lista if x["status"] == "VENCIDA")
    pago = sum(float(x["valor_pago"]) for x in lista if x["status"] == "PAGA")

    m1, m2, m3 = st.columns(3)
    m1.metric("A Pagar (Em Aberto)", fmt_moeda(aberto))
    m2.metric("Vencido (Atrasado)", fmt_moeda(vencido))
    m3.metric("Total Pago", fmt_moeda(pago))

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    if lista:
        df = pd.DataFrame(lista)[
            [
                "status",
                "data_vencimento",
                "data_pagamento",
                "fornecedor_nome",
                "categoria_nome",
                "numero_parcela",
                "descricao",
                "valor_original",
                "valor_pago",
            ]
        ].copy()
        df["data_vencimento"] = to_date_col(df["data_vencimento"])
        df["data_pagamento"] = to_date_col(df["data_pagamento"])
        df["valor_original"] = df["valor_original"].apply(fmt_moeda)
        df["valor_pago"] = df["valor_pago"].apply(fmt_moeda)
        df.columns = [
            "Status",
            "Vencimento",
            "Pagamento",
            "Fornecedor / Origem",
            "Categoria",
            "Parcela",
            "Descrição",
            "Valor Original",
            "Valor Pago",
        ]
        render_paginated_dataframe(df, key_prefix="fin_cp")
    else:
        st.info("Nenhuma conta a pagar encontrada no filtro selecionado.")

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    c_baixa, c_nova = st.columns(2)
    conta_map = {f"{c['nome']} ({c['tipo']})": c["id"] for c in contas}

    with c_baixa:
        with st.expander("Registrar Pagamento de Título"):
            pendentes = [x for x in lista if x["status"] in ("ABERTA", "VENCIDA")]
            if not pendentes:
                st.caption("Nenhum título aberto ou vencido neste filtro.")
            else:
                cp_map = {
                    f"Venc {fmt_data(x['data_vencimento'])} | {x['descricao']} ({x['numero_parcela']} - {fmt_moeda(x['valor_original'])})": x
                    for x in pendentes
                }
                with st.form("form_pagar_cp", border=False):
                    cp_sel = st.selectbox("Título a Pagar *", list(cp_map.keys()))
                    alvo = cp_map[cp_sel]
                    p1, p2 = st.columns(2)
                    conta_sel = p1.selectbox("Conta de Saída", list(conta_map.keys()))
                    forma = p2.selectbox("Forma de Pagamento", list(FORMAS_PAGAMENTO_COMPRA))
                    p3, p4 = st.columns(2)
                    dt_pg = p3.date_input("Data do Pagamento", value=date.today(), format="DD/MM/YYYY")
                    val_pg = p4.number_input("Valor Pago (R$)", min_value=0.01, value=float(alvo["valor_original"]), step=10.0)
                    if st.form_submit_button("Confirmar Pagamento", type="primary", icon=":material/payments:"):
                        try:
                            financeiro_service.registrar_pagamento_cp(
                                usuario_id=usuario_id,
                                cp_id=alvo["id"],
                                conta_financeira_id=conta_map[conta_sel],
                                forma_pagamento=forma,
                                data_pagamento=dt_pg,
                                valor_pago=float(val_pg),
                            )
                            notificar_sucesso(f"Título #{alvo['id']} liquidado e lançado no Fluxo de Caixa.")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)

    with c_nova:
        with st.expander("Lançar Despesa Operacional Avulsa"):
            cat_map = {c["nome"]: c["id"] for c in cats_desp}
            forn_map = {"Nenhum (Despesa geral)": None} | {f["razao_social"]: f["id"] for f in fornecedores}
            rev_desp = st.session_state.get("frev_despesa_avulsa", 0)
            with st.form(f"form_nova_despesa_avulsa_{rev_desp}", clear_on_submit=False, border=False):
                desc = st.text_input("Descrição * (ex.: Aluguel Galpão Dez/2026)")
                d1, d2 = st.columns(2)
                cat_sel = d1.selectbox("Categoria *", list(cat_map.keys()))
                forn_sel = d2.selectbox("Fornecedor (opcional)", list(forn_map.keys()))
                d3, d4, d5 = st.columns(3)
                dt_em = d3.date_input("Emissão", value=date.today(), format="DD/MM/YYYY")
                dt_vc = d4.date_input("Vencimento", value=date.today(), format="DD/MM/YYYY")
                val = d5.number_input("Valor (R$) *", min_value=0.01, value=100.0, step=10.0)
                d6, d7 = st.columns(2)
                forma = d6.selectbox("Forma Pgto", list(FORMAS_PAGAMENTO_COMPRA))
                conta_sel = d7.selectbox("Conta (se já paga)", list(conta_map.keys()))
                ja_paga = st.checkbox("Já paga (baixar imediatamente no Fluxo de Caixa)", value=False)
                if st.form_submit_button("Salvar Despesa", type="primary", icon=":material/add:"):
                    try:
                        financeiro_service.registrar_despesa_avulsa(
                            usuario_id=usuario_id,
                            categoria_id=cat_map[cat_sel],
                            descricao=desc,
                            data_emissao=dt_em,
                            data_vencimento=dt_vc,
                            valor=float(val),
                            fornecedor_id=forn_map[forn_sel],
                            pagar_agora=ja_paga,
                            conta_financeira_id=conta_map[conta_sel],
                            forma_pagamento=forma,
                        )
                        st.session_state["frev_despesa_avulsa"] = rev_desp + 1
                        notificar_sucesso("Despesa registrada com sucesso.")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)


def _tab_contas_receber(usuario_id: int) -> None:
    contas = cadastro_repo.list_contas_financeiras(somente_ativos=True)

    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([1.3, 1.2, 1.3, 1.3], vertical_alignment="bottom")
        st_sel = f1.selectbox("Status", ["TODOS", *CR_STATUS], key="cr_st")
        orig_sel = f2.selectbox("Origem", ["TODOS", "OS", "BALCAO"], key="cr_orig")
        dt_ini = f3.date_input("Vencimento de", value=date.today() - timedelta(days=180), format="DD/MM/YYYY", key="cr_ini")
        dt_fim = f4.date_input("Vencimento até", value=date.today() + timedelta(days=180), format="DD/MM/YYYY", key="cr_fim")

    lista = financeiro_repo.list_contas_receber(
        status=st_sel,
        origem=orig_sel,
        data_inicio=dt_ini,
        data_fim=dt_fim,
    )

    aberto = sum(float(x["valor_original"]) for x in lista if x["status"] == "ABERTA")
    vencido = sum(float(x["valor_original"]) for x in lista if x["status"] == "VENCIDA")
    recebido = sum(float(x["valor_recebido"]) for x in lista if x["status"] == "RECEBIDA")

    m1, m2, m3 = st.columns(3)
    m1.metric("A Receber (Em Aberto)", fmt_moeda(aberto))
    m2.metric("Inadimplente (Vencido)", fmt_moeda(vencido))
    m3.metric("Total Recebido", fmt_moeda(recebido))

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    if lista:
        df = pd.DataFrame(lista)[
            [
                "status",
                "origem_label",
                "data_vencimento",
                "data_recebimento",
                "cliente_nome",
                "numero_parcela",
                "descricao",
                "valor_original",
                "valor_recebido",
            ]
        ].copy()
        df["data_vencimento"] = to_date_col(df["data_vencimento"])
        df["data_recebimento"] = to_date_col(df["data_recebimento"])
        df["valor_original"] = df["valor_original"].apply(fmt_moeda)
        df["valor_recebido"] = df["valor_recebido"].apply(fmt_moeda)
        df.columns = [
            "Status",
            "Origem",
            "Vencimento",
            "Recebimento",
            "Cliente",
            "Parcela",
            "Descrição",
            "Valor Original",
            "Valor Recebido",
        ]
        render_paginated_dataframe(df, key_prefix="fin_cr")
    else:
        st.info("Nenhum título a receber encontrado.")

    pendentes = [x for x in lista if x["status"] in ("ABERTA", "VENCIDA")]
    if pendentes:
        st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
        with st.expander("Registrar Recebimento de Título"):
            conta_map = {f"{c['nome']} ({c['tipo']})": c["id"] for c in contas}
            cr_map = {
                f"Venc {fmt_data(x['data_vencimento'])} | {x['cliente_nome']} - {x['descricao']} ({x['numero_parcela']} - {fmt_moeda(x['valor_original'])})": x
                for x in pendentes
            }
            with st.form("form_receber_cr", border=False):
                cr_sel = st.selectbox("Título a Receber *", list(cr_map.keys()))
                alvo = cr_map[cr_sel]
                r1, r2 = st.columns(2)
                conta_sel = r1.selectbox("Conta de Entrada", list(conta_map.keys()))
                forma = r2.selectbox("Forma de Recebimento", list(FORMAS_PAGAMENTO_VENDA))
                r3, r4 = st.columns(2)
                dt_rec = r3.date_input("Data do Recebimento", value=date.today(), format="DD/MM/YYYY")
                val_rec = r4.number_input("Valor Recebido (R$)", min_value=0.01, value=float(alvo["valor_original"]), step=10.0)
                if st.form_submit_button("Confirmar Recebimento", type="primary", icon=":material/check:"):
                    try:
                        financeiro_service.registrar_recebimento_cr(
                            usuario_id=usuario_id,
                            cr_id=alvo["id"],
                            conta_financeira_id=conta_map[conta_sel],
                            forma_pagamento=forma,
                            data_recebimento=dt_rec,
                            valor_recebido=float(val_rec),
                        )
                        notificar_sucesso(f"Recebimento #{alvo['id']} confirmado e lançado no Fluxo de Caixa.")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)


def _tab_fluxo_caixa() -> None:
    contas = cadastro_repo.list_contas_financeiras(somente_ativos=False)

    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([2, 1.2, 1.2, 1.2], vertical_alignment="bottom")
        conta_op = {"Todas as contas": None} | {f"{c['nome']} ({c['tipo']})": c["id"] for c in contas}
        conta_sel = f1.selectbox("Conta Financeira", list(conta_op.keys()), key="fc_conta")
        tipo_sel = f2.selectbox("Tipo", ["TODOS", "ENTRADA", "SAIDA"], key="fc_tipo")
        dt_ini = f3.date_input("Data inicial", value=date.today() - timedelta(days=180), format="DD/MM/YYYY", key="fc_ini")
        dt_fim = f4.date_input("Data final", value=date.today(), format="DD/MM/YYYY", key="fc_fim")

    resumo = financeiro_repo.get_resumo_fluxo_caixa(
        conta_financeira_id=conta_op[conta_sel],
        data_inicio=dt_ini,
        data_fim=dt_fim,
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Entradas (Período)", fmt_moeda(resumo["entradas"]))
    k2.metric("Saídas (Período)", fmt_moeda(resumo["saidas"]))
    k3.metric("Saldo Realizado", fmt_moeda(resumo["saldo_realizado"]))
    k4.metric(
        "Saldo Previsto",
        fmt_moeda(resumo["saldo_previsto"]),
        delta=f"CR {fmt_moeda(resumo['cr_aberto'])} | CP -{fmt_moeda(resumo['cp_aberto'])}",
    )

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    movs = financeiro_repo.list_movimentacoes_financeiras(
        conta_financeira_id=conta_op[conta_sel],
        tipo=tipo_sel,
        data_inicio=dt_ini,
        data_fim=dt_fim,
    )
    if not movs:
        st.info("Nenhuma movimentação financeira no período selecionado.")
        return

    df = pd.DataFrame(movs)[
        [
            "data_movimento",
            "conta_nome",
            "tipo",
            "categoria_nome",
            "forma_pagamento",
            "valor",
            "conciliado",
            "descricao",
            "usuario_nome",
        ]
    ].copy()
    df["data_movimento"] = to_date_col(df["data_movimento"])
    df["valor"] = df["valor"].apply(fmt_moeda)
    df["conciliado"] = df["conciliado"].apply(fmt_bool)
    df.columns = [
        "Data",
        "Conta",
        "Tipo",
        "Categoria",
        "Forma",
        "Valor",
        "Conciliado",
        "Descrição",
        "Usuário",
    ]
    render_paginated_dataframe(df, key_prefix="fin_fluxo", default_page_size=20)


def _tab_conciliacao(usuario_id: int) -> None:
    st.caption(
        "Conferência entre o saldo calculado pelo ERP e o saldo real do extrato/caixa. "
        "Lançamentos conciliados ficam travados contra alteração ou exclusão via trigger no PostgreSQL."
    )
    contas = cadastro_repo.list_contas_financeiras(somente_ativos=True)
    if not contas:
        st.warning("Cadastre ao menos uma conta financeira.")
        return

    with st.container(border=True):
        conta_map = {f"{c['nome']} ({c['tipo']})": c["id"] for c in contas}
        c1, c2, c3 = st.columns([2, 1.2, 1.2], vertical_alignment="bottom")
        conta_sel = c1.selectbox("Conta para Conciliar", list(conta_map.keys()), key="conc_conta")
        dt_ini = c2.date_input("Período de", value=date.today().replace(day=1), format="DD/MM/YYYY", key="conc_ini")
        dt_fim = c3.date_input("Período até", value=date.today(), format="DD/MM/YYYY", key="conc_fim")

    conta_id = conta_map[conta_sel]
    saldo_sistema = financeiro_repo.get_saldo_conta_ate_data(conta_id, dt_fim)
    pendentes = financeiro_repo.list_movimentacoes_financeiras(
        conta_financeira_id=conta_id,
        conciliado=False,
        data_inicio=dt_ini,
        data_fim=dt_fim,
    )

    m1, m2 = st.columns(2)
    m1.metric(f"Saldo Calculado em {fmt_data(dt_fim)}", fmt_moeda(saldo_sistema))
    m2.metric("Lançamentos Pendentes no Período", len(pendentes))

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    if not pendentes:
        st.info("Não há movimentações pendentes de conciliação para esta conta no período selecionado.")
    else:
        with st.container(border=True):
            st.markdown("#### Fechar Lote de Conciliação")
            mov_opcoes = {
                f"{fmt_data(m['data_movimento'])} | {m['tipo']} | {fmt_moeda(m['valor'])} | {m['descricao']}": m["id"]
                for m in pendentes
            }
            with st.form("form_fechar_conciliacao", border=False):
                selecionados = st.multiselect(
                    "Movimentações conferidas neste fechamento",
                    list(mov_opcoes.keys()),
                    default=list(mov_opcoes.keys()),
                )
                r1, r2 = st.columns([1.4, 2.5], vertical_alignment="bottom")
                saldo_inf = r1.number_input(
                    "Saldo Real Informado (Extrato/Gaveta) (R$)",
                    value=float(saldo_sistema),
                    step=10.0,
                )
                obs = r2.text_input(
                    "Observação / Justificativa (obrigatória se houver divergência)",
                    placeholder="Ex.: Conferido com extrato bancário do mês",
                )
                if st.form_submit_button("Fechar Conciliação", type="primary", icon=":material/lock:"):
                    try:
                        res = financeiro_service.registrar_conciliacao(
                            usuario_id=usuario_id,
                            conta_financeira_id=conta_id,
                            data_inicio=dt_ini,
                            data_fim=dt_fim,
                            mov_ids=[mov_opcoes[k] for k in selecionados],
                            saldo_informado=float(saldo_inf),
                            observacao=obs,
                        )
                        notificar_sucesso(
                            f"Conciliação #{res['id']} registrada ({res['status']}). "
                            f"{res['qtd_lancamentos']} lançamentos travados."
                        )
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### Histórico de Conciliações Fechadas")
        concs = financeiro_repo.list_conciliacoes()
        if concs:
            df_c = pd.DataFrame(concs)[
                [
                    "conta_nome",
                    "data_inicio",
                    "data_fim",
                    "saldo_sistema",
                    "saldo_informado",
                    "diferenca",
                    "status",
                    "qtd_lancamentos",
                    "usuario_nome",
                    "observacao",
                ]
            ].copy()
            df_c["data_inicio"] = to_date_col(df_c["data_inicio"])
            df_c["data_fim"] = to_date_col(df_c["data_fim"])
            df_c["saldo_sistema"] = df_c["saldo_sistema"].apply(fmt_moeda)
            df_c["saldo_informado"] = df_c["saldo_informado"].apply(fmt_moeda)
            df_c["diferenca"] = df_c["diferenca"].apply(fmt_moeda)
            df_c["observacao"] = df_c["observacao"].fillna("-")
            df_c.columns = [
                "Conta",
                "Início",
                "Fim",
                "Saldo ERP",
                "Saldo Real",
                "Diferença",
                "Status",
                "Lançamentos",
                "Responsável",
                "Observação",
            ]
            render_paginated_dataframe(df_c, key_prefix="fin_conciliacoes")
        else:
            st.caption("Nenhuma conciliação fechada até o momento.")


def render() -> None:
    user = get_session_user()
    financeiro_service.sincronizar_vencidos()

    render_header(
        "Gestão Financeira",
        "Consolidação integrada de Contas a Pagar, Contas a Receber, Fluxo de Caixa Realizado/Previsto e Conciliação Financeira.",
    )
    tabs = st.tabs(["Contas a Pagar", "Contas a Receber", "Fluxo de Caixa", "Conciliação"])
    with tabs[0]:
        _tab_contas_pagar(user["id"])
    with tabs[1]:
        _tab_contas_receber(user["id"])
    with tabs[2]:
        _tab_fluxo_caixa()
    with tabs[3]:
        _tab_conciliacao(user["id"])
