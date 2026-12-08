"""Interface CRUD completa do Módulo Cadastro (Oficina JM)."""

import pandas as pd
import streamlit as st

from repositories import cadastro_repo
from services import cadastro_service
from ui.components import fmt_moeda, get_session_user, mostrar_erro, render_header


def _tab_clientes(usuario_id: int) -> None:
    st.subheader("Clientes")
    c_busca, c_ativos = st.columns([3, 1])
    busca = c_busca.text_input("Buscar cliente (nome, CPF/CNPJ ou telefone)", key="cli_busca")
    somente_ativos = c_ativos.checkbox("Somente ativos", value=True, key="cli_ativos")

    clientes = cadastro_repo.list_clientes(somente_ativos=somente_ativos, busca=busca)
    if clientes:
        df = pd.DataFrame(clientes)[
            ["id", "nome", "cpf_cnpj", "telefone", "email", "endereco", "ativo"]
        ]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum cliente encontrado.")

    col_novo, col_edit = st.columns(2)
    with col_novo:
        with st.expander("➕ Novo Cliente", expanded=not bool(clientes)):
            with st.form("form_novo_cliente", clear_on_submit=True):
                nome = st.text_input("Nome completo *")
                cpf_cnpj = st.text_input("CPF ou CNPJ")
                telefone = st.text_input("Telefone / WhatsApp *")
                email = st.text_input("E-mail")
                endereco = st.text_input("Endereço")
                obs = st.text_area("Observações", height=70)
                if st.form_submit_button("Cadastrar Cliente", type="primary"):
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
                        st.success("Cliente cadastrado com sucesso!")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_edit:
        with st.expander("✏️ Editar / Inativar Cliente"):
            todos_clientes = cadastro_repo.list_clientes(somente_ativos=False)
            if not todos_clientes:
                st.caption("Cadastre um cliente primeiro.")
            else:
                opcoes = {f"#{c['id']} - {c['nome']}": c for c in todos_clientes}
                sel = st.selectbox("Selecione o cliente", list(opcoes.keys()), key="sel_edit_cli")
                atual = opcoes[sel]
                with st.form("form_edit_cliente"):
                    nome = st.text_input("Nome *", value=atual["nome"])
                    cpf_cnpj = st.text_input("CPF ou CNPJ", value=atual["cpf_cnpj"] or "")
                    telefone = st.text_input("Telefone *", value=atual["telefone"] or "")
                    email = st.text_input("E-mail", value=atual["email"] or "")
                    endereco = st.text_input("Endereço", value=atual["endereco"] or "")
                    obs = st.text_area("Observações", value=atual["observacoes"] or "", height=70)
                    ativo = st.checkbox("Cadastro ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Alterações", type="primary"):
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
                            st.success("Cliente atualizado com sucesso!")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_motos(usuario_id: int) -> None:
    st.subheader("Motocicletas dos Clientes")
    clientes_ativos = cadastro_repo.list_clientes(somente_ativos=True)

    c_busca, c_ativos = st.columns([3, 1])
    busca = c_busca.text_input("Buscar moto (placa, marca, modelo ou cliente)", key="moto_busca")
    somente_ativos = c_ativos.checkbox("Somente ativas", value=True, key="moto_ativos")

    motos = cadastro_repo.list_motos(somente_ativos=somente_ativos, busca=busca)
    if motos:
        df = pd.DataFrame(motos)[
            ["id", "placa", "marca", "modelo", "ano", "cilindrada", "km_atual", "cliente_nome", "ativo"]
        ]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhuma motocicleta cadastrada.")

    col_novo, col_edit = st.columns(2)
    with col_novo:
        with st.expander("➕ Nova Moto", expanded=not bool(motos)):
            if not clientes_ativos:
                st.warning("Cadastre ao menos um cliente antes de cadastrar uma moto.")
            else:
                cli_map = {f"#{c['id']} - {c['nome']}": c["id"] for c in clientes_ativos}
                with st.form("form_nova_moto", clear_on_submit=True):
                    cli_label = st.selectbox("Cliente proprietário *", list(cli_map.keys()))
                    placa = st.text_input("Placa * (ex.: ABC1D23)")
                    c1, c2 = st.columns(2)
                    marca = c1.text_input("Marca * (ex.: Honda, Yamaha)")
                    modelo = c2.text_input("Modelo * (ex.: CG 160 Titan)")
                    c3, c4, c5 = st.columns(3)
                    ano = c3.number_input("Ano", min_value=1970, max_value=2035, value=2022, step=1)
                    cilindrada = c4.number_input("Cilindrada (cc)", min_value=50, max_value=2500, value=160, step=10)
                    km_atual = c5.number_input("KM Atual", min_value=0, value=0, step=500)
                    cor = st.text_input("Cor")
                    if st.form_submit_button("Cadastrar Moto", type="primary"):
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
                            st.success("Moto cadastrada com sucesso!")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)

    with col_edit:
        with st.expander("✏️ Editar / Inativar Moto"):
            todas_motos = cadastro_repo.list_motos(somente_ativos=False)
            todos_clientes = cadastro_repo.list_clientes(somente_ativos=False)
            if not todas_motos:
                st.caption("Nenhuma moto para editar.")
            else:
                moto_map = {
                    f"#{m['id']} - {m['placa']} ({m['marca']} {m['modelo']})": m
                    for m in todas_motos
                }
                sel = st.selectbox("Selecione a moto", list(moto_map.keys()), key="sel_edit_moto")
                atual = moto_map[sel]
                cli_ids = [c["id"] for c in todos_clientes]
                cli_labels = [f"#{c['id']} - {c['nome']}" for c in todos_clientes]
                idx_cli = cli_ids.index(atual["cliente_id"]) if atual["cliente_id"] in cli_ids else 0

                with st.form("form_edit_moto"):
                    cli_idx = st.selectbox(
                        "Cliente proprietário *",
                        range(len(cli_labels)),
                        index=idx_cli,
                        format_func=lambda i: cli_labels[i],
                    )
                    placa = st.text_input("Placa *", value=atual["placa"])
                    c1, c2 = st.columns(2)
                    marca = c1.text_input("Marca *", value=atual["marca"])
                    modelo = c2.text_input("Modelo *", value=atual["modelo"])
                    c3, c4, c5 = st.columns(3)
                    ano = c3.number_input("Ano", min_value=1970, max_value=2035, value=int(atual["ano"] or 2022))
                    cilindrada = c4.number_input(
                        "Cilindrada (cc)", min_value=50, max_value=2500, value=int(atual["cilindrada"] or 160)
                    )
                    km_atual = c5.number_input("KM Atual", min_value=0, value=int(atual["km_atual"] or 0))
                    cor = st.text_input("Cor", value=atual["cor"] or "")
                    ativo = st.checkbox("Cadastro ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Moto", type="primary"):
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
                            st.success("Moto atualizada com sucesso!")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_fornecedores(usuario_id: int) -> None:
    st.subheader("Fornecedores")
    c_busca, c_ativos = st.columns([3, 1])
    busca = c_busca.text_input("Buscar fornecedor (razão social, fantasia ou CNPJ)", key="forn_busca")
    somente_ativos = c_ativos.checkbox("Somente ativos", value=True, key="forn_ativos")

    fornecedores = cadastro_repo.list_fornecedores(somente_ativos=somente_ativos, busca=busca)
    if fornecedores:
        df = pd.DataFrame(fornecedores)[
            ["id", "razao_social", "nome_fantasia", "cnpj", "telefone", "email", "ativo"]
        ]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum fornecedor cadastrado.")

    col_novo, col_edit = st.columns(2)
    with col_novo:
        with st.expander("➕ Novo Fornecedor", expanded=not bool(fornecedores)):
            with st.form("form_novo_fornecedor", clear_on_submit=True):
                razao = st.text_input("Razão Social *")
                fantasia = st.text_input("Nome Fantasia")
                cnpj = st.text_input("CNPJ")
                telefone = st.text_input("Telefone")
                email = st.text_input("E-mail")
                endereco = st.text_input("Endereço")
                if st.form_submit_button("Cadastrar Fornecedor", type="primary"):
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
                        st.success("Fornecedor cadastrado com sucesso!")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_edit:
        with st.expander("✏️ Editar / Inativar Fornecedor"):
            todos = cadastro_repo.list_fornecedores(somente_ativos=False)
            if not todos:
                st.caption("Nenhum fornecedor para editar.")
            else:
                opcoes = {f"#{f['id']} - {f['razao_social']}": f for f in todos}
                sel = st.selectbox("Selecione o fornecedor", list(opcoes.keys()), key="sel_edit_forn")
                atual = opcoes[sel]
                with st.form("form_edit_fornecedor"):
                    razao = st.text_input("Razão Social *", value=atual["razao_social"])
                    fantasia = st.text_input("Nome Fantasia", value=atual["nome_fantasia"] or "")
                    cnpj = st.text_input("CNPJ", value=atual["cnpj"] or "")
                    telefone = st.text_input("Telefone", value=atual["telefone"] or "")
                    email = st.text_input("E-mail", value=atual["email"] or "")
                    endereco = st.text_input("Endereço", value=atual["endereco"] or "")
                    ativo = st.checkbox("Cadastro ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Fornecedor", type="primary"):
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
                            st.success("Fornecedor atualizado com sucesso!")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_pecas(usuario_id: int) -> None:
    st.subheader("Catálogo de Peças e Acessórios")
    st.caption(
        "Regra de integridade: novas peças iniciam com estoque 0. Entradas de saldo ocorrem via "
        "**Compras** ou **Inventário** (no módulo Estoque)."
    )
    categorias = cadastro_repo.list_categorias_item(tipo="PECA")

    c_busca, c_ativos = st.columns([3, 1])
    busca = c_busca.text_input("Buscar peça (SKU, nome, marca ou localização)", key="peca_busca")
    somente_ativos = c_ativos.checkbox("Somente ativas", value=True, key="peca_ativos")

    pecas = cadastro_repo.list_pecas(somente_ativos=somente_ativos, busca=busca)
    if pecas:
        df = pd.DataFrame(pecas)[
            [
                "id",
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
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhuma peça cadastrada.")

    col_novo, col_edit = st.columns(2)
    cat_map = {c["nome"]: c["id"] for c in categorias}
    with col_novo:
        with st.expander("➕ Nova Peça", expanded=not bool(pecas)):
            with st.form("form_nova_peca", clear_on_submit=True):
                c1, c2 = st.columns(2)
                sku = c1.text_input("SKU * (ex.: FRE-001)")
                unidade = c2.selectbox("Unidade", ["UN", "KIT", "PAR", "LT", "CX"])
                nome = st.text_input("Nome da Peça *")
                cat_label = st.selectbox("Categoria *", list(cat_map.keys()))
                c3, c4 = st.columns(2)
                marca = c3.text_input("Marca")
                localizacao = c4.text_input("Localização no Estoque", value="PRAT-A1")
                c5, c6, c7 = st.columns(3)
                custo_inicial = c5.number_input("Custo Ref. (R$)", min_value=0.0, value=0.0, step=1.0)
                preco_venda = c6.number_input("Preço Venda (R$) *", min_value=0.0, value=0.0, step=1.0)
                estoque_minimo = c7.number_input("Estoque Mínimo", min_value=0, value=5, step=1)
                if st.form_submit_button("Cadastrar Peça", type="primary"):
                    try:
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
                            custo_medio_inicial=float(custo_inicial),
                        )
                        st.success("Peça cadastrada com sucesso!")
                        if alerta:
                            st.warning(alerta)
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_edit:
        with st.expander("✏️ Editar / Inativar Peça"):
            todas = cadastro_repo.list_pecas(somente_ativos=False)
            if not todas:
                st.caption("Nenhuma peça para editar.")
            else:
                opcoes = {f"{p['sku']} - {p['nome']}": p for p in todas}
                sel = st.selectbox("Selecione a peça", list(opcoes.keys()), key="sel_edit_peca")
                atual = opcoes[sel]
                cat_ids = [c["id"] for c in categorias]
                cat_nomes = [c["nome"] for c in categorias]
                idx_cat = cat_ids.index(atual["categoria_id"]) if atual["categoria_id"] in cat_ids else 0
                unidades = ["UN", "KIT", "PAR", "LT", "CX"]
                idx_un = unidades.index(atual["unidade"]) if atual["unidade"] in unidades else 0

                with st.form("form_edit_peca"):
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
                        f"Saldo atual: **{atual['estoque_atual']}** | Custo médio: **{fmt_moeda(atual['custo_medio'])}** "
                        "(alterados apenas por Compras, Vendas, OS ou Inventário)."
                    )
                    ativo = st.checkbox("Cadastro ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Peça", type="primary"):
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
                            st.success("Peça atualizada com sucesso!")
                            if alerta:
                                st.warning(alerta)
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_servicos(usuario_id: int) -> None:
    st.subheader("Catálogo de Serviços (Mão de Obra)")
    categorias = cadastro_repo.list_categorias_item(tipo="SERVICO")
    servicos = cadastro_repo.list_servicos(somente_ativos=False)

    if servicos:
        df = pd.DataFrame(servicos)[
            ["id", "nome", "categoria_nome", "preco_padrao", "tempo_estimado_min", "ativo"]
        ].copy()
        df["preco_padrao"] = df["preco_padrao"].apply(fmt_moeda)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum serviço cadastrado.")

    col_novo, col_edit = st.columns(2)
    cat_map = {c["nome"]: c["id"] for c in categorias}
    with col_novo:
        with st.expander("➕ Novo Serviço", expanded=not bool(servicos)):
            with st.form("form_novo_servico", clear_on_submit=True):
                nome = st.text_input("Nome do Serviço * (ex.: Revisão Geral 160cc)")
                cat_label = st.selectbox("Categoria *", list(cat_map.keys()))
                c1, c2 = st.columns(2)
                preco = c1.number_input("Preço Padrão (R$) *", min_value=0.0, value=80.0, step=5.0)
                tempo = c2.number_input("Tempo Estimado (min) *", min_value=5, value=60, step=15)
                desc = st.text_area("Descrição técnica", height=70)
                if st.form_submit_button("Cadastrar Serviço", type="primary"):
                    try:
                        cadastro_service.salvar_servico(
                            usuario_id=usuario_id,
                            nome=nome,
                            categoria_id=cat_map[cat_label],
                            preco_padrao=float(preco),
                            tempo_estimado_min=int(tempo),
                            descricao=desc,
                        )
                        st.success("Serviço cadastrado com sucesso!")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_edit:
        with st.expander("✏️ Editar / Inativar Serviço"):
            if not servicos:
                st.caption("Nenhum serviço para editar.")
            else:
                opcoes = {f"#{s['id']} - {s['nome']}": s for s in servicos}
                sel = st.selectbox("Selecione o serviço", list(opcoes.keys()), key="sel_edit_serv")
                atual = opcoes[sel]
                cat_ids = [c["id"] for c in categorias]
                cat_nomes = [c["nome"] for c in categorias]
                idx_cat = cat_ids.index(atual["categoria_id"]) if atual["categoria_id"] in cat_ids else 0
                with st.form("form_edit_servico"):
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
                    desc = st.text_area("Descrição", value=atual["descricao"] or "", height=70)
                    ativo = st.checkbox("Cadastro ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Serviço", type="primary"):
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
                            st.success("Serviço atualizado com sucesso!")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_mecanicos(usuario_id: int) -> None:
    st.subheader("Equipe de Mecânicos")
    mecanicos = cadastro_repo.list_mecanicos(somente_ativos=False)
    if mecanicos:
        df = pd.DataFrame(mecanicos)[
            ["id", "nome", "telefone", "especialidade", "comissao_pct", "ativo"]
        ]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum mecânico cadastrado.")

    col_novo, col_edit = st.columns(2)
    with col_novo:
        with st.expander("➕ Novo Mecânico", expanded=not bool(mecanicos)):
            with st.form("form_novo_mecanico", clear_on_submit=True):
                nome = st.text_input("Nome completo *")
                telefone = st.text_input("Telefone")
                especialidade = st.text_input("Especialidade (ex.: Motor, Elétrica, Geral)")
                comissao = st.number_input("Comissão (%)", min_value=0.0, max_value=100.0, value=10.0, step=1.0)
                if st.form_submit_button("Cadastrar Mecânico", type="primary"):
                    try:
                        cadastro_service.salvar_mecanico(
                            usuario_id=usuario_id,
                            nome=nome,
                            telefone=telefone,
                            especialidade=especialidade,
                            comissao_pct=float(comissao),
                        )
                        st.success("Mecânico cadastrado com sucesso!")
                        st.rerun()
                    except Exception as exc:
                        mostrar_erro(exc)

    with col_edit:
        with st.expander("✏️ Editar / Inativar Mecânico"):
            if not mecanicos:
                st.caption("Nenhum mecânico para editar.")
            else:
                opcoes = {f"#{m['id']} - {m['nome']}": m for m in mecanicos}
                sel = st.selectbox("Selecione o mecânico", list(opcoes.keys()), key="sel_edit_mec")
                atual = opcoes[sel]
                with st.form("form_edit_mecanico"):
                    nome = st.text_input("Nome *", value=atual["nome"])
                    telefone = st.text_input("Telefone", value=atual["telefone"] or "")
                    especialidade = st.text_input("Especialidade", value=atual["especialidade"] or "")
                    comissao = st.number_input(
                        "Comissão (%)", min_value=0.0, max_value=100.0, value=float(atual["comissao_pct"]), step=1.0
                    )
                    ativo = st.checkbox("Ativo", value=bool(atual["ativo"]))
                    if st.form_submit_button("Salvar Mecânico", type="primary"):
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
                            st.success("Mecânico atualizado com sucesso!")
                            st.rerun()
                        except Exception as exc:
                            mostrar_erro(exc)


