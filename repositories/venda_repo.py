"""Repositório do Módulo Vendas (Orçamentos, Balcão e Faturamento Unificado de OS)."""

from datetime import date
from typing import Any

from sqlalchemy.engine import Connection

from repositories.base import execute_non_query, execute_returning, fetch_all, fetch_one


def gerar_proximo_numero_venda(conn: Connection) -> str:
    row = fetch_one("SELECT COALESCE(MAX(id), 0) + 1 AS prox FROM vendas;", conn=conn)
    prox = int((row or {}).get("prox", 1))
    return f"VND-{date.today().year}-{prox:05d}"


def create_venda(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO vendas (
            numero_venda, cliente_id, tipo_origem, os_id, status, data_venda,
            forma_pagamento, parcelas, valor_bruto, desconto, justificativa_desconto,
            valor_liquido, observacao, usuario_id
        )
        VALUES (
            :numero_venda, :cliente_id, :tipo_origem, :os_id, :status, :data_venda,
            :forma_pagamento, :parcelas, :valor_bruto, :desconto, :justificativa_desconto,
            :valor_liquido, :observacao, :usuario_id
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def create_venda_item(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO venda_itens (
            venda_id, tipo_item, peca_id, servico_id, quantidade,
            preco_unitario_momento, custo_unitario_momento, subtotal
        )
        VALUES (
            :venda_id, :tipo_item, :peca_id, :servico_id, :quantidade,
            :preco_unitario_momento, :custo_unitario_momento, :subtotal
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def get_venda_for_update(venda_id: int, conn: Connection) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT v.*, c.nome AS cliente_nome, c.cpf_cnpj AS cliente_doc, c.telefone AS cliente_telefone,
               o.numero_os
        FROM vendas v
        JOIN clientes c ON c.id = v.cliente_id
        LEFT JOIN ordens_servico o ON o.id = v.os_id
        WHERE v.id = :id
        FOR UPDATE OF v;
        """,
        {"id": venda_id},
        conn=conn,
    )


def get_venda_detalhada(venda_id: int, conn: Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT v.*, c.nome AS cliente_nome, c.cpf_cnpj AS cliente_doc, c.telefone AS cliente_telefone,
               u.nome AS usuario_nome, o.numero_os
        FROM vendas v
        JOIN clientes c ON c.id = v.cliente_id
        JOIN usuarios u ON u.id = v.usuario_id
        LEFT JOIN ordens_servico o ON o.id = v.os_id
        WHERE v.id = :id;
        """,
        {"id": venda_id},
        conn=conn,
    )


def list_venda_itens(venda_id: int, conn: Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT
            vi.*,
            COALESCE(p.sku, 'SERV') AS codigo,
            COALESCE(p.nome, s.nome) AS item_nome
        FROM venda_itens vi
        LEFT JOIN pecas p ON p.id = vi.peca_id
        LEFT JOIN servicos s ON s.id = vi.servico_id
        WHERE vi.venda_id = :venda_id
        ORDER BY vi.tipo_item, vi.id;
        """,
        {"venda_id": venda_id},
        conn=conn,
    )


def atualizar_status_venda(
    venda_id: int,
    status: str,
    conn: Connection,
    data_venda: date | None = None,
    forma_pagamento: str | None = None,
    parcelas: int | None = None,
) -> None:
    sets = ["status = :status"]
    params: dict[str, Any] = {"id": venda_id, "status": status}
    if data_venda is not None:
        sets.append("data_venda = :data_venda")
        params["data_venda"] = data_venda
    if forma_pagamento is not None:
        sets.append("forma_pagamento = :forma_pagamento")
        params["forma_pagamento"] = forma_pagamento
    if parcelas is not None:
        sets.append("parcelas = :parcelas")
        params["parcelas"] = parcelas

    execute_non_query(
        f"UPDATE vendas SET {', '.join(sets)} WHERE id = :id;",
        params,
        conn=conn,
    )


def list_vendas(
    status: str = "TODOS",
    tipo_origem: str = "TODOS",
    data_inicio: date | None = None,
    data_fim: date | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    if status and status != "TODOS":
        conds.append("v.status = :status")
        params["status"] = status
    if tipo_origem and tipo_origem != "TODOS":
        conds.append("v.tipo_origem = :tipo_origem")
        params["tipo_origem"] = tipo_origem
    if data_inicio is not None:
        conds.append("v.data_venda >= :data_inicio")
        params["data_inicio"] = data_inicio
    if data_fim is not None:
        conds.append("v.data_venda <= :data_fim")
        params["data_fim"] = data_fim
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"""
        SELECT
            v.*,
            c.nome AS cliente_nome,
            u.nome AS usuario_nome,
            o.numero_os,
            (SELECT COUNT(*) FROM venda_itens vi WHERE vi.venda_id = v.id) AS qtd_itens
        FROM vendas v
        JOIN clientes c ON c.id = v.cliente_id
        JOIN usuarios u ON u.id = v.usuario_id
        LEFT JOIN ordens_servico o ON o.id = v.os_id
        {where}
        ORDER BY v.data_venda DESC, v.id DESC;
        """,
        params,
        conn=conn,
    )
