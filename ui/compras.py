"""Interface do Módulo Compras (Pedidos, Recebimento -> Estoque + Contas a Pagar)."""

from datetime import date

import pandas as pd
import streamlit as st

from config.constants import COMPRA_STATUS, FORMAS_PAGAMENTO_COMPRA
from repositories import cadastro_repo, compra_repo
from services import compra_service
from ui.components import (
    fmt_data,
    fmt_moeda,
    get_session_user,
    mostrar_erro,
    notificar_sucesso,
    render_header,
    render_paginated_dataframe,
    to_date_col,
)


def _tab_nova_compra(usuario_id: int) -> None:
    fornecedores = cadastro_repo.list_fornecedores(somente_ativos=True)
    pecas = cadastro_repo.list_pecas(somente_ativos=True)
    contas = cadastro_repo.list_contas_financeiras(somente_ativos=True)

    if not fornecedores or not pecas:
        st.warning("Cadastre ao menos um Fornecedor e uma Peça antes de registrar compras.")
        return

    if "compra_carrinho" not in st.session_state:
        st.session_state["compra_carrinho"] = []

    with st.container(border=True):
        st.markdown("#### 1. Itens do Pedido de Compra")
        peca_map = {f"{p['sku']} - {p['nome']} (Est: {p['estoque_atual']})": p for p in pecas}
        c1, c2, c3, c4 = st.columns([3.2, 1, 1.3, 1.2], vertical_alignment="bottom")
        p_sel = c1.selectbox("Peça", list(peca_map.keys()), key="comp_add_peca")
        peca_obj = peca_map[p_sel]
        qtd = c2.number_input("Qtd", min_value=1, value=5, step=1, key="comp_add_qtd")
        custo_sug = float(peca_obj["custo_medio"] or 0.0)
        custo = c3.number_input("Custo Unit. (R$)", min_value=0.0, value=custo_sug, step=1.0, key="comp_add_custo")
        if c4.button("Adicionar", icon=":material/add:", use_container_width=True, key="btn_comp_add"):
            st.session_state["compra_carrinho"].append(
                {
                    "peca_id": peca_obj["id"],
                    "sku": peca_obj["sku"],
                    "nome": peca_obj["nome"],
                    "quantidade": int(qtd),
                    "custo_unitario": float(custo),
                    "subtotal": round(int(qtd) * float(custo), 2),
                }
            )
            st.rerun()

        carrinho = st.session_state["compra_carrinho"]
        if carrinho:
            df_car = pd.DataFrame(carrinho)[["sku", "nome", "quantidade", "custo_unitario", "subtotal"]].copy()
            df_car["custo_unitario"] = df_car["custo_unitario"].apply(fmt_moeda)
            df_car["subtotal"] = df_car["subtotal"].apply(fmt_moeda)
            df_car.columns = ["SKU", "Peça", "Qtd", "Custo Unit.", "Subtotal"]
            st.dataframe(df_car, use_container_width=True, hide_index=True)

            total_pedido = sum(i["subtotal"] for i in carrinho)
            col_tot, col_limp = st.columns([3.5, 1], vertical_alignment="center")
            col_tot.markdown(f"**Total do Pedido:** {fmt_moeda(total_pedido)}")
            if col_limp.button("Limpar itens", icon=":material/delete_sweep:", use_container_width=True):
                st.session_state["compra_carrinho"] = []
                st.rerun()
        else:
            st.caption("Adicione uma ou mais peças acima para montar o pedido de compra.")
            return

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### 2. Fornecedor, Pagamento e Integração")
        forn_map = {f["razao_social"]: f["id"] for f in fornecedores}
        conta_map = {f"{c['nome']} ({c['tipo']})": c["id"] for c in contas}

        with st.form("form_finalizar_compra", border=False):
            f1, f2, f3 = st.columns([2.5, 1.2, 1.2])
            forn_sel = f1.selectbox("Fornecedor *", list(forn_map.keys()))
            numero_nf = f2.text_input("Número da NF")
            dt_compra = f3.date_input("Data da Compra", value=date.today(), format="DD/MM/YYYY")

            p1, p2, p3 = st.columns([1.5, 1, 2])
            forma = p1.selectbox("Forma de Pagamento", list(FORMAS_PAGAMENTO_COMPRA))
            parcelas = p2.number_input("Parcelas", min_value=1, max_value=24, value=1, step=1)
            conta_sel = p3.selectbox("Conta Financeira (se liquidar à vista)", list(conta_map.keys()))

            obs = st.text_input("Observações")
            r1, r2 = st.columns(2)
            receber_agora = r1.checkbox(
                "Confirmar recebimento agora (entrada no Estoque + Contas a Pagar)", value=True
            )
            pagar_agora = r2.checkbox(
                "Liquidar pagamento imediatamente no Fluxo de Caixa (apenas 1x)", value=False
            )

            if st.form_submit_button("Registrar Compra", type="primary", icon=":material/check:"):
                try:
                    res = compra_service.criar_pedido_compra(
                        usuario_id=usuario_id,
                        fornecedor_id=forn_map[forn_sel],
                        data_compra=dt_compra,
                        forma_pagamento=forma,
                        parcelas=int(parcelas),
                        itens=carrinho,
                        numero_nf=numero_nf,
                        observacao=obs,
                        receber_imediatamente=receber_agora,
                        pagar_imediatamente=pagar_agora,
                        conta_financeira_id=conta_map[conta_sel],
                    )
                    st.session_state["compra_carrinho"] = []
                    msg = f"Compra #{res['compra_id']} registrada ({fmt_moeda(res['valor_total'])})."
                    if res["recebida"]:
                        msg += " Estoque e Contas a Pagar atualizados."
                    notificar_sucesso(msg, res["alertas_margem"] or None)
                    st.rerun()
                except Exception as exc:
                    mostrar_erro(exc)


