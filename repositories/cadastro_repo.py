"""Repositório CRUD das entidades cadastrais base da Oficina JM."""

from typing import Any

from sqlalchemy.engine import Connection

from repositories.base import execute_returning, fetch_all, fetch_one


# ------------------------------------------------------------------------------
# CLIENTES
# ------------------------------------------------------------------------------


def _status_condition(col: str, somente_ativos: bool, filtro_status: str | None) -> str | None:
    if filtro_status == "ATIVOS":
        return f"{col} = TRUE"
    if filtro_status == "INATIVOS":
        return f"{col} = FALSE"
    if filtro_status == "TODOS":
        return None
    return f"{col} = TRUE" if somente_ativos else None


def list_clientes(
    somente_ativos: bool = True,
    busca: str = "",
    filtro_status: str | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    st_cond = _status_condition("ativo", somente_ativos, filtro_status)
    if st_cond:
        conds.append(st_cond)
    if busca.strip():
        conds.append("(nome ILIKE :busca OR cpf_cnpj ILIKE :busca OR telefone ILIKE :busca)")
        params["busca"] = f"%{busca.strip()}%"
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"SELECT * FROM clientes {where} ORDER BY nome;",
        params,
        conn=conn,
    )


def create_cliente(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO clientes (nome, cpf_cnpj, telefone, email, endereco, observacoes)
        VALUES (:nome, :cpf_cnpj, :telefone, :email, :endereco, :observacoes)
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def update_cliente(cliente_id: int, data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    params = {**data, "id": cliente_id}
    row = execute_returning(
        """
        UPDATE clientes
        SET nome = :nome,
            cpf_cnpj = :cpf_cnpj,
            telefone = :telefone,
            email = :email,
            endereco = :endereco,
            observacoes = :observacoes,
            ativo = :ativo
        WHERE id = :id
        RETURNING *;
        """,
        params,
        conn=conn,
    )
    assert row is not None
    return row


# ------------------------------------------------------------------------------
# MOTOS
# ------------------------------------------------------------------------------


def list_motos(
    somente_ativos: bool = True,
    cliente_id: int | None = None,
    busca: str = "",
    filtro_status: str | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    st_cond = _status_condition("m.ativo", somente_ativos, filtro_status)
    if st_cond:
        conds.append(st_cond)
    if cliente_id is not None:
        conds.append("m.cliente_id = :cliente_id")
        params["cliente_id"] = cliente_id
    if busca.strip():
        conds.append(
            "(m.placa ILIKE :busca OR m.modelo ILIKE :busca OR m.marca ILIKE :busca OR c.nome ILIKE :busca)"
        )
        params["busca"] = f"%{busca.strip()}%"
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"""
        SELECT m.*, c.nome AS cliente_nome
        FROM motos m
        JOIN clientes c ON c.id = m.cliente_id
        {where}
        ORDER BY c.nome, m.placa;
        """,
        params,
        conn=conn,
    )


def create_moto(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO motos (cliente_id, placa, marca, modelo, ano, cilindrada, cor, km_atual)
        VALUES (:cliente_id, :placa, :marca, :modelo, :ano, :cilindrada, :cor, :km_atual)
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def update_moto(moto_id: int, data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    params = {**data, "id": moto_id}
    row = execute_returning(
        """
        UPDATE motos
        SET cliente_id = :cliente_id,
            placa = :placa,
            marca = :marca,
            modelo = :modelo,
            ano = :ano,
            cilindrada = :cilindrada,
            cor = :cor,
            km_atual = :km_atual,
            ativo = :ativo
        WHERE id = :id
        RETURNING *;
        """,
        params,
        conn=conn,
    )
    assert row is not None
    return row


# ------------------------------------------------------------------------------
# FORNECEDORES
# ------------------------------------------------------------------------------


def list_fornecedores(
    somente_ativos: bool = True,
    busca: str = "",
    filtro_status: str | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    st_cond = _status_condition("ativo", somente_ativos, filtro_status)
    if st_cond:
        conds.append(st_cond)
    if busca.strip():
        conds.append(
            "(razao_social ILIKE :busca OR nome_fantasia ILIKE :busca OR cnpj ILIKE :busca)"
        )
        params["busca"] = f"%{busca.strip()}%"
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"SELECT * FROM fornecedores {where} ORDER BY razao_social;",
        params,
        conn=conn,
    )


def create_fornecedor(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO fornecedores (razao_social, nome_fantasia, cnpj, telefone, email, endereco)
        VALUES (:razao_social, :nome_fantasia, :cnpj, :telefone, :email, :endereco)
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def update_fornecedor(
    fornecedor_id: int, data: dict[str, Any], conn: Connection
) -> dict[str, Any]:
    params = {**data, "id": fornecedor_id}
    row = execute_returning(
        """
        UPDATE fornecedores
        SET razao_social = :razao_social,
            nome_fantasia = :nome_fantasia,
            cnpj = :cnpj,
            telefone = :telefone,
            email = :email,
            endereco = :endereco,
            ativo = :ativo
        WHERE id = :id
        RETURNING *;
        """,
        params,
        conn=conn,
    )
    assert row is not None
    return row


# ------------------------------------------------------------------------------
# CATEGORIAS DE ITENS, PEÇAS E SERVIÇOS
# ------------------------------------------------------------------------------


def list_categorias_item(
    tipo: str | None = None,
    somente_ativos: bool = True,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    if tipo:
        conds.append("tipo = :tipo")
        params["tipo"] = tipo
    if somente_ativos:
        conds.append("ativo = TRUE")
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"SELECT * FROM categorias_item {where} ORDER BY tipo, nome;",
        params,
        conn=conn,
    )


def create_categoria_item(nome: str, tipo: str, conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO categorias_item (nome, tipo)
        VALUES (:nome, :tipo)
        RETURNING *;
        """,
        {"nome": nome, "tipo": tipo},
        conn=conn,
    )
    assert row is not None
    return row


def list_pecas(
    somente_ativos: bool = True,
    categoria_id: int | None = None,
    busca: str = "",
    filtro_status: str | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    st_cond = _status_condition("p.ativo", somente_ativos, filtro_status)
    if st_cond:
        conds.append(st_cond)
    if categoria_id is not None:
        conds.append("p.categoria_id = :categoria_id")
        params["categoria_id"] = categoria_id
    if busca.strip():
        conds.append(
            "(p.sku ILIKE :busca OR p.nome ILIKE :busca OR p.marca ILIKE :busca OR p.localizacao_estoque ILIKE :busca)"
        )
        params["busca"] = f"%{busca.strip()}%"
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"""
        SELECT p.*, c.nome AS categoria_nome
        FROM pecas p
        JOIN categorias_item c ON c.id = p.categoria_id
        {where}
        ORDER BY p.nome;
        """,
        params,
        conn=conn,
    )


def get_peca_by_id(peca_id: int, conn: Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT p.*, c.nome AS categoria_nome
        FROM pecas p
        JOIN categorias_item c ON c.id = p.categoria_id
        WHERE p.id = :id;
        """,
        {"id": peca_id},
        conn=conn,
    )


def create_peca(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO pecas (
            sku, nome, categoria_id, marca, localizacao_estoque,
            unidade, custo_medio, preco_venda, estoque_atual, estoque_minimo
        )
        VALUES (
            :sku, :nome, :categoria_id, :marca, :localizacao_estoque,
            :unidade, :custo_medio, :preco_venda, 0, :estoque_minimo
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def update_peca(peca_id: int, data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    """Atualiza dados cadastrais da peça sem sobrescrever estoque_atual diretamente."""
    params = {**data, "id": peca_id}
    row = execute_returning(
        """
        UPDATE pecas
        SET sku = :sku,
            nome = :nome,
            categoria_id = :categoria_id,
            marca = :marca,
            localizacao_estoque = :localizacao_estoque,
            unidade = :unidade,
            preco_venda = :preco_venda,
            estoque_minimo = :estoque_minimo,
            ativo = :ativo
        WHERE id = :id
        RETURNING *;
        """,
        params,
        conn=conn,
    )
    assert row is not None
    return row


def list_servicos(
    somente_ativos: bool = True,
    busca: str = "",
    filtro_status: str | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    st_cond = _status_condition("s.ativo", somente_ativos, filtro_status)
    if st_cond:
        conds.append(st_cond)
    if busca.strip():
        conds.append("(s.nome ILIKE :busca OR s.descricao ILIKE :busca)")
        params["busca"] = f"%{busca.strip()}%"
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"""
        SELECT s.*, c.nome AS categoria_nome
        FROM servicos s
        JOIN categorias_item c ON c.id = s.categoria_id
        {where}
        ORDER BY s.nome;
        """,
        params,
        conn=conn,
    )


def create_servico(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO servicos (nome, categoria_id, descricao, preco_padrao, tempo_estimado_min)
        VALUES (:nome, :categoria_id, :descricao, :preco_padrao, :tempo_estimado_min)
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def update_servico(servico_id: int, data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    params = {**data, "id": servico_id}
    row = execute_returning(
        """
        UPDATE servicos
        SET nome = :nome,
            categoria_id = :categoria_id,
            descricao = :descricao,
            preco_padrao = :preco_padrao,
            tempo_estimado_min = :tempo_estimado_min,
            ativo = :ativo
        WHERE id = :id
        RETURNING *;
        """,
        params,
        conn=conn,
    )
    assert row is not None
    return row


# ------------------------------------------------------------------------------
# MECÂNICOS, CONTAS FINANCEIRAS E CATEGORIAS FINANCEIRAS
# ------------------------------------------------------------------------------


def list_mecanicos(
    somente_ativos: bool = True,
    filtro_status: str | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    st_cond = _status_condition("ativo", somente_ativos, filtro_status)
    where = f"WHERE {st_cond}" if st_cond else ""
    return fetch_all(
        f"SELECT * FROM mecanicos {where} ORDER BY nome;",
        conn=conn,
    )


def create_mecanico(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO mecanicos (nome, telefone, especialidade, comissao_pct)
        VALUES (:nome, :telefone, :especialidade, :comissao_pct)
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def update_mecanico(mecanico_id: int, data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    params = {**data, "id": mecanico_id}
    row = execute_returning(
        """
        UPDATE mecanicos
        SET nome = :nome,
            telefone = :telefone,
            especialidade = :especialidade,
            comissao_pct = :comissao_pct,
            ativo = :ativo
        WHERE id = :id
        RETURNING *;
        """,
        params,
        conn=conn,
    )
    assert row is not None
    return row


def list_contas_financeiras(
    somente_ativos: bool = True,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    where = "WHERE ativo = TRUE" if somente_ativos else ""
    return fetch_all(
        f"SELECT * FROM contas_financeiras {where} ORDER BY tipo, nome;",
        conn=conn,
    )


def create_conta_financeira(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO contas_financeiras (nome, tipo, saldo_inicial)
        VALUES (:nome, :tipo, :saldo_inicial)
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def list_categorias_financeiras(
    tipo: str | None = None,
    somente_ativos: bool = True,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    if tipo:
        conds.append("tipo = :tipo")
        params["tipo"] = tipo
    if somente_ativos:
        conds.append("ativo = TRUE")
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"SELECT * FROM categorias_financeiras {where} ORDER BY tipo, nome;",
        params,
        conn=conn,
    )


def create_categoria_financeira(nome: str, tipo: str, conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO categorias_financeiras (nome, tipo)
        VALUES (:nome, :tipo)
        RETURNING *;
        """,
        {"nome": nome, "tipo": tipo},
        conn=conn,
    )
    assert row is not None
    return row


def get_resumo_cadastros(conn: Connection | None = None) -> dict[str, int]:
    """Contadores rápidos para o painel inicial do ERP."""
    row = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM clientes WHERE ativo = TRUE) AS clientes,
            (SELECT COUNT(*) FROM motos WHERE ativo = TRUE) AS motos,
            (SELECT COUNT(*) FROM fornecedores WHERE ativo = TRUE) AS fornecedores,
            (SELECT COUNT(*) FROM pecas WHERE ativo = TRUE) AS pecas,
            (SELECT COUNT(*) FROM servicos WHERE ativo = TRUE) AS servicos,
            (SELECT COUNT(*) FROM mecanicos WHERE ativo = TRUE) AS mecanicos,
            (SELECT COUNT(*) FROM pecas WHERE ativo = TRUE AND estoque_atual = 0) AS pecas_zeradas,
            (SELECT COUNT(*) FROM pecas WHERE ativo = TRUE AND estoque_atual > 0 AND estoque_atual <= estoque_minimo) AS pecas_atencao;
        """,
        conn=conn,
    )
    return {k: int(v or 0) for k, v in (row or {}).items()}
