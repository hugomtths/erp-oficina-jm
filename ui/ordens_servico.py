"""Interface do Módulo Operacional (Ordens de Serviço de Motos)."""

from datetime import date, datetime, time, timezone

import pandas as pd
import streamlit as st

from config.constants import (
    FORMAS_PAGAMENTO_AVISTA,
    FORMAS_PAGAMENTO_VENDA,
    OS_STATUS,
    OS_TRANSICOES_VALIDAS,
)
from repositories import cadastro_repo, os_repo
from services import auth_service, os_service
from ui.components import fmt_datetime, fmt_moeda, get_session_user, mostrar_erro, render_header


def _tab_fila_os(user: dict) -> None:
    st.subheader("Fila de Ordens de Serviço")
    mecanicos = cadastro_repo.list_mecanicos(somente_ativos=False)

    f1, f2, f3 = st.columns([1.5, 2, 2.5])
    st_sel = f1.selectbox("Status", ["TODOS", *OS_STATUS], key="os_fila_status")

    mec_opcoes = {"Todos os mecânicos": None} | {m["nome"]: m["id"] for m in mecanicos}
    idx_mec = 0
    if user["perfil"] == "MECANICO" and user.get("mecanico_id"):
        for i, v in enumerate(mec_opcoes.values()):
            if v == user["mecanico_id"]:
                idx_mec = i
                break
    mec_sel = f2.selectbox("Mecânico", list(mec_opcoes.keys()), index=idx_mec, key="os_fila_mec")
    busca = f3.text_input("Buscar (número OS, cliente, placa ou modelo)", key="os_fila_busca")

    lista = os_repo.list_ordens_servico(
        status=st_sel,
        mecanico_id=mec_opcoes[mec_sel],
        busca=busca,
    )

    todas = os_repo.list_ordens_servico()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Abertas / Orçamento", sum(1 for o in todas if o["status"] in ("ABERTA", "ORCAMENTO")))
    m2.metric("Aprovadas / Em Execução", sum(1 for o in todas if o["status"] in ("APROVADA", "EM_EXECUCAO")))
    m3.metric("Concluídas (A Faturar)", sum(1 for o in todas if o["status"] == "CONCLUIDA"))
    m4.metric("Faturadas", sum(1 for o in todas if o["status"] == "FATURADA"))

    if not lista:
        st.info("Nenhuma Ordem de Serviço encontrada.")
        return

    df = pd.DataFrame(lista)[
        [
            "numero_os",
            "status",
            "data_abertura",
            "cliente_nome",
            "placa",
            "moto_desc",
            "mecanico_nome",
            "eh_garantia",
            "valor_total",
        ]
    ].copy()
    df["data_abertura"] = df["data_abertura"].apply(fmt_datetime)
    df["valor_total"] = df["valor_total"].apply(fmt_moeda)
    st.dataframe(df, use_container_width=True, hide_index=True)


