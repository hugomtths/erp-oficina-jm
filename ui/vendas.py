"""Interface do Módulo Vendas (Orçamentos, Balcão e Faturamento Unificado)."""

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from config.constants import (
    FORMAS_PAGAMENTO_AVISTA,
    FORMAS_PAGAMENTO_VENDA,
    VENDA_STATUS,
)
from repositories import cadastro_repo, venda_repo
from services import venda_service
from ui.components import (
    fmt_moeda,
    get_session_user,
    mostrar_erro,
    notificar_sucesso,
    render_header,
    render_paginated_dataframe,
    to_date_col,
)


def _tab_nova_venda_balcao(user: dict) -> None:
    clientes = cadastro_repo.list_clientes(somente_ativos=True)
    pecas = cadastro_repo.list_pecas(somente_ativos=True)
    contas = cadastro_repo.list_contas_financeiras(somente_ativos=True)

    if not clientes or not pecas:
        st.warning("Cadastre ao menos um Cliente e uma Peça antes de realizar vendas.")
        return

    if "venda_carrinho" not in st.session_state:
        st.session_state["venda_carrinho"] = []

    with st.container(border=True):
        st.markdown("#### 1. Seleção de Peças")
        peca_map = {
            f"{p['sku']} - {p['nome']} (Disp: {p['estoque_atual']} | {fmt_moeda(p['preco_venda'])})": p
            for p in pecas
        }
        c1, c2, c3, c4 = st.columns([3.2, 1, 1.3, 1.2], vertical_alignment="bottom")
        p_sel = c1.selectbox("Peça", list(peca_map.keys()), key="vnd_add_peca")
        p_obj = peca_map[p_sel]
        qtd = c2.number_input("Qtd", min_value=1, value=1, step=1, key="vnd_add_qtd")
        preco = c3.number_input(
            "Preço Unit. (R$)",
            min_value=0.0,
            value=float(p_obj["preco_venda"]),
            step=1.0,
            key="vnd_add_preco",
        )
        if c4.button("Adicionar", icon=":material/add_shopping_cart:", use_container_width=True, key="btn_vnd_add"):
            st.session_state["venda_carrinho"].append(
                {
                    "peca_id": p_obj["id"],
                    "sku": p_obj["sku"],
                    "nome": p_obj["nome"],
                    "quantidade": int(qtd),
                    "preco_unitario": float(preco),
                    "subtotal": round(int(qtd) * float(preco), 2),
                }
            )
            st.rerun()

        carrinho = st.session_state["venda_carrinho"]
        if not carrinho:
            st.caption("Adicione peças ao carrinho para montar um orçamento ou concluir a venda.")
            return

        df_car = pd.DataFrame(carrinho)[["sku", "nome", "quantidade", "preco_unitario", "subtotal"]].copy()
        df_car["preco_unitario"] = df_car["preco_unitario"].apply(fmt_moeda)
        df_car["subtotal"] = df_car["subtotal"].apply(fmt_moeda)
        df_car.columns = ["SKU", "Peça", "Qtd", "Preço Unit.", "Subtotal"]
        st.dataframe(df_car, use_container_width=True, hide_index=True)

        bruto = sum(i["subtotal"] for i in carrinho)
        ct1, ct2 = st.columns([3.5, 1], vertical_alignment="center")
        ct1.markdown(f"**Subtotal Bruto:** {fmt_moeda(bruto)}")
        if ct2.button("Limpar carrinho", icon=":material/delete_sweep:", use_container_width=True):
            st.session_state["venda_carrinho"] = []
            st.rerun()

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### 2. Cliente, Pagamento e Fechamento")
        cli_map = {c["nome"]: c["id"] for c in clientes}
        conta_map = {f"{c['nome']} ({c['tipo']})": c["id"] for c in contas}

        with st.form("form_finalizar_venda_balcao", border=False):
            v1, v2, v3 = st.columns([2.5, 1.2, 1.3])
            cli_sel = v1.selectbox("Cliente *", list(cli_map.keys()))
            dt_venda = v2.date_input("Data da Venda", value=date.today(), format="DD/MM/YYYY")
            forma = v3.selectbox("Forma de Pagamento", list(FORMAS_PAGAMENTO_VENDA))

            v4, v5, v6 = st.columns([1, 1.3, 2])
            parcelas = v4.number_input("Parcelas", min_value=1, max_value=12, value=1, step=1)
            desconto = v5.number_input("Desconto (R$)", min_value=0.0, value=0.0, step=5.0)
            conta_sel = v6.selectbox("Conta Financeira (se à vista)", list(conta_map.keys()))

            just_desc = st.text_input("Justificativa do Desconto (obrigatória acima de 10% - somente ADMIN)")
            obs = st.text_input("Observações")

            b1, b2 = st.columns(2)
            salvar_orc = b1.form_submit_button(
                "Salvar como Orçamento",
                icon=":material/description:",
                use_container_width=True,
            )
            confirmar = b2.form_submit_button(
                "Confirmar Venda (Baixar Estoque + Financeiro)",
                type="primary",
                icon=":material/check:",
                use_container_width=True,
            )

            if salvar_orc or confirmar:
                try:
                    venda = venda_service.criar_venda_balcao(
                        usuario_id=user["id"],
                        perfil_usuario=user["perfil"],
                        cliente_id=cli_map[cli_sel],
                        data_venda=dt_venda,
                        forma_pagamento=forma,
                        parcelas=int(parcelas),
                        desconto=float(desconto),
                        itens=carrinho,
                        confirmar_venda=bool(confirmar),
                        justificativa_desconto=just_desc,
                        observacao=obs,
                        conta_financeira_id=conta_map[conta_sel],
                    )
                    st.session_state["venda_carrinho"] = []
                    if confirmar:
                        notificar_sucesso(
                            f"Venda {venda['numero_venda']} concluída ({fmt_moeda(venda['valor_liquido'])}). "
                            "Estoque baixado e financeiro atualizado."
                        )
                    else:
                        notificar_sucesso(f"Orçamento {venda['numero_venda']} salvo com sucesso.")
                    st.rerun()
                except Exception as exc:
                    mostrar_erro(exc)


