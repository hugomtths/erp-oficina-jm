"""Repositório do Módulo Compras (pedidos, itens e recebimento)."""

from datetime import date
from typing import Any

from sqlalchemy.engine import Connection

from repositories.base import execute_non_query, execute_returning, fetch_all, fetch_one


def create_compra(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO compras (
            fornecedor_id, numero_nf, data_compra, status, forma_pagamento,
            parcelas, valor_total, observacao, usuario_id
        )
        VALUES (
            :fornecedor_id, :numero_nf, :data_compra, 'PEDIDO', :forma_pagamento,
            :parcelas, :valor_total, :observacao, :usuario_id
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def create_compra_item(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO compra_itens (compra_id, peca_id, quantidade, custo_unitario, subtotal)
        VALUES (:compra_id, :peca_id, :quantidade, :custo_unitario, :subtotal)
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def get_compra_for_update(compra_id: int, conn: Connection) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT c.*, f.razao_social AS fornecedor_nome
        FROM compras c
        JOIN fornecedores f ON f.id = c.fornecedor_id
        WHERE c.id = :id
        FOR UPDATE OF c;
        """,
        {"id": compra_id},
        conn=conn,
    )


def list_compra_itens(compra_id: int, conn: Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT ci.*, p.sku, p.nome AS peca_nome, p.unidade
        FROM compra_itens ci
        JOIN pecas p ON p.id = ci.peca_id
        WHERE ci.compra_id = :compra_id
        ORDER BY ci.id;
        """,
        {"compra_id": compra_id},
        conn=conn,
    )


def marcar_compra_recebida(compra_id: int, data_recebimento: date, conn: Connection) -> None:
    execute_non_query(
        """
        UPDATE compras
        SET status = 'RECEBIDA',
            data_recebimento = :data_recebimento
        WHERE id = :id;
        """,
        {"id": compra_id, "data_recebimento": data_recebimento},
        conn=conn,
    )


def cancelar_compra(compra_id: int, conn: Connection) -> None:
    execute_non_query(
        "UPDATE compras SET status = 'CANCELADA' WHERE id = :id;",
        {"id": compra_id},
        conn=conn,
    )


def list_compras(
    status: str = "TODOS",
    fornecedor_id: int | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    if status and status != "TODOS":
        conds.append("c.status = :status")
        params["status"] = status
    if fornecedor_id is not None:
        conds.append("c.fornecedor_id = :fornecedor_id")
        params["fornecedor_id"] = fornecedor_id
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"""
        SELECT
            c.*,
            f.razao_social AS fornecedor_nome,
            u.nome AS usuario_nome,
            (SELECT COUNT(*) FROM compra_itens ci WHERE ci.compra_id = c.id) AS qtd_itens
        FROM compras c
        JOIN fornecedores f ON f.id = c.fornecedor_id
        JOIN usuarios u ON u.id = c.usuario_id
        {where}
        ORDER BY c.data_compra DESC, c.id DESC;
        """,
        params,
        conn=conn,
    )