def _tab_abrir_os(user: dict) -> None:
    st.subheader("Abrir Nova Ordem de Serviço")
    clientes = cadastro_repo.list_clientes(somente_ativos=True)
    mecanicos = cadastro_repo.list_mecanicos(somente_ativos=True)

    if not clientes:
        st.warning("Cadastre ao menos um Cliente e sua Moto no módulo Cadastros.")
        return

    cli_map = {f"#{c['id']} - {c['nome']}": c["id"] for c in clientes}
    cli_sel = st.selectbox("Cliente *", list(cli_map.keys()), key="os_nova_cli")
    cliente_id = cli_map[cli_sel]

    motos = cadastro_repo.list_motos(somente_ativos=True, cliente_id=cliente_id)
    if not motos:
        st.warning("Este cliente não possui motos cadastradas. Cadastre a moto na aba Cadastros → Motos.")
        return

    moto_map = {f"{m['placa']} - {m['marca']} {m['modelo']} (KM {m['km_atual']})": m for m in motos}
    moto_sel = st.selectbox("Motocicleta *", list(moto_map.keys()), key="os_nova_moto")
    moto_obj = moto_map[moto_sel]

    eh_garantia = st.checkbox("Retorno em Garantia (prazo padrão de 90 dias)", key="os_nova_garantia")
    os_orig_id = None
    if eh_garantia:
        os_anteriores = [
            o
            for o in os_repo.list_ordens_servico()
            if o["moto_id"] == moto_obj["id"] and o["status"] in ("CONCLUIDA", "FATURADA")
        ]
        if not os_anteriores:
            st.warning("Não há OS concluída/faturada para esta moto que possa originar garantia.")
        else:
            orig_map = {
                f"{o['numero_os']} ({fmt_datetime(o['data_abertura'])}) - {o['problema_relatado'][:40]}": o["id"]
                for o in os_anteriores
            }
            orig_sel = st.selectbox("OS de Origem da Garantia *", list(orig_map.keys()))
            os_orig_id = orig_map[orig_sel]

    mec_opcoes = {"Definir depois": None} | {m["nome"]: m["id"] for m in mecanicos}

    with st.form("form_abrir_os"):
        c1, c2, c3 = st.columns([2, 1, 1.2])
        mec_sel = c1.selectbox("Mecânico Responsável", list(mec_opcoes.keys()))
        km_entrada = c2.number_input("KM de Entrada", min_value=0, value=int(moto_obj["km_atual"] or 0), step=100)
        dt_abertura = c3.date_input("Data de Abertura", value=date.today())

        problema = st.text_area("Problema Relatado pelo Cliente *", height=90)
        diagnostico = st.text_area("Diagnóstico Inicial (opcional)", height=70)

        if st.form_submit_button("Abrir Ordem de Serviço", type="primary"):
            try:
                dt_full = datetime.combine(dt_abertura, time(9, 0), tzinfo=timezone.utc)
                nova = os_service.abrir_os(
                    usuario_id=user["id"],
                    cliente_id=cliente_id,
                    moto_id=moto_obj["id"],
                    mecanico_id=mec_opcoes[mec_sel],
                    km_entrada=int(km_entrada),
                    problema_relatado=problema,
                    diagnostico=diagnostico,
                    data_abertura=dt_full,
                    eh_garantia=eh_garantia,
                    os_origem_garantia_id=os_orig_id,
                )
                st.success(f"Ordem de Serviço **{nova['numero_os']}** aberta com sucesso!")
                st.rerun()
            except Exception as exc:
                mostrar_erro(exc)