def _tab_historico_compras(usuario_id: int) -> None:
    fornecedores = cadastro_repo.list_fornecedores(somente_ativos=False)
    contas = cadastro_repo.list_contas_financeiras(somente_ativos=True)

    with st.container(border=True):
        f1, f2 = st.columns([1.5, 2.5], vertical_alignment="bottom")
        st_sel = f1.selectbox("Status", ["TODOS", *COMPRA_STATUS], key="comp_hist_st")
        forn_op = {"Todos os fornecedores": None} | {f["razao_social"]: f["id"] for f in fornecedores}
        forn_sel = f2.selectbox("Fornecedor", list(forn_op.keys()), key="comp_hist_forn")

    compras = compra_repo.list_compras(status=st_sel, fornecedor_id=forn_op[forn_sel])
    if not compras:
        st.info("Nenhuma compra encontrada.")
        return

    df = pd.DataFrame(compras)[
        [
            "data_compra",
            "data_recebimento",
            "fornecedor_nome",
            "numero_nf",
            "status",
            "forma_pagamento",
            "parcelas",
            "qtd_itens",
            "valor_total",
        ]
    ].copy()
    df["data_compra"] = to_date_col(df["data_compra"])
    df["data_recebimento"] = to_date_col(df["data_recebimento"])
    df["valor_total"] = df["valor_total"].apply(fmt_moeda)
    df["numero_nf"] = df["numero_nf"].fillna("-")
    df.columns = [
        "Data Compra",
        "Recebimento",
        "Fornecedor",
        "NF",
        "Status",
        "Pagamento",
        "Parcelas",
        "Itens",
        "Valor Total",
    ]
    render_paginated_dataframe(df, key_prefix="comp_historico")

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### Detalhes e Ações da Compra")
        opcoes = {
            f"{fmt_data(c['data_compra'])} | {c['fornecedor_nome']} | NF {c['numero_nf'] or '-'} | {c['status']} | {fmt_moeda(c['valor_total'])}": c
            for c in compras
        }
        sel = st.selectbox("Selecionar compra", list(opcoes.keys()))
        compra = opcoes[sel]

        itens = compra_repo.list_compra_itens(compra["id"])
        if itens:
            df_i = pd.DataFrame(itens)[["sku", "peca_nome", "quantidade", "custo_unitario", "subtotal"]].copy()
            df_i["custo_unitario"] = df_i["custo_unitario"].apply(fmt_moeda)
            df_i["subtotal"] = df_i["subtotal"].apply(fmt_moeda)
            df_i.columns = ["SKU", "Peça", "Qtd", "Custo Unit.", "Subtotal"]
            st.dataframe(df_i, use_container_width=True, hide_index=True)

        if compra["status"] == "PEDIDO":
            c_rec, c_canc = st.columns([2.5, 1])
            conta_map = {f"{c['nome']} ({c['tipo']})": c["id"] for c in contas}
            with c_rec:
                with st.form("form_receber_compra", border=False):
                    st.markdown("**Confirmar Recebimento (integra Estoque e Contas a Pagar)**")
                    r1, r2 = st.columns(2)
                    dt_rec = r1.date_input("Data de Recebimento", value=date.today(), format="DD/MM/YYYY")
                    conta_sel = r2.selectbox("Conta (se liquidar agora)", list(conta_map.keys()))
                    pagar_now = st.checkbox("Liquidar pagamento imediatamente (apenas 1x)", value=False)
                    if st.form_submit_button("Confirmar Recebimento", type="primary", icon=":material/inventory:"):
                        try:
                            alertas = compra_service.confirmar_recebimento_compra(
                                usuario_id=usuario_id,
                                compra_id=compra["id"],
                                data_recebimento=dt_rec,
                                pagar_imediatamente=pagar_now,
                                conta_financeira_id=conta_map[conta_sel],
                            )
                            notificar_sucesso(
                                f"Compra #{compra['id']} recebida. Estoque e Financeiro atualizados.",
                                alertas or None,
                            )
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)
            with c_canc:
                st.markdown("**Cancelar Pedido**")
                if st.button("Cancelar Pedido", icon=":material/cancel:", use_container_width=True):
                    try:
                        compra_service.cancelar_pedido_compra(usuario_id, compra["id"])
                        notificar_sucesso(f"Compra #{compra['id']} cancelada.")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)


def render() -> None:
    user = get_session_user()
    render_header(
        "Compras e Reposição",
        "Registro de pedidos e recebimentos de fornecedores com entrada automática no Estoque, recálculo de custo médio e geração em Contas a Pagar.",
    )
    tabs = st.tabs(["Nova Compra", "Histórico e Recebimento"])
    with tabs[0]:
        _tab_nova_compra(user["id"])
    with tabs[1]:
        _tab_historico_compras(user["id"])