def _tab_historico_vendas(user: dict) -> None:
    contas = cadastro_repo.list_contas_financeiras(somente_ativos=True)

    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([1.3, 1.3, 1.2, 1.2], vertical_alignment="bottom")
        st_sel = f1.selectbox("Status", ["TODOS", *VENDA_STATUS], key="vnd_hist_st")
        orig_sel = f2.selectbox("Origem", ["TODOS", "BALCAO", "OS"], key="vnd_hist_orig")
        dt_ini = f3.date_input("Data inicial", value=date.today() - timedelta(days=180), format="DD/MM/YYYY", key="vnd_hist_ini")
        dt_fim = f4.date_input("Data final", value=date.today(), format="DD/MM/YYYY", key="vnd_hist_fim")

    vendas = venda_repo.list_vendas(
        status=st_sel,
        tipo_origem=orig_sel,
        data_inicio=dt_ini,
        data_fim=dt_fim,
    )
    if not vendas:
        st.info("Nenhuma venda encontrada no período selecionado.")
        return

    total_concl = sum(float(v["valor_liquido"]) for v in vendas if v["status"] == "CONCLUIDA")
    qtd_concl = sum(1 for v in vendas if v["status"] == "CONCLUIDA")
    m1, m2, m3 = st.columns(3)
    m1.metric("Vendas Concluídas", qtd_concl)
    m2.metric("Faturamento Líquido", fmt_moeda(total_concl))
    m3.metric("Ticket Médio", fmt_moeda(total_concl / qtd_concl if qtd_concl else 0))

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    df = pd.DataFrame(vendas)[
        [
            "numero_venda",
            "data_venda",
            "tipo_origem",
            "numero_os",
            "status",
            "cliente_nome",
            "forma_pagamento",
            "parcelas",
            "valor_liquido",
        ]
    ].copy()
    df["data_venda"] = to_date_col(df["data_venda"])
    df["valor_liquido"] = df["valor_liquido"].apply(fmt_moeda)
    df["numero_os"] = df["numero_os"].fillna("-")
    df.columns = [
        "Número",
        "Data",
        "Origem",
        "OS Vinculada",
        "Status",
        "Cliente",
        "Pagamento",
        "Parcelas",
        "Valor Líquido",
    ]
    render_paginated_dataframe(df, key_prefix="vnd_historico")

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    opcoes = {
        f"{v['numero_venda']} | {v['tipo_origem']} | {v['status']} | {v['cliente_nome']} | {fmt_moeda(v['valor_liquido'])}": v
        for v in vendas
    }
    sel = st.selectbox("Selecionar venda para comprovante ou ações", list(opcoes.keys()))
    venda = opcoes[sel]

    c_comp, c_acoes = st.columns([1.4, 1])
    with c_comp:
        with st.container(border=True):
            st.markdown("#### Comprovante de Venda")
            txt = venda_service.gerar_comprovante_texto(venda["id"])
            st.code(txt, language="text")
            st.download_button(
                "Baixar Comprovante (.txt)",
                data=txt,
                file_name=f"{venda['numero_venda']}.txt",
                mime="text/plain",
                icon=":material/download:",
            )

    with c_acoes:
        with st.container(border=True):
            st.markdown("#### Ações da Venda")
            if venda["status"] == "ORCAMENTO":
                conta_map = {f"{c['nome']} ({c['tipo']})": c["id"] for c in contas}
                with st.form("form_converter_orc", border=False):
                    st.markdown("**Converter Orçamento em Venda**")
                    dt_v = st.date_input("Data da Venda", value=date.today(), format="DD/MM/YYYY")
                    forma = st.selectbox("Forma de Pagamento", list(FORMAS_PAGAMENTO_VENDA))
                    parc = st.number_input("Parcelas", min_value=1, max_value=12, value=1)
                    conta_sel = st.selectbox("Conta Financeira (à vista)", list(conta_map.keys()))
                    if forma in FORMAS_PAGAMENTO_AVISTA:
                        st.caption("À vista: entra imediatamente no Fluxo de Caixa.")
                    if st.form_submit_button("Converter em Venda", type="primary", icon=":material/check:"):
                        try:
                            venda_service.converter_orcamento_em_venda(
                                usuario_id=user["id"],
                                venda_id=venda["id"],
                                data_venda=dt_v,
                                forma_pagamento=forma,
                                parcelas=int(parc),
                                conta_financeira_id=conta_map[conta_sel],
                            )
                            notificar_sucesso(f"Orçamento {venda['numero_venda']} convertido em venda.")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)

            if venda["status"] in ("ORCAMENTO", "CONCLUIDA") and venda["tipo_origem"] == "BALCAO":
                with st.form("form_cancelar_venda", border=False):
                    st.markdown("**Cancelar ou Estornar Venda**")
                    motivo = st.text_input("Motivo obrigatório *")
                    if st.form_submit_button("Cancelar / Estornar", icon=":material/cancel:"):
                        try:
                            venda_service.cancelar_venda(user["id"], venda["id"], motivo)
                            notificar_sucesso(f"Venda {venda['numero_venda']} cancelada/estornada.")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)
            elif venda["tipo_origem"] == "OS":
                st.caption(f"Venda originada pelo faturamento da OS {venda['numero_os'] or '-'}.")
            elif venda["status"] == "CANCELADA":
                st.caption("Esta venda encontra-se cancelada.")


def render() -> None:
    user = get_session_user()
    render_header(
        "Vendas (Balcão e Faturamento de OS)",
        "Orçamentos, vendas diretas de peças, histórico unificado de faturamento, comprovantes e integração automática com Estoque e Financeiro.",
    )
    tabs = st.tabs(["Nova Venda ou Orçamento", "Histórico e Comprovantes"])
    with tabs[0]:
        _tab_nova_venda_balcao(user)
    with tabs[1]:
        _tab_historico_vendas(user)
