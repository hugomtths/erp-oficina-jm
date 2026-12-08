"""Interface CRUD completa do Módulo Cadastro (Oficina JM)."""

import pandas as pd
import streamlit as st

from repositories import cadastro_repo
from services import cadastro_service
from ui.components import (
    aplicar_ordenacao_nome,
    fmt_bool,
    fmt_moeda,
    get_session_user,
    mostrar_erro,
    notificar_sucesso,
    render_header,
    render_paginated_dataframe,
)

_EXIBICAO_MAP = {
    "Somente ativos": "ATIVOS",
    "Todos": "TODOS",
    "Somente inativos": "INATIVOS",
}


def _form_key(base: str) -> str:
    rev = st.session_state.get(f"frev_{base}", 0)
    return f"{base}_{rev}"


def _reset_form(base: str) -> None:
    st.session_state[f"frev_{base}"] = st.session_state.get(f"frev_{base}", 0) + 1


def _reset_page(prefix: str) -> None:
    st.session_state[f"pg_num_{prefix}"] = 1


def _tab_clientes(usuario_id: int) -> None:
    with st.container(border=True):
        c_busca, c_ordem, c_exib = st.columns([2.8, 1.1, 1.4], vertical_alignment="bottom")
        busca = c_busca.text_input(
            "Buscar cliente (nome, CPF/CNPJ ou telefone)",
            key="cli_busca",
            on_change=_reset_page,
            args=("cad_clientes",),
        )
        ordem = c_ordem.selectbox(
            "Ordem (Nome)",
            ["A → Z", "Z → A"],
            key="cli_ordem",
            on_change=_reset_page,
            args=("cad_clientes",),
        )
        exib_label = c_exib.selectbox(
            "Exibição",
            list(_EXIBICAO_MAP.keys()),
            key="cli_filtro_exib",
            on_change=_reset_page,
            args=("cad_clientes",),
        )

    clientes = cadastro_repo.list_clientes(
        busca=busca,
        filtro_status=_EXIBICAO_MAP[exib_label],
    )
    if clientes:
        df = pd.DataFrame(clientes)[
            ["nome", "cpf_cnpj", "telefone", "email", "endereco", "ativo"]
        ].copy()
        df["ativo"] = df["ativo"].apply(fmt_bool)
        df = df.fillna("-")
        df.columns = ["Nome", "CPF/CNPJ", "Telefone", "E-mail", "Endereço", "Ativo"]
        df = aplicar_ordenacao_nome(df, "Nome", ordem)
        render_paginated_dataframe(df, key_prefix="cad_clientes")
    else:
        st.info("Nenhum cliente encontrado para o filtro selecionado.")

    col_novo, col_edit = st.columns(2)
    with col_novo:
        with st.expander("Novo Cliente", expanded=not bool(clientes) and exib_label == "Somente ativos"):
            with st.form(_form_key("form_novo_cliente"), clear_on_submit=False, border=False):
                nome = st.text_input("Nome completo *")
                c1, c2 = st.columns(2)
                cpf_cnpj = c1.text_input(
                    "CPF ou CNPJ",
                    max_chars=18,
                    placeholder="000.000.000-00 ou 00.000.000/0001-00",
                    help="Somente números. CPF (11 dígitos) ou CNPJ (14 dígitos) com máscara automática.",
                )
                telefone = c2.text_input(
                    "Telefone / WhatsApp *",
                    max_chars=15,
                    placeholder="(87) 99999-8888",
                    help="Somente números (DDD + 8 ou 9 dígitos). Máscara aplicada automaticamente.",
                )
                email = st.text_input("E-mail")
                endereco = st.text_input("Endereço")
                obs = st.text_area("Observações", height=68)
                if st.form_submit_button("Cadastrar Cliente", type="primary", icon=":material/person_add:"):
                    try:
                        cadastro_service.salvar_cliente(
                            usuario_id=usuario_id,
                            nome=nome,
                            telefone=telefone,
                            cpf_cnpj=cpf_cnpj,
                            email=email,
                            endereco=endereco,
                            observacoes=obs,
                        )
                        _reset_form("form_novo_cliente")
                        notificar_sucesso(f"Cliente '{nome.strip()}' cadastrado com sucesso.")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_edit:
        with st.expander("Editar ou Inativar Cliente"):
            todos_clientes = cadastro_repo.list_clientes(filtro_status="TODOS")
            if not todos_clientes:
                st.caption("Cadastre um cliente primeiro.")
            else:
                opcoes = {
                    f"{c['nome']} ({c['cpf_cnpj'] or c['telefone']}){' [INATIVO]' if not c['ativo'] else ''}": c
                    for c in todos_clientes
                }
                sel = st.selectbox("Selecione o cliente", list(opcoes.keys()), key="sel_edit_cli")
                atual = opcoes[sel]
                with st.form(f"form_edit_cliente_{atual['id']}", clear_on_submit=False, border=False):
                    nome = st.text_input("Nome *", value=atual["nome"])
                    c1, c2 = st.columns(2)
                    cpf_cnpj = c1.text_input(
                        "CPF ou CNPJ",
                        value=atual["cpf_cnpj"] or "",
                        max_chars=18,
                        placeholder="000.000.000-00 ou 00.000.000/0001-00",
                    )
                    telefone = c2.text_input(
                        "Telefone *",
                        value=atual["telefone"] or "",
                        max_chars=15,
                        placeholder="(87) 99999-8888",
                    )
                    email = st.text_input("E-mail", value=atual["email"] or "")
                    endereco = st.text_input("Endereço", value=atual["endereco"] or "")
                    obs = st.text_area("Observações", value=atual["observacoes"] or "", height=68)
                    ativo = st.checkbox("Cadastro ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Alterações", type="primary", icon=":material/save:"):
                        try:
                            cadastro_service.salvar_cliente(
                                usuario_id=usuario_id,
                                cliente_id=atual["id"],
                                nome=nome,
                                telefone=telefone,
                                cpf_cnpj=cpf_cnpj,
                                email=email,
                                endereco=endereco,
                                observacoes=obs,
                                ativo=ativo,
                            )
                            notificar_sucesso(f"Cliente '{nome.strip()}' atualizado com sucesso.")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_motos(usuario_id: int) -> None:
    clientes_ativos = cadastro_repo.list_clientes(filtro_status="ATIVOS")

    with st.container(border=True):
        c_busca, c_ordem, c_exib = st.columns([2.8, 1.1, 1.4], vertical_alignment="bottom")
        busca = c_busca.text_input(
            "Buscar moto (placa, marca, modelo ou cliente)",
            key="moto_busca",
            on_change=_reset_page,
            args=("cad_motos",),
        )
        ordem = c_ordem.selectbox(
            "Ordem (Modelo)",
            ["A → Z", "Z → A"],
            key="moto_ordem",
            on_change=_reset_page,
            args=("cad_motos",),
        )
        exib_label = c_exib.selectbox(
            "Exibição",
            list(_EXIBICAO_MAP.keys()),
            key="moto_filtro_exib",
            on_change=_reset_page,
            args=("cad_motos",),
        )

    motos = cadastro_repo.list_motos(busca=busca, filtro_status=_EXIBICAO_MAP[exib_label])
    if motos:
        df = pd.DataFrame(motos)[
            ["placa", "marca", "modelo", "ano", "cilindrada", "km_atual", "cliente_nome", "ativo"]
        ].copy()
        df["ativo"] = df["ativo"].apply(fmt_bool)
        df.columns = ["Placa", "Marca", "Modelo", "Ano", "CC", "KM Atual", "Cliente", "Ativa"]
        df = aplicar_ordenacao_nome(df, "Modelo", ordem)
        render_paginated_dataframe(df, key_prefix="cad_motos")
    else:
        st.info("Nenhuma motocicleta encontrada para o filtro selecionado.")

    col_novo, col_edit = st.columns(2)
    with col_novo:
        with st.expander("Nova Motocicleta", expanded=not bool(motos) and exib_label == "Somente ativos"):
            if not clientes_ativos:
                st.warning("Cadastre ao menos um cliente antes de cadastrar uma moto.")
            else:
                cli_map = {c["nome"]: c["id"] for c in clientes_ativos}
                with st.form(_form_key("form_nova_moto"), clear_on_submit=False, border=False):
                    cli_label = st.selectbox("Cliente proprietário *", list(cli_map.keys()))
                    c0, c_cor = st.columns(2)
                    placa = c0.text_input("Placa *", max_chars=7, placeholder="ABC1D23")
                    cor = c_cor.text_input("Cor")
                    c1, c2 = st.columns(2)
                    marca = c1.text_input("Marca * (ex.: Honda, Yamaha)")
                    modelo = c2.text_input("Modelo * (ex.: CG 160 Titan)")
                    c3, c4, c5 = st.columns(3)
                    ano = c3.number_input("Ano", min_value=1970, max_value=2035, value=2023, step=1)
                    cilindrada = c4.number_input("Cilindrada (cc)", min_value=50, max_value=2500, value=160, step=10)
                    km_atual = c5.number_input("KM Atual", min_value=0, value=0, step=500)
                    if st.form_submit_button("Cadastrar Moto", type="primary", icon=":material/add:"):
                        try:
                            cadastro_service.salvar_moto(
                                usuario_id=usuario_id,
                                cliente_id=cli_map[cli_label],
                                placa=placa,
                                marca=marca,
                                modelo=modelo,
                                ano=int(ano),
                                cilindrada=int(cilindrada),
                                cor=cor,
                                km_atual=int(km_atual),
                            )
                            _reset_form("form_nova_moto")
                            notificar_sucesso("Moto cadastrada com sucesso.")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)

    with col_edit:
        with st.expander("Editar ou Inativar Motocicleta"):
            todas_motos = cadastro_repo.list_motos(filtro_status="TODOS")
            todos_clientes = cadastro_repo.list_clientes(filtro_status="TODOS")
            if not todas_motos:
                st.caption("Nenhuma moto para editar.")
            else:
                moto_map = {
                    f"{m['placa']} — {m['marca']} {m['modelo']} ({m['cliente_nome']}){' [INATIVA]' if not m['ativo'] else ''}": m
                    for m in todas_motos
                }
                sel = st.selectbox("Selecione a moto", list(moto_map.keys()), key="sel_edit_moto")
                atual = moto_map[sel]
                cli_ids = [c["id"] for c in todos_clientes]
                cli_labels = [c["nome"] for c in todos_clientes]
                idx_cli = cli_ids.index(atual["cliente_id"]) if atual["cliente_id"] in cli_ids else 0

                with st.form(f"form_edit_moto_{atual['id']}", clear_on_submit=False, border=False):
                    cli_idx = st.selectbox(
                        "Cliente proprietário *",
                        range(len(cli_labels)),
                        index=idx_cli,
                        format_func=lambda i: cli_labels[i],
                    )
                    c0, c_cor = st.columns(2)
                    placa = c0.text_input("Placa *", value=atual["placa"], max_chars=7, placeholder="ABC1D23")
                    cor = c_cor.text_input("Cor", value=atual["cor"] or "")
                    c1, c2 = st.columns(2)
                    marca = c1.text_input("Marca *", value=atual["marca"])
                    modelo = c2.text_input("Modelo *", value=atual["modelo"])
                    c3, c4, c5 = st.columns(3)
                    ano = c3.number_input("Ano", min_value=1970, max_value=2035, value=int(atual["ano"] or 2022))
                    cilindrada = c4.number_input(
                        "Cilindrada (cc)", min_value=50, max_value=2500, value=int(atual["cilindrada"] or 160)
                    )
                    km_atual = c5.number_input("KM Atual", min_value=0, value=int(atual["km_atual"] or 0))
                    ativo = st.checkbox("Cadastro ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Alterações", type="primary", icon=":material/save:"):
                        try:
                            cadastro_service.salvar_moto(
                                usuario_id=usuario_id,
                                moto_id=atual["id"],
                                cliente_id=cli_ids[cli_idx],
                                placa=placa,
                                marca=marca,
                                modelo=modelo,
                                ano=int(ano),
                                cilindrada=int(cilindrada),
                                cor=cor,
                                km_atual=int(km_atual),
                                ativo=ativo,
                            )
                            notificar_sucesso("Moto atualizada com sucesso.")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_fornecedores(usuario_id: int) -> None:
    with st.container(border=True):
        c_busca, c_ordem, c_exib = st.columns([2.8, 1.1, 1.4], vertical_alignment="bottom")
        busca = c_busca.text_input(
            "Buscar fornecedor (razão social, fantasia ou CNPJ)",
            key="forn_busca",
            on_change=_reset_page,
            args=("cad_fornecedores",),
        )
        ordem = c_ordem.selectbox(
            "Ordem (Razão)",
            ["A → Z", "Z → A"],
            key="forn_ordem",
            on_change=_reset_page,
            args=("cad_fornecedores",),
        )
        exib_label = c_exib.selectbox(
            "Exibição",
            list(_EXIBICAO_MAP.keys()),
            key="forn_filtro_exib",
            on_change=_reset_page,
            args=("cad_fornecedores",),
        )

    fornecedores = cadastro_repo.list_fornecedores(busca=busca, filtro_status=_EXIBICAO_MAP[exib_label])
    if fornecedores:
        df = pd.DataFrame(fornecedores)[
            ["razao_social", "nome_fantasia", "cnpj", "telefone", "email", "ativo"]
        ].copy()
        df["ativo"] = df["ativo"].apply(fmt_bool)
        df = df.fillna("-")
        df.columns = ["Razão Social", "Nome Fantasia", "CNPJ", "Telefone", "E-mail", "Ativo"]
        df = aplicar_ordenacao_nome(df, "Razão Social", ordem)
        render_paginated_dataframe(df, key_prefix="cad_fornecedores")
    else:
        st.info("Nenhum fornecedor encontrado para o filtro selecionado.")

    col_novo, col_edit = st.columns(2)
    with col_novo:
        with st.expander("Novo Fornecedor", expanded=not bool(fornecedores) and exib_label == "Somente ativos"):
            with st.form(_form_key("form_novo_fornecedor"), clear_on_submit=False, border=False):
                razao = st.text_input("Razão Social *")
                c1, c2 = st.columns(2)
                fantasia = c1.text_input("Nome Fantasia")
                cnpj = c2.text_input(
                    "CNPJ",
                    max_chars=18,
                    placeholder="00.000.000/0001-00",
                    help="Somente números (14 dígitos). Máscara aplicada automaticamente.",
                )
                c3, c4 = st.columns(2)
                telefone = c3.text_input(
                    "Telefone",
                    max_chars=15,
                    placeholder="(87) 3761-1020",
                    help="Somente números (DDD + 8 ou 9 dígitos). Máscara aplicada automaticamente.",
                )
                email = c4.text_input("E-mail")
                endereco = st.text_input("Endereço")
                if st.form_submit_button("Cadastrar Fornecedor", type="primary", icon=":material/add:"):
                    try:
                        cadastro_service.salvar_fornecedor(
                            usuario_id=usuario_id,
                            razao_social=razao,
                            nome_fantasia=fantasia,
                            cnpj=cnpj,
                            telefone=telefone,
                            email=email,
                            endereco=endereco,
                        )
                        _reset_form("form_novo_fornecedor")
                        notificar_sucesso("Fornecedor cadastrado com sucesso.")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_edit:
        with st.expander("Editar ou Inativar Fornecedor"):
            todos = cadastro_repo.list_fornecedores(filtro_status="TODOS")
            if not todos:
                st.caption("Nenhum fornecedor para editar.")
            else:
                opcoes = {
                    f"{f['razao_social']}{' [INATIVO]' if not f['ativo'] else ''}": f for f in todos
                }
                sel = st.selectbox("Selecione o fornecedor", list(opcoes.keys()), key="sel_edit_forn")
                atual = opcoes[sel]
                with st.form(f"form_edit_fornecedor_{atual['id']}", clear_on_submit=False, border=False):
                    razao = st.text_input("Razão Social *", value=atual["razao_social"])
                    c1, c2 = st.columns(2)
                    fantasia = c1.text_input("Nome Fantasia", value=atual["nome_fantasia"] or "")
                    cnpj = c2.text_input(
                        "CNPJ",
                        value=atual["cnpj"] or "",
                        max_chars=18,
                        placeholder="00.000.000/0001-00",
                    )
                    c3, c4 = st.columns(2)
                    telefone = c3.text_input(
                        "Telefone",
                        value=atual["telefone"] or "",
                        max_chars=15,
                        placeholder="(87) 3761-1020",
                    )
                    email = c4.text_input("E-mail", value=atual["email"] or "")
                    endereco = st.text_input("Endereço", value=atual["endereco"] or "")
                    ativo = st.checkbox("Cadastro ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Alterações", type="primary", icon=":material/save:"):
                        try:
                            cadastro_service.salvar_fornecedor(
                                usuario_id=usuario_id,
                                fornecedor_id=atual["id"],
                                razao_social=razao,
                                nome_fantasia=fantasia,
                                cnpj=cnpj,
                                telefone=telefone,
                                email=email,
                                endereco=endereco,
                                ativo=ativo,
                            )
                            notificar_sucesso("Fornecedor atualizado com sucesso.")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_pecas(usuario_id: int) -> None:
    st.caption(
        "Novas peças iniciam com estoque zerado. Entradas e ajustes de saldo são realizados "
        "exclusivamente via Compras ou Inventário (no módulo Estoque)."
    )
    categorias = cadastro_repo.list_categorias_item(tipo="PECA")

    with st.container(border=True):
        c_busca, c_ordem, c_exib = st.columns([2.8, 1.1, 1.4], vertical_alignment="bottom")
        busca = c_busca.text_input(
            "Buscar peça (SKU, nome, marca ou localização)",
            key="peca_busca",
            on_change=_reset_page,
            args=("cad_pecas",),
        )
        ordem = c_ordem.selectbox(
            "Ordem (Peça)",
            ["A → Z", "Z → A"],
            key="peca_ordem",
            on_change=_reset_page,
            args=("cad_pecas",),
        )
        exib_label = c_exib.selectbox(
            "Exibição",
            list(_EXIBICAO_MAP.keys()),
            key="peca_filtro_exib",
            on_change=_reset_page,
            args=("cad_pecas",),
        )

    pecas = cadastro_repo.list_pecas(busca=busca, filtro_status=_EXIBICAO_MAP[exib_label])
    if pecas:
        df = pd.DataFrame(pecas)[
            [
                "sku",
                "nome",
                "categoria_nome",
                "marca",
                "localizacao_estoque",
                "custo_medio",
                "preco_venda",
                "estoque_atual",
                "estoque_minimo",
                "ativo",
            ]
        ].copy()
        df["custo_medio"] = df["custo_medio"].apply(fmt_moeda)
        df["preco_venda"] = df["preco_venda"].apply(fmt_moeda)
        df["ativo"] = df["ativo"].apply(fmt_bool)
        df = df.fillna("-")
        df.columns = [
            "SKU",
            "Peça",
            "Categoria",
            "Marca",
            "Localização",
            "Custo Médio",
            "Preço Venda",
            "Saldo",
            "Mínimo",
            "Ativa",
        ]
        df = aplicar_ordenacao_nome(df, "Peça", ordem)
        render_paginated_dataframe(df, key_prefix="cad_pecas")
    else:
        st.info("Nenhuma peça encontrada para o filtro selecionado.")

    col_novo, col_edit = st.columns(2)
    cat_map = {c["nome"]: c["id"] for c in categorias}
    with col_novo:
        with st.expander("Nova Peça", expanded=not bool(pecas) and exib_label == "Somente ativos"):
            with st.form(_form_key("form_nova_peca"), clear_on_submit=False, border=False):
                c1, c2 = st.columns(2)
                sku = c1.text_input("SKU * (ex.: FRE-004)")
                unidade = c2.selectbox("Unidade", ["UN", "KIT", "PAR", "LT", "CX"])
                nome = st.text_input("Nome da Peça *")
                cat_label = st.selectbox("Categoria *", list(cat_map.keys()))
                c3, c4 = st.columns(2)
                marca = c3.text_input("Marca")
                localizacao = c4.text_input("Localização no Estoque", value="PRAT-A1")
                c5, c6, c7 = st.columns(3)
                custo_inicial = c5.number_input("Custo Ref. (R$)", min_value=0.0, value=None, placeholder="0,00", step=1.0)
                preco_venda = c6.number_input("Preço Venda (R$) *", min_value=0.0, value=None, placeholder="0,00", step=1.0)
                estoque_minimo = c7.number_input("Estoque Mínimo", min_value=0, value=5, step=1)
                if st.form_submit_button("Cadastrar Peça", type="primary", icon=":material/add:"):
                    try:
                        if preco_venda is None:
                            raise ValueError("Informe o Preço de Venda da peça.")
                        _, alerta = cadastro_service.salvar_peca(
                            usuario_id=usuario_id,
                            sku=sku,
                            nome=nome,
                            categoria_id=cat_map[cat_label],
                            preco_venda=float(preco_venda),
                            estoque_minimo=int(estoque_minimo),
                            marca=marca,
                            localizacao_estoque=localizacao,
                            unidade=unidade,
                            custo_medio_inicial=float(custo_inicial or 0.0),
                        )
                        _reset_form("form_nova_peca")
                        notificar_sucesso("Peça cadastrada com sucesso.", [alerta] if alerta else None)
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_edit:
        with st.expander("Editar ou Inativar Peça"):
            todas = cadastro_repo.list_pecas(filtro_status="TODOS")
            if not todas:
                st.caption("Nenhuma peça para editar.")
            else:
                opcoes = {
                    f"{p['sku']} - {p['nome']}{' [INATIVA]' if not p['ativo'] else ''}": p
                    for p in todas
                }
                sel = st.selectbox("Selecione a peça", list(opcoes.keys()), key="sel_edit_peca")
                atual = opcoes[sel]
                cat_ids = [c["id"] for c in categorias]
                cat_nomes = [c["nome"] for c in categorias]
                idx_cat = cat_ids.index(atual["categoria_id"]) if atual["categoria_id"] in cat_ids else 0
                unidades = ["UN", "KIT", "PAR", "LT", "CX"]
                idx_un = unidades.index(atual["unidade"]) if atual["unidade"] in unidades else 0

                with st.form(f"form_edit_peca_{atual['id']}", clear_on_submit=False, border=False):
                    c1, c2 = st.columns(2)
                    sku = c1.text_input("SKU *", value=atual["sku"])
                    unidade = c2.selectbox("Unidade", unidades, index=idx_un)
                    nome = st.text_input("Nome *", value=atual["nome"])
                    cat_idx = st.selectbox(
                        "Categoria *",
                        range(len(cat_nomes)),
                        index=idx_cat,
                        format_func=lambda i: cat_nomes[i],
                    )
                    c3, c4 = st.columns(2)
                    marca = c3.text_input("Marca", value=atual["marca"] or "")
                    localizacao = c4.text_input("Localização", value=atual["localizacao_estoque"] or "GERAL")
                    c5, c6 = st.columns(2)
                    preco_venda = c5.number_input(
                        "Preço Venda (R$) *", min_value=0.0, value=float(atual["preco_venda"]), step=1.0
                    )
                    estoque_minimo = c6.number_input(
                        "Estoque Mínimo", min_value=0, value=int(atual["estoque_minimo"]), step=1
                    )
                    st.caption(
                        f"Saldo atual: {atual['estoque_atual']} | Custo médio: {fmt_moeda(atual['custo_medio'])}"
                    )
                    ativo = st.checkbox("Cadastro ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Alterações", type="primary", icon=":material/save:"):
                        try:
                            _, alerta = cadastro_service.salvar_peca(
                                usuario_id=usuario_id,
                                peca_id=atual["id"],
                                sku=sku,
                                nome=nome,
                                categoria_id=cat_ids[cat_idx],
                                preco_venda=float(preco_venda),
                                estoque_minimo=int(estoque_minimo),
                                marca=marca,
                                localizacao_estoque=localizacao,
                                unidade=unidade,
                                ativo=ativo,
                            )
                            notificar_sucesso("Peça atualizada com sucesso.", [alerta] if alerta else None)
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_servicos(usuario_id: int) -> None:
    categorias = cadastro_repo.list_categorias_item(tipo="SERVICO")
    with st.container(border=True):
        c_busca, c_ordem, c_exib = st.columns([2.8, 1.1, 1.4], vertical_alignment="bottom")
        busca = c_busca.text_input(
            "Buscar serviço",
            key="serv_busca",
            on_change=_reset_page,
            args=("cad_servicos",),
        )
        ordem = c_ordem.selectbox(
            "Ordem (Serviço)",
            ["A → Z", "Z → A"],
            key="serv_ordem",
            on_change=_reset_page,
            args=("cad_servicos",),
        )
        exib_label = c_exib.selectbox(
            "Exibição",
            list(_EXIBICAO_MAP.keys()),
            key="serv_filtro_exib",
            on_change=_reset_page,
            args=("cad_servicos",),
        )

    servicos = cadastro_repo.list_servicos(busca=busca, filtro_status=_EXIBICAO_MAP[exib_label])

    if servicos:
        df = pd.DataFrame(servicos)[
            ["nome", "categoria_nome", "preco_padrao", "tempo_estimado_min", "ativo"]
        ].copy()
        df["preco_padrao"] = df["preco_padrao"].apply(fmt_moeda)
        df["ativo"] = df["ativo"].apply(fmt_bool)
        df.columns = ["Serviço", "Categoria", "Preço Padrão", "Tempo Est. (min)", "Ativo"]
        df = aplicar_ordenacao_nome(df, "Serviço", ordem)
        render_paginated_dataframe(df, key_prefix="cad_servicos")
    else:
        st.info("Nenhum serviço encontrado para o filtro selecionado.")

    col_novo, col_edit = st.columns(2)
    cat_map = {c["nome"]: c["id"] for c in categorias}
    with col_novo:
        with st.expander("Novo Serviço", expanded=not bool(servicos) and exib_label == "Somente ativos"):
            with st.form(_form_key("form_novo_servico"), clear_on_submit=False, border=False):
                nome = st.text_input("Nome do Serviço *")
                cat_label = st.selectbox("Categoria *", list(cat_map.keys()))
                c1, c2 = st.columns(2)
                preco = c1.number_input("Preço Padrão (R$) *", min_value=0.0, value=80.0, step=5.0)
                tempo = c2.number_input("Tempo Estimado (min) *", min_value=5, value=60, step=15)
                desc = st.text_area("Descrição técnica", height=68)
                if st.form_submit_button("Cadastrar Serviço", type="primary", icon=":material/add:"):
                    try:
                        cadastro_service.salvar_servico(
                            usuario_id=usuario_id,
                            nome=nome,
                            categoria_id=cat_map[cat_label],
                            preco_padrao=float(preco),
                            tempo_estimado_min=int(tempo),
                            descricao=desc,
                        )
                        _reset_form("form_novo_servico")
                        notificar_sucesso("Serviço cadastrado com sucesso.")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_edit:
        with st.expander("Editar ou Inativar Serviço"):
            todos_servicos = cadastro_repo.list_servicos(filtro_status="TODOS")
            if not todos_servicos:
                st.caption("Nenhum serviço para editar.")
            else:
                opcoes = {
                    f"{s['nome']}{' [INATIVO]' if not s['ativo'] else ''}": s for s in todos_servicos
                }
                sel = st.selectbox("Selecione o serviço", list(opcoes.keys()), key="sel_edit_serv")
                atual = opcoes[sel]
                cat_ids = [c["id"] for c in categorias]
                cat_nomes = [c["nome"] for c in categorias]
                idx_cat = cat_ids.index(atual["categoria_id"]) if atual["categoria_id"] in cat_ids else 0
                with st.form(f"form_edit_servico_{atual['id']}", clear_on_submit=False, border=False):
                    nome = st.text_input("Nome *", value=atual["nome"])
                    cat_idx = st.selectbox(
                        "Categoria *",
                        range(len(cat_nomes)),
                        index=idx_cat,
                        format_func=lambda i: cat_nomes[i],
                    )
                    c1, c2 = st.columns(2)
                    preco = c1.number_input(
                        "Preço Padrão (R$) *", min_value=0.0, value=float(atual["preco_padrao"]), step=5.0
                    )
                    tempo = c2.number_input(
                        "Tempo Estimado (min)", min_value=5, value=int(atual["tempo_estimado_min"]), step=15
                    )
                    desc = st.text_area("Descrição", value=atual["descricao"] or "", height=68)
                    ativo = st.checkbox("Cadastro ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Alterações", type="primary", icon=":material/save:"):
                        try:
                            cadastro_service.salvar_servico(
                                usuario_id=usuario_id,
                                servico_id=atual["id"],
                                nome=nome,
                                categoria_id=cat_ids[cat_idx],
                                preco_padrao=float(preco),
                                tempo_estimado_min=int(tempo),
                                descricao=desc,
                                ativo=ativo,
                            )
                            notificar_sucesso("Serviço atualizado com sucesso.")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_mecanicos(usuario_id: int) -> None:
    with st.container(border=True):
        h1, h2, h3 = st.columns([2.8, 1.1, 1.4], vertical_alignment="bottom")
        h1.markdown("#### Equipe de Mecânicos")
        ordem = h2.selectbox(
            "Ordem (Nome)",
            ["A → Z", "Z → A"],
            key="mec_ordem",
            on_change=_reset_page,
            args=("cad_mecanicos",),
        )
        exib_label = h3.selectbox(
            "Exibição",
            list(_EXIBICAO_MAP.keys()),
            key="mec_filtro_exib",
            on_change=_reset_page,
            args=("cad_mecanicos",),
        )

    mecanicos = cadastro_repo.list_mecanicos(filtro_status=_EXIBICAO_MAP[exib_label])
    if mecanicos:
        df = pd.DataFrame(mecanicos)[
            ["nome", "telefone", "especialidade", "comissao_pct", "ativo"]
        ].copy()
        df["comissao_pct"] = df["comissao_pct"].apply(lambda x: f"{float(x):.1f}%")
        df["ativo"] = df["ativo"].apply(fmt_bool)
        df = df.fillna("-")
        df.columns = ["Nome", "Telefone", "Especialidade", "Comissão", "Ativo"]
        df = aplicar_ordenacao_nome(df, "Nome", ordem)
        render_paginated_dataframe(df, key_prefix="cad_mecanicos")
    else:
        st.info("Nenhum mecânico encontrado para o filtro selecionado.")

    col_novo, col_edit = st.columns(2)
    with col_novo:
        with st.expander("Novo Mecânico", expanded=not bool(mecanicos) and exib_label == "Somente ativos"):
            with st.form(_form_key("form_novo_mecanico"), clear_on_submit=False, border=False):
                nome = st.text_input("Nome completo *")
                c1, c2 = st.columns(2)
                telefone = c1.text_input(
                    "Telefone",
                    max_chars=15,
                    placeholder="(87) 99999-8888",
                    help="Somente números (DDD + 8 ou 9 dígitos). Máscara aplicada automaticamente.",
                )
                comissao = c2.number_input("Comissão (%)", min_value=0.0, max_value=100.0, value=10.0, step=1.0)
                especialidade = st.text_input("Especialidade (ex.: Motor, Elétrica, Geral)")
                if st.form_submit_button("Cadastrar Mecânico", type="primary", icon=":material/add:"):
                    try:
                        cadastro_service.salvar_mecanico(
                            usuario_id=usuario_id,
                            nome=nome,
                            telefone=telefone,
                            especialidade=especialidade,
                            comissao_pct=float(comissao),
                        )
                        _reset_form("form_novo_mecanico")
                        notificar_sucesso("Mecânico cadastrado com sucesso.")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_edit:
        with st.expander("Editar ou Inativar Mecânico"):
            todos_mecs = cadastro_repo.list_mecanicos(filtro_status="TODOS")
            if not todos_mecs:
                st.caption("Nenhum mecânico para editar.")
            else:
                opcoes = {
                    f"{m['nome']}{' [INATIVO]' if not m['ativo'] else ''}": m for m in todos_mecs
                }
                sel = st.selectbox("Selecione o mecânico", list(opcoes.keys()), key="sel_edit_mec")
                atual = opcoes[sel]
                with st.form(f"form_edit_mecanico_{atual['id']}", clear_on_submit=False, border=False):
                    nome = st.text_input("Nome *", value=atual["nome"])
                    c1, c2 = st.columns(2)
                    telefone = c1.text_input(
                        "Telefone",
                        value=atual["telefone"] or "",
                        max_chars=15,
                        placeholder="(87) 99999-8888",
                    )
                    comissao = c2.number_input(
                        "Comissão (%)", min_value=0.0, max_value=100.0, value=float(atual["comissao_pct"]), step=1.0
                    )
                    especialidade = st.text_input("Especialidade", value=atual["especialidade"] or "")
                    ativo = st.checkbox("Ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Alterações", type="primary", icon=":material/save:"):
                        try:
                            cadastro_service.salvar_mecanico(
                                usuario_id=usuario_id,
                                mecanico_id=atual["id"],
                                nome=nome,
                                telefone=telefone,
                                especialidade=especialidade,
                                comissao_pct=float(comissao),
                                ativo=ativo,
                            )
                            notificar_sucesso("Mecânico atualizado com sucesso.")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_auxiliares(usuario_id: int) -> None:
    c1, c2 = st.columns(2)

    with c1:
        with st.container(border=True):
            st.markdown("#### Contas Financeiras")
            contas = cadastro_repo.list_contas_financeiras(somente_ativos=False)
            if contas:
                df_c = pd.DataFrame(contas)[["nome", "tipo", "saldo_inicial", "ativo"]].copy()
                df_c["saldo_inicial"] = df_c["saldo_inicial"].apply(fmt_moeda)
                df_c["ativo"] = df_c["ativo"].apply(fmt_bool)
                df_c.columns = ["Conta", "Tipo", "Saldo Inicial", "Ativa"]
                render_paginated_dataframe(df_c, key_prefix="cad_contas_fin")
            with st.form(_form_key("form_nova_conta_fin"), clear_on_submit=False, border=False):
                nome = st.text_input("Nova Conta Financeira *")
                a1, a2 = st.columns(2)
                tipo = a1.selectbox("Tipo", ["CAIXA", "BANCO"])
                saldo_ini = a2.number_input("Saldo Inicial (R$)", value=0.0, step=50.0)
                if st.form_submit_button("Adicionar Conta", icon=":material/add:"):
                    try:
                        cadastro_service.criar_conta_financeira(usuario_id, nome, tipo, float(saldo_ini))
                        _reset_form("form_nova_conta_fin")
                        notificar_sucesso("Conta financeira adicionada.")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with c2:
        with st.container(border=True):
            st.markdown("#### Categorias Financeiras")
            cats_fin = cadastro_repo.list_categorias_financeiras(somente_ativos=False)
            if cats_fin:
                df_cf = pd.DataFrame(cats_fin)[["nome", "tipo", "ativo"]].copy()
                df_cf["ativo"] = df_cf["ativo"].apply(fmt_bool)
                df_cf.columns = ["Categoria", "Tipo", "Ativa"]
                render_paginated_dataframe(df_cf, key_prefix="cad_cats_fin")
            with st.form(_form_key("form_nova_cat_fin"), clear_on_submit=False, border=False):
                b1, b2 = st.columns([2, 1], vertical_alignment="bottom")
                nome = b1.text_input("Nova Categoria Financeira *")
                tipo = b2.selectbox("Tipo", ["RECEITA", "DESPESA"])
                if st.form_submit_button("Adicionar Categoria", icon=":material/add:"):
                    try:
                        cadastro_service.criar_categoria_financeira(usuario_id, nome, tipo)
                        _reset_form("form_nova_cat_fin")
                        notificar_sucesso("Categoria financeira adicionada.")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### Categorias de Peças e Serviços")
        cats_item = cadastro_repo.list_categorias_item(somente_ativos=False)
        if cats_item:
            df_ci = pd.DataFrame(cats_item)[["nome", "tipo", "ativo"]].copy()
            df_ci["ativo"] = df_ci["ativo"].apply(fmt_bool)
            df_ci.columns = ["Categoria", "Aplicação", "Ativa"]
            render_paginated_dataframe(df_ci, key_prefix="cad_cats_item")
        with st.form(_form_key("form_nova_cat_item"), clear_on_submit=False, border=False):
            ci1, ci2, ci3 = st.columns([3, 1.5, 1.2], vertical_alignment="bottom")
            nome_ci = ci1.text_input("Nova Categoria de Item *")
            tipo_ci = ci2.selectbox("Aplicação", ["PECA", "SERVICO"])
            if ci3.form_submit_button("Adicionar", icon=":material/add:", use_container_width=True):
                try:
                    cadastro_service.criar_categoria_item(usuario_id, nome_ci, tipo_ci)
                    _reset_form("form_nova_cat_item")
                    notificar_sucesso("Categoria de item adicionada.")
                    st.rerun()
                except Exception as exc:
                    mostrar_erro(exc)


def render() -> None:
    user = get_session_user()
    render_header(
        "Cadastros Base",
        "Manutenção centralizada das entidades que alimentam operações, estoque, financeiro e análises gerenciais.",
    )

    tabs = st.tabs(
        [
            "Clientes",
            "Motocicletas",
            "Fornecedores",
            "Peças",
            "Serviços",
            "Mecânicos",
            "Contas e Categorias",
        ]
    )

    with tabs[0]:
        _tab_clientes(user["id"])
    with tabs[1]:
        _tab_motos(user["id"])
    with tabs[2]:
        _tab_fornecedores(user["id"])
    with tabs[3]:
        _tab_pecas(user["id"])
    with tabs[4]:
        _tab_servicos(user["id"])
    with tabs[5]:
        _tab_mecanicos(user["id"])
    with tabs[6]:
        _tab_auxiliares(user["id"])
