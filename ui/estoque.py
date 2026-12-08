"""Interface do Módulo Estoque (Posição Atual, Extrato Imutável e Inventário)."""

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from config.constants import TIPOS_MOV_ESTOQUE
from repositories import cadastro_repo, estoque_repo
from services import auth_service, estoque_service
from ui.components import (
    aplicar_ordenacao_nome,
    fmt_data,
    fmt_moeda,
    get_session_user,
    mostrar_erro,
    notificar_sucesso,
    render_header,
    render_paginated_dataframe,
)


def _tab_posicao() -> None:
    categorias = cadastro_repo.list_categorias_item(tipo="PECA")

    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([2.2, 1.8, 1.2, 1.1], vertical_alignment="bottom")
        busca = f1.text_input("Buscar peça (SKU, nome ou localização)", key="est_busca")
        cat_opcoes = {"Todas as categorias": None} | {c["nome"]: c["id"] for c in categorias}
        cat_sel = f2.selectbox("Categoria", list(cat_opcoes.keys()), key="est_cat")
        status_sel = f3.selectbox("Situação", ["TODOS", "CRITICO", "ATENCAO", "OK"], key="est_status")
        ordem_sel = f4.selectbox("Ordem (Peça)", ["Padrão (Alertas)", "A → Z", "Z → A"], key="est_ordem")

    itens = estoque_repo.list_posicao_estoque(
        categoria_id=cat_opcoes[cat_sel],
        status_alerta=status_sel,
        busca=busca,
    )

    total_itens = len(itens)
    criticos = sum(1 for i in itens if i["status_estoque"] == "CRITICO")
    atencao = sum(1 for i in itens if i["status_estoque"] == "ATENCAO")
    valor_total = sum(float(i["valor_imobilizado"]) for i in itens)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Peças Listadas", total_itens)
    m2.metric("Em Ruptura (Crítico)", criticos)
    m3.metric("Abaixo do Mínimo", atencao)
    m4.metric("Capital Imobilizado", fmt_moeda(valor_total))

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    if not itens:
        st.info("Nenhuma peça encontrada com os filtros selecionados.")
        return

    df = pd.DataFrame(itens)[
        [
            "sku",
            "nome",
            "categoria_nome",
            "localizacao_estoque",
            "estoque_atual",
            "estoque_minimo",
            "custo_medio",
            "preco_venda",
            "margem_pct",
            "valor_imobilizado",
            "status_estoque",
        ]
    ].copy()
    df["custo_medio"] = df["custo_medio"].apply(fmt_moeda)
    df["preco_venda"] = df["preco_venda"].apply(fmt_moeda)
    df["valor_imobilizado"] = df["valor_imobilizado"].apply(fmt_moeda)
    df["margem_pct"] = df["margem_pct"].apply(lambda x: f"{float(x):.1f}%")
    df.columns = [
        "SKU",
        "Peça",
        "Categoria",
        "Localização",
        "Saldo Atual",
        "Mínimo",
        "Custo Médio",
        "Preço Venda",
        "Margem",
        "Valor Estoque",
        "Situação",
    ]
    if ordem_sel in ("A → Z", "Z → A"):
        df = aplicar_ordenacao_nome(df, "Peça", ordem_sel)
    render_paginated_dataframe(df, key_prefix="est_posicao")


def _tab_extrato() -> None:
    pecas = cadastro_repo.list_pecas(somente_ativos=False)

    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([2.5, 1.6, 1.2, 1.2], vertical_alignment="bottom")
        peca_opcoes = {"Todas as peças": None} | {f"{p['sku']} - {p['nome']}": p["id"] for p in pecas}
        peca_sel = f1.selectbox("Peça", list(peca_opcoes.keys()), key="ext_peca")
        tipo_sel = f2.selectbox("Tipo de Movimento", ["TODOS", *TIPOS_MOV_ESTOQUE], key="ext_tipo")
        dt_ini = f3.date_input("Data inicial", value=date.today() - timedelta(days=180), format="DD/MM/YYYY", key="ext_ini")
        dt_fim = f4.date_input("Data final", value=date.today(), format="DD/MM/YYYY", key="ext_fim")

    movs = estoque_repo.list_movimentacoes(
        peca_id=peca_opcoes[peca_sel],
        tipo=tipo_sel,
        data_inicio=dt_ini,
        data_fim=dt_fim,
    )
    if not movs:
        st.info("Nenhuma movimentação registrada no período selecionado.")
        return

    df = pd.DataFrame(movs)[
        [
            "data_movimento",
            "sku",
            "peca_nome",
            "tipo",
            "direcao",
            "quantidade",
            "saldo_anterior",
            "saldo_posterior",
            "custo_unitario_momento",
            "origem_tipo",
            "usuario_nome",
            "motivo",
        ]
    ].copy()
    df["data_movimento"] = df["data_movimento"].apply(fmt_data)
    df["custo_unitario_momento"] = df["custo_unitario_momento"].apply(fmt_moeda)
    df.columns = [
        "Data",
        "SKU",
        "Peça",
        "Tipo",
        "Direção",
        "Qtd",
        "Saldo Ant.",
        "Saldo Pós",
        "Custo Unit.",
        "Origem",
        "Usuário",
        "Motivo",
    ]
    render_paginated_dataframe(df, key_prefix="est_extrato", default_page_size=20)