def _tab_auxiliares(usuario_id: int) -> None:
    st.subheader("Contas Financeiras e Categorias")
    c1, c2 = st.columns(2)

    with c1:
        st.markdown("**Contas Financeiras**")
        contas = cadastro_repo.list_contas_financeiras(somente_ativos=False)
        if contas:
            df_c = pd.DataFrame(contas)[["id", "nome", "tipo", "saldo_inicial", "ativo"]].copy()
            df_c["saldo_inicial"] = df_c["saldo_inicial"].apply(fmt_moeda)
            st.dataframe(df_c, use_container_width=True, hide_index=True)
        with st.form("form_nova_conta_fin", clear_on_submit=True):
            nome = st.text_input("Nova Conta Financeira *")
            tipo = st.selectbox("Tipo", ["CAIXA", "BANCO"])
            saldo_ini = st.number_input("Saldo Inicial (R$)", value=0.0, step=50.0)
            if st.form_submit_button("Adicionar Conta"):
                try:
                    cadastro_service.criar_conta_financeira(usuario_id, nome, tipo, float(saldo_ini))
                    st.success("Conta financeira adicionada!")
                    st.rerun()
                except Exception as exc:
                    mostrar_erro(exc)

    with c2:
        st.markdown("**Categorias Financeiras**")
        cats_fin = cadastro_repo.list_categorias_financeiras(somente_ativos=False)
        if cats_fin:
            st.dataframe(
                pd.DataFrame(cats_fin)[["id", "nome", "tipo", "ativo"]],
                use_container_width=True,
                hide_index=True,
            )
        with st.form("form_nova_cat_fin", clear_on_submit=True):
            nome = st.text_input("Nova Categoria Financeira *")
            tipo = st.selectbox("Tipo", ["RECEITA", "DESPESA"])
            if st.form_submit_button("Adicionar Categoria Financeira"):
                try:
                    cadastro_service.criar_categoria_financeira(usuario_id, nome, tipo)
                    st.success("Categoria financeira adicionada!")
                    st.rerun()
                except Exception as exc:
                    mostrar_erro(exc)

    st.divider()
    st.markdown("**Categorias de Peças e Serviços**")
    cats_item = cadastro_repo.list_categorias_item(somente_ativos=False)
    if cats_item:
        st.dataframe(
            pd.DataFrame(cats_item)[["id", "nome", "tipo", "ativo"]],
            use_container_width=True,
            hide_index=True,
        )
    with st.form("form_nova_cat_item", clear_on_submit=True):
        ci1, ci2, ci3 = st.columns([3, 2, 1])
        nome_ci = ci1.text_input("Nova Categoria de Item *")
        tipo_ci = ci2.selectbox("Aplicação", ["PECA", "SERVICO"])
        if ci3.form_submit_button("Adicionar"):
            try:
                cadastro_service.criar_categoria_item(usuario_id, nome_ci, tipo_ci)
                st.success("Categoria de item adicionada!")
                st.rerun()
            except Exception as exc:
                mostrar_erro(exc)


def render() -> None:
    user = get_session_user()
    render_header(
        "📋 Cadastros Base",
        "Entidades centrais que alimentam todos os módulos operacionais, financeiros e analíticos da Oficina JM.",
    )

    tabs = st.tabs(
        [
            "Clientes",
            "Motos",
            "Fornecedores",
            "Peças",
            "Serviços",
            "Mecânicos",
            "Contas & Categorias",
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
