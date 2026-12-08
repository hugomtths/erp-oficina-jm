"""Repositório do módulo de Estoque (posições, movimentações append-only e inventários)."""

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.engine import Connection

from repositories.base import execute_returning, fetch_all, fetch_one


def lock_peca_for_update(peca_id: int, conn: Connection) -> dict[str, Any] | None:
    """Bloqueia a linha da peça na transação atual para evitar race condition no saldo."""
    return fetch_one(
        """
        SELECT id, sku, nome, estoque_atual, estoque_minimo, custo_medio, preco_venda, ativo
        FROM pecas
        WHERE id = :id
        FOR UPDATE;
        """,
        {"id": peca_id},
        conn=conn,
    )


def update_saldo_e_custo_peca(
    peca_id: int,
    novo_estoque: int,
    novo_custo_medio: Decimal,
    conn: Connection,
) -> None:
    execute_returning(
        """
        UPDATE pecas
        SET estoque_atual = :estoque_atual,
            custo_medio = :custo_medio
        WHERE id = :id
        RETURNING id;
        """,
        {
            "id": peca_id,
            "estoque_atual": novo_estoque,
            "custo_medio": novo_custo_medio,
        },
        conn=conn,
    )


def insert_movimentacao(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO movimentacoes_estoque (
            peca_id, tipo, direcao, quantidade, saldo_anterior, saldo_posterior,
            custo_unitario_momento, origem_tipo, origem_id, motivo, data_movimento, usuario_id
        )
        VALUES (
            :peca_id, :tipo, :direcao, :quantidade, :saldo_anterior, :saldo_posterior,
            :custo_unitario_momento, :origem_tipo, :origem_id, :motivo, :data_movimento, :usuario_id
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def list_posicao_estoque(
    categoria_id: int | None = None,
    status_alerta: str = "TODOS",
    busca: str = "",
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = ["p.ativo = TRUE"]
    params: dict[str, Any] = {}
    if categoria_id is not None:
        conds.append("p.categoria_id = :categoria_id")
        params["categoria_id"] = categoria_id
    if status_alerta == "CRITICO":
        conds.append("p.estoque_atual = 0")
    elif status_alerta == "ATENCAO":
        conds.append("p.estoque_atual > 0 AND p.estoque_atual <= p.estoque_minimo")
    elif status_alerta == "OK":
        conds.append("p.estoque_atual > p.estoque_minimo")
    if busca.strip():
        conds.append(
            "(p.sku ILIKE :busca OR p.nome ILIKE :busca OR p.localizacao_estoque ILIKE :busca)"
        )
        params["busca"] = f"%{busca.strip()}%"

    where = "WHERE " + " AND ".join(conds)
    return fetch_all(
        f"""
        SELECT
            p.id,
            p.sku,
            p.nome,
            c.nome AS categoria_nome,
            p.localizacao_estoque,
            p.unidade,
            p.estoque_atual,
            p.estoque_minimo,
            p.custo_medio,
            p.preco_venda,
            ROUND(p.estoque_atual * p.custo_medio, 2) AS valor_imobilizado,
            CASE
                WHEN p.preco_venda > 0 THEN ROUND(((p.preco_venda - p.custo_medio) / p.preco_venda) * 100, 1)
                ELSE 0.0
            END AS margem_pct,
            CASE
                WHEN p.estoque_atual = 0 THEN 'CRITICO'
                WHEN p.estoque_atual <= p.estoque_minimo THEN 'ATENCAO'
                ELSE 'OK'
            END AS status_estoque
        FROM pecas p
        JOIN categorias_item c ON c.id = p.categoria_id
        {where}
        ORDER BY
            CASE
                WHEN p.estoque_atual = 0 THEN 1
                WHEN p.estoque_atual <= p.estoque_minimo THEN 2
                ELSE 3
            END,
            p.nome;
        """,
        params,
        conn=conn,
    )


def list_movimentacoes(
    peca_id: int | None = None,
    tipo: str = "TODOS",
    data_inicio: date | None = None,
    data_fim: date | None = None,
    limit: int | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    if peca_id is not None:
        conds.append("m.peca_id = :peca_id")
        params["peca_id"] = peca_id
    if tipo and tipo != "TODOS":
        conds.append("m.tipo = :tipo")
        params["tipo"] = tipo
    if data_inicio is not None:
        conds.append("m.data_movimento >= :data_inicio")
        params["data_inicio"] = data_inicio
    if data_fim is not None:
        conds.append("m.data_movimento <= :data_fim")
        params["data_fim"] = data_fim

    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    limit_clause = ""
    if limit is not None:
        limit_clause = "LIMIT :limit"
        params["limit"] = limit
    return fetch_all(
        f"""
        SELECT
            m.id,
            m.data_movimento,
            m.created_at,
            p.sku,
            p.nome AS peca_nome,
            m.tipo,
            m.direcao,
            m.quantidade,
            m.saldo_anterior,
            m.saldo_posterior,
            m.custo_unitario_momento,
            m.origem_tipo,
            m.origem_id,
            m.motivo,
            u.nome AS usuario_nome
        FROM movimentacoes_estoque m
        JOIN pecas p ON p.id = m.peca_id
        JOIN usuarios u ON u.id = m.usuario_id
        {where}
        ORDER BY m.data_movimento DESC, m.id DESC
        {limit_clause};
        """,
        params,
        conn=conn,
    )


def create_inventario(
    data_inventario: date,
    observacao: str,
    usuario_id: int,
    conn: Connection,
) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO inventarios (data_inventario, observacao, status, usuario_id)
        VALUES (:data_inventario, :observacao, 'CONCLUIDO', :usuario_id)
        RETURNING *;
        """,
        {
            "data_inventario": data_inventario,
            "observacao": observacao,
            "usuario_id": usuario_id,
        },
        conn=conn,
    )
    assert row is not None
    return row


def create_inventario_item(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO inventario_itens (
            inventario_id, peca_id, saldo_sistema, saldo_contado, diferenca, movimentacao_id
        )
        VALUES (
            :inventario_id, :peca_id, :saldo_sistema, :saldo_contado, :diferenca, :movimentacao_id
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def list_inventarios(limit: int | None = None, conn: Connection | None = None) -> list[dict[str, Any]]:
    params: dict[str, Any] = {}
    limit_clause = ""
    if limit is not None:
        limit_clause = "LIMIT :limit"
        params["limit"] = limit
    return fetch_all(
        f"""
        SELECT
            i.id,
            i.data_inventario,
            i.created_at,
            i.observacao,
            u.nome AS usuario_nome,
            COUNT(ii.id) AS total_itens,
            SUM(CASE WHEN ii.diferenca <> 0 THEN 1 ELSE 0 END) AS itens_com_divergencia
        FROM inventarios i
        JOIN usuarios u ON u.id = i.usuario_id
        LEFT JOIN inventario_itens ii ON ii.inventario_id = i.id
        GROUP BY i.id, u.nome
        ORDER BY i.data_inventario DESC, i.id DESC
        {limit_clause};
        """,
        params,
        conn=conn,
    )