def _tab_inventario(user: dict) -> None:
    if not auth_service.has_permission(user["perfil"], "estoque_inventario"):
        st.warning("Apenas usuários com perfil ADMIN podem realizar ajustes de inventário.", icon=":material/lock:")
        return

    st.caption(
        "Conferência física de estoque com ajuste rastreado. Toda divergência gera automaticamente "
        "um registro imutável de `AJUSTE_INVENTARIO`."
    )

    pecas = cadastro_repo.list_pecas(somente_ativos=True)
    if not pecas:
        st.info("Cadastre peças primeiro no módulo Cadastros Base.")
        return

    with st.container(border=True):
        st.markdown("#### Nova Conferência de Inventário")
        opcoes = {f"{p['sku']} - {p['nome']} (Saldo atual: {p['estoque_atual']})": p for p in pecas}
        selecionadas = st.multiselect(
            "Selecione as peças conferidas",
            list(opcoes.keys()),
            key="inv_pecas_sel",
        )

        if selecionadas:
            with st.form("form_inventario", border=False):
                c1, c2 = st.columns([1.2, 3], vertical_alignment="bottom")
                dt_inv = c1.date_input("Data do Inventário", value=date.today(), format="DD/MM/YYYY")
                obs = c2.text_input(
                    "Justificativa / Observação obrigatória *",
                    placeholder="Ex.: Contagem mensal prateleira A",
                )

                st.markdown("**Quantidade física contada por peça**")
                contagens = []
                for label in selecionadas:
                    peca = opcoes[label]
                    col_a, col_b, col_c = st.columns([3, 1.2, 1.5], vertical_alignment="center")
                    col_a.markdown(f"**{peca['sku']}** — {peca['nome']} (`{peca['localizacao_estoque']}`)")
                    col_b.caption(f"Sistema: **{peca['estoque_atual']}**")
                    qtd_contada = col_c.number_input(
                        "Contado",
                        min_value=0,
                        value=int(peca["estoque_atual"]),
                        step=1,
                        key=f"inv_qtd_{peca['id']}",
                        label_visibility="collapsed",
                    )
                    contagens.append({"peca_id": peca["id"], "saldo_contado": int(qtd_contada)})

                if st.form_submit_button(
                    "Confirmar Inventário e Gerar Ajustes",
                    type="primary",
                    icon=":material/fact_check:",
                ):
                    try:
                        res = estoque_service.registrar_inventario(
                            usuario_id=user["id"],
                            data_inventario=dt_inv,
                            observacao=obs,
                            contagens=contagens,
                        )
                        notificar_sucesso(
                            f"Inventário #{res['inventario_id']} concluído. "
                            f"Itens conferidos: {res['total_itens']} | Ajustes gerados: {res['ajustes_gerados']}."
                        )
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### Histórico de Inventários Realizados")
        invs = estoque_repo.list_inventarios()
        if invs:
            df_i = pd.DataFrame(invs)[
                ["data_inventario", "usuario_nome", "total_itens", "itens_com_divergencia", "observacao"]
            ].copy()
            df_i["data_inventario"] = df_i["data_inventario"].apply(fmt_data)
            df_i.columns = ["Data", "Responsável", "Itens Conferidos", "Divergências", "Observação"]
            render_paginated_dataframe(df_i, key_prefix="est_inventarios")
        else:
            st.caption("Nenhum inventário registrado até o momento.")


def render() -> None:
    user = get_session_user()
    render_header(
        "Estoque e Inventário",
        "Disponibilidade em tempo real, localização física, histórico imutável de movimentações e inventário auditado.",
    )

    tabs = st.tabs(["Posição Atual", "Extrato de Movimentações", "Inventário e Ajustes"])
    with tabs[0]:
        _tab_posicao()
    with tabs[1]:
        _tab_extrato()
    with tabs[2]:
        _tab_inventario(user)