def _tab_gerenciar_os(user: dict) -> None:
    st.subheader("Execução, Peças, Serviços e Faturamento de OS")
    lista = os_repo.list_ordens_servico()
    if not lista:
        st.info("Nenhuma OS aberta ainda.")
        return

    opcoes = {
        f"{o['numero_os']} | {o['status']} | {o['cliente_nome']} ({o['placa']}) | {fmt_moeda(o['valor_total'])}": o["id"]
        for o in lista
    }
    sel_label = st.selectbox("Selecione a Ordem de Serviço", list(opcoes.keys()), key="os_ger_sel")
    os_id = opcoes[sel_label]

    os_det = os_repo.get_os_detalhada(os_id)
    assert os_det is not None
    os_servs = os_repo.list_os_servicos(os_id)
    os_pecas = os_repo.list_os_pecas(os_id)
    historico = os_repo.list_historico_status(os_id)

    # Cabeçalho de métricas
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Status", os_det["status"])
    k2.metric("Serviços", fmt_moeda(os_det["valor_servicos"]))
    k3.metric("Peças", fmt_moeda(os_det["valor_pecas"]))
    k4.metric("Desconto", fmt_moeda(os_det["desconto"]))
    k5.metric("Total da OS", fmt_moeda(os_det["valor_total"]))

    garantia_tag = f" | 🛡️ **GARANTIA da {os_det['os_origem_numero']}**" if os_det["eh_garantia"] else ""
    st.caption(
        f"**Cliente:** {os_det['cliente_nome']} ({os_det['cliente_telefone']}) | "
        f"**Moto:** {os_det['marca']} {os_det['modelo']} (`{os_det['placa']}`, KM {os_det['km_entrada']}) | "
        f"**Mecânico:** {os_det['mecanico_nome'] or 'Não atribuído'}{garantia_tag}"
    )
    st.write(f"**Relato:** {os_det['problema_relatado']}")

    bloqueada_edicao = os_det["status"] in ("CONCLUIDA", "FATURADA", "CANCELADA")
    bloqueada_cabecalho = os_det["status"] in ("FATURADA", "CANCELADA")

    # 1. Edição de diagnóstico / mecânico / desconto
    if not bloqueada_cabecalho:
        with st.expander("✏️ Diagnóstico, Mecânico e Desconto"):
            mecanicos = cadastro_repo.list_mecanicos(somente_ativos=True)
            mec_labels = ["Não atribuído"] + [m["nome"] for m in mecanicos]
            mec_ids = [None] + [m["id"] for m in mecanicos]
            idx_m = mec_ids.index(os_det["mecanico_id"]) if os_det["mecanico_id"] in mec_ids else 0

            with st.form("form_edit_os_cab"):
                c1, c2 = st.columns(2)
                mec_idx = c1.selectbox(
                    "Mecânico", range(len(mec_labels)), index=idx_m, format_func=lambda i: mec_labels[i]
                )
                desc_val = c2.number_input("Desconto (R$)", min_value=0.0, value=float(os_det["desconto"]), step=5.0)
                just_desc = st.text_input(
                    "Justificativa do Desconto (obrigatório acima de 10% - somente ADMIN)",
                    value=os_det["justificativa_desconto"] or "",
                )
                diag = st.text_area("Diagnóstico Técnico", value=os_det["diagnostico"] or "", height=80)
                if st.form_submit_button("Salvar Diagnóstico / Desconto"):
                    try:
                        os_service.atualizar_cabecalho_os(
                            usuario_id=user["id"],
                            perfil_usuario=user["perfil"],
                            os_id=os_id,
                            mecanico_id=mec_ids[mec_idx],
                            diagnostico=diag,
                            desconto=float(desc_val),
                            justificativa_desconto=just_desc,
                        )
                        st.success("Dados da OS atualizados!")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    # 2. Serviços e Peças lado a lado
    col_s, col_p = st.columns(2)

    with col_s:
        st.markdown("#### 🔧 Serviços (Mão de Obra)")
        if os_servs:
            df_s = pd.DataFrame(os_servs)[["id", "servico_nome", "quantidade", "valor_unitario_momento", "subtotal"]].copy()
            df_s["valor_unitario_momento"] = df_s["valor_unitario_momento"].apply(fmt_moeda)
            df_s["subtotal"] = df_s["subtotal"].apply(fmt_moeda)
            st.dataframe(df_s, use_container_width=True, hide_index=True)
        else:
            st.caption("Nenhum serviço lançado.")

        if not bloqueada_edicao:
            serv_cat = cadastro_repo.list_servicos(somente_ativos=True)
            if serv_cat:
                s_map = {f"{s['nome']} ({fmt_moeda(s['preco_padrao'])})": s for s in serv_cat}
                with st.form("form_add_os_serv"):
                    s_sel = st.selectbox("Adicionar Serviço", list(s_map.keys()))
                    s_obj = s_map[s_sel]
                    sc1, sc2 = st.columns(2)
                    sqtd = sc1.number_input("Qtd", min_value=1, value=1, step=1)
                    sval_default = 0.0 if os_det["eh_garantia"] else float(s_obj["preco_padrao"])
                    sval = sc2.number_input("Valor Unit. (R$)", min_value=0.0, value=sval_default, step=5.0)
                    if st.form_submit_button("➕ Lançar Serviço"):
                        try:
                            os_service.adicionar_servico_os(
                                usuario_id=user["id"],
                                os_id=os_id,
                                servico_id=s_obj["id"],
                                quantidade=int(sqtd),
                                valor_unitario=float(sval),
                            )
                            st.success("Serviço adicionado à OS!")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)

            if os_servs:
                rem_s_map = {f"#{s['id']} - {s['servico_nome']}": s["id"] for s in os_servs}
                rs1, rs2 = st.columns([3, 1])
                rs_sel = rs1.selectbox("Remover serviço", list(rem_s_map.keys()), label_visibility="collapsed")
                if rs2.button("Remover", key="btn_rem_os_serv"):
                    try:
                        os_service.remover_servico_os(user["id"], os_id=os_id, item_id=rem_s_map[rs_sel])
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_p:
        st.markdown("#### ⚙️ Peças Aplicadas")
        if os_pecas:
            df_p = pd.DataFrame(os_pecas)[
                ["id", "sku", "peca_nome", "quantidade", "preco_unitario_momento", "subtotal", "baixado_estoque"]
            ].copy()
            df_p["preco_unitario_momento"] = df_p["preco_unitario_momento"].apply(fmt_moeda)
            df_p["subtotal"] = df_p["subtotal"].apply(fmt_moeda)
            st.dataframe(df_p, use_container_width=True, hide_index=True)
        else:
            st.caption("Nenhuma peça lançada.")

        if not bloqueada_edicao:
            pecas_cat = cadastro_repo.list_pecas(somente_ativos=True)
            if pecas_cat:
                p_map = {
                    f"{p['sku']} - {p['nome']} (Est: {p['estoque_atual']} | {fmt_moeda(p['preco_venda'])})": p
                    for p in pecas_cat
                }
                with st.form("form_add_os_peca"):
                    p_sel = st.selectbox("Adicionar Peça", list(p_map.keys()))
                    p_obj = p_map[p_sel]
                    pc1, pc2 = st.columns(2)
                    pqtd = pc1.number_input("Qtd", min_value=1, value=1, step=1)
                    pval_default = 0.0 if os_det["eh_garantia"] else float(p_obj["preco_venda"])
                    pval = pc2.number_input("Preço Unit. (R$)", min_value=0.0, value=pval_default, step=1.0)
                    if os_det["status"] == "EM_EXECUCAO":
                        st.caption("OS em execução: esta peça já será baixada imediatamente do estoque.")
                    if st.form_submit_button("➕ Lançar Peça"):
                        try:
                            _, aviso = os_service.adicionar_peca_os(
                                usuario_id=user["id"],
                                os_id=os_id,
                                peca_id=p_obj["id"],
                                quantidade=int(pqtd),
                                preco_unitario=float(pval),
                            )
                            st.success("Peça adicionada à OS!")
                            if aviso:
                                st.warning(aviso)
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)

            if os_pecas:
                rem_p_map = {f"#{p['id']} - {p['sku']} {p['peca_nome']}": p["id"] for p in os_pecas}
                rp1, rp2 = st.columns([3, 1])
                rp_sel = rp1.selectbox("Remover peça", list(rem_p_map.keys()), label_visibility="collapsed")
                if rp2.button("Remover", key="btn_rem_os_peca"):
                    try:
                        os_service.remover_peca_os(user["id"], os_id=os_id, item_id=rem_p_map[rp_sel])
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    # 3. Fluxo de Status e Faturamento
    st.divider()
    transicoes = [t for t in OS_TRANSICOES_VALIDAS.get(os_det["status"], ()) if t != "FATURADA"]

    col_st, col_fat = st.columns(2)
    with col_st:
        st.markdown("#### 🔄 Alterar Status da OS")
        if not transicoes:
            st.caption(f"Nenhuma transição operacional pendente para status `{os_det['status']}`.")
        else:
            with st.form("form_transicao_os"):
                t1, t2 = st.columns(2)
                prox = t1.selectbox("Próximo Status", transicoes)
                dt_ev = t2.date_input("Data do Evento", value=date.today())
                obs_ev = st.text_input("Observação (obrigatória para CANCELADA)")
                if prox == "EM_EXECUCAO":
                    st.info("Ao iniciar execução, todas as peças pendentes desta OS serão baixadas no Estoque.")
                elif prox == "CANCELADA":
                    st.warning("Se houver peças já baixadas, elas serão estornadas automaticamente ao Estoque.")
                if st.form_submit_button("Aplicar Mudança de Status", type="primary"):
                    try:
                        dt_full = datetime.combine(dt_ev, time(14, 0), tzinfo=timezone.utc)
                        os_service.alterar_status_os(
                            usuario_id=user["id"],
                            os_id=os_id,
                            novo_status=prox,
                            observacao=obs_ev,
                            data_evento=dt_full,
                        )
                        st.success(f"Status da OS atualizado para **{prox}**!")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_fat:
        st.markdown("#### 💰 Faturar OS (Integrar Vendas + Financeiro)")
        if os_det["status"] == "FATURADA":
            st.success(f"OS já faturada! Venda vinculada: **{os_det['numero_venda']}**.")
        elif os_det["status"] != "CONCLUIDA":
            st.caption("Conclua a execução da OS (`CONCLUIDA`) para liberar o faturamento.")
        elif not auth_service.has_permission(user["perfil"], "os_faturar"):
            st.warning("Apenas ADMIN ou ATENDENTE podem faturar a OS.")
        else:
            contas = cadastro_repo.list_contas_financeiras(somente_ativos=True)
            conta_map = {f"{c['nome']} ({c['tipo']})": c["id"] for c in contas}
            with st.form("form_faturar_os"):
                fc1, fc2 = st.columns(2)
                dt_fat = fc1.date_input("Data de Faturamento", value=date.today())
                forma = fc2.selectbox("Forma de Pagamento", list(FORMAS_PAGAMENTO_VENDA))
                fc3, fc4 = st.columns(2)
                parcelas = fc3.number_input("Parcelas (Crédito/Crediário)", min_value=1, max_value=12, value=1)
                conta_sel = fc4.selectbox("Conta Financeira (se à vista)", list(conta_map.keys()))
                if forma in FORMAS_PAGAMENTO_AVISTA:
                    st.caption("Pagamento à vista: gera CR liquidada + entrada imediata no Fluxo de Caixa.")
                else:
                    st.caption("Pagamento a prazo: gera parcelas em Contas a Receber com vencimento mensal.")
                if st.form_submit_button("✅ Faturar OS Agora", type="primary"):
                    try:
                        venda = os_service.faturar_os(
                            usuario_id=user["id"],
                            perfil_usuario=user["perfil"],
                            os_id=os_id,
                            data_faturamento=dt_fat,
                            forma_pagamento=forma,
                            parcelas=int(parcelas),
                            conta_financeira_id=conta_map[conta_sel],
                        )
                        st.success(
                            f"OS faturada com sucesso! Venda **{venda['numero_venda']}** e "
                            "lançamento financeiro gerados automaticamente."
                        )
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    # 4. Histórico de Status + Comprovante
    st.divider()
    c_hist, c_comp = st.columns(2)
    with c_hist:
        st.markdown("#### 🕒 Histórico de Status (Lead Time)")
        if historico:
            df_h = pd.DataFrame(historico)[
                ["data_evento", "status_anterior", "status_novo", "usuario_nome", "observacao"]
            ].copy()
            df_h["data_evento"] = df_h["data_evento"].apply(fmt_datetime)
            st.dataframe(df_h, use_container_width=True, hide_index=True)

    with c_comp:
        st.markdown("#### 🧾 Comprovante da Ordem de Serviço")
        txt = os_service.gerar_comprovante_os_texto(os_id)
        st.code(txt, language="text")
        st.download_button(
            "⬇️ Baixar Comprovante (.txt)",
            data=txt,
            file_name=f"{os_det['numero_os']}.txt",
            mime="text/plain",
        )


def render() -> None:
    user = get_session_user()
    render_header(
        "🔧 Ordens de Serviço (Operacional – Motos)",
        "Gestão ponta a ponta da oficina: diagnóstico, peças com baixa automática no estoque, histórico temporal de status, garantia 90 dias e faturamento integrado.",
    )
    tabs = st.tabs(["Fila de OS", "Abrir Nova OS", "Gerenciar / Faturar OS"])
    with tabs[0]:
        _tab_fila_os(user)
    with tabs[1]:
        _tab_abrir_os(user)
    with tabs[2]:
        _tab_gerenciar_os(user)
