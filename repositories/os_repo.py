"""Repositório do Módulo Operacional (Ordens de Serviço de Motos)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.engine import Connection

from repositories.base import execute_non_query, execute_returning, fetch_all, fetch_one


def gerar_proximo_numero_os(conn: Connection) -> str:
    row = fetch_one("SELECT COALESCE(MAX(id), 0) + 1 AS prox FROM ordens_servico;", conn=conn)
    prox = int((row or {}).get("prox", 1))
    return f"OS-{date.today().year}-{prox:05d}"


def create_os(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO ordens_servico (
            numero_os, cliente_id, moto_id, mecanico_id, status, data_abertura,
            km_entrada, problema_relatado, diagnostico, eh_garantia,
            os_origem_garantia_id, usuario_id
        )
        VALUES (
            :numero_os, :cliente_id, :moto_id, :mecanico_id, 'ABERTA', :data_abertura,
            :km_entrada, :problema_relatado, :diagnostico, :eh_garantia,
            :os_origem_garantia_id, :usuario_id
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def insert_historico_status(
    os_id: int,
    status_anterior: str | None,
    status_novo: str,
    observacao: str | None,
    usuario_id: int,
    data_evento: datetime | None,
    conn: Connection,
) -> None:
    execute_returning(
        """
        INSERT INTO os_historico_status (
            os_id, status_anterior, status_novo, observacao, data_evento, usuario_id
        )
        VALUES (
            :os_id, :status_anterior, :status_novo, :observacao, COALESCE(:data_evento, NOW()), :usuario_id
        )
        RETURNING id;
        """,
        {
            "os_id": os_id,
            "status_anterior": status_anterior,
            "status_novo": status_novo,
            "observacao": observacao,
            "data_evento": data_evento,
            "usuario_id": usuario_id,
        },
        conn=conn,
    )


def get_os_for_update(os_id: int, conn: Connection) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT o.*, c.nome AS cliente_nome, c.telefone AS cliente_telefone,
               m.placa, m.marca, m.modelo, m.ano,
               mec.nome AS mecanico_nome
        FROM ordens_servico o
        JOIN clientes c ON c.id = o.cliente_id
        JOIN motos m ON m.id = o.moto_id
        LEFT JOIN mecanicos mec ON mec.id = o.mecanico_id
        WHERE o.id = :id
        FOR UPDATE OF o;
        """,
        {"id": os_id},
        conn=conn,
    )


def get_os_detalhada(os_id: int, conn: Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT o.*, c.nome AS cliente_nome, c.cpf_cnpj AS cliente_doc, c.telefone AS cliente_telefone,
               m.placa, m.marca, m.modelo, m.ano, m.cilindrada,
               mec.nome AS mecanico_nome,
               u.nome AS usuario_nome,
               orig.numero_os AS os_origem_numero,
               v.numero_venda
        FROM ordens_servico o
        JOIN clientes c ON c.id = o.cliente_id
        JOIN motos m ON m.id = o.moto_id
        LEFT JOIN mecanicos mec ON mec.id = o.mecanico_id
        JOIN usuarios u ON u.id = o.usuario_id
        LEFT JOIN ordens_servico orig ON orig.id = o.os_origem_garantia_id
        LEFT JOIN vendas v ON v.os_id = o.id
        WHERE o.id = :id;
        """,
        {"id": os_id},
        conn=conn,
    )


def list_ordens_servico(
    status: str = "TODOS",
    mecanico_id: int | None = None,
    busca: str = "",
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    if status and status != "TODOS":
        conds.append("o.status = :status")
        params["status"] = status
    if mecanico_id is not None:
        conds.append("o.mecanico_id = :mecanico_id")
        params["mecanico_id"] = mecanico_id
    if busca.strip():
        conds.append(
            "(o.numero_os ILIKE :busca OR c.nome ILIKE :busca OR m.placa ILIKE :busca OR m.modelo ILIKE :busca)"
        )
        params["busca"] = f"%{busca.strip()}%"

    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"""
        SELECT
            o.*,
            c.nome AS cliente_nome,
            m.placa,
            m.marca || ' ' || m.modelo AS moto_desc,
            COALESCE(mec.nome, 'Não atribuído') AS mecanico_nome
        FROM ordens_servico o
        JOIN clientes c ON c.id = o.cliente_id
        JOIN motos m ON m.id = o.moto_id
        LEFT JOIN mecanicos mec ON mec.id = o.mecanico_id
        {where}
        ORDER BY o.data_abertura DESC, o.id DESC;
        """,
        params,
        conn=conn,
    )


def update_os_cabecalho(
    os_id: int,
    mecanico_id: int | None,
    diagnostico: str | None,
    desconto: Decimal,
    justificativa_desconto: str | None,
    conn: Connection,
) -> None:
    execute_non_query(
        """
        UPDATE ordens_servico
        SET mecanico_id = :mecanico_id,
            diagnostico = :diagnostico,
            desconto = :desconto,
            justificativa_desconto = :justificativa_desconto
        WHERE id = :id;
        """,
        {
            "id": os_id,
            "mecanico_id": mecanico_id,
            "diagnostico": diagnostico,
            "desconto": desconto,
            "justificativa_desconto": justificativa_desconto,
        },
        conn=conn,
    )


def add_os_servico(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO os_servicos (os_id, servico_id, quantidade, valor_unitario_momento, subtotal)
        VALUES (:os_id, :servico_id, :quantidade, :valor_unitario_momento, :subtotal)
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def delete_os_servico(item_id: int, os_id: int, conn: Connection) -> int:
    return execute_non_query(
        "DELETE FROM os_servicos WHERE id = :id AND os_id = :os_id;",
        {"id": item_id, "os_id": os_id},
        conn=conn,
    )


def list_os_servicos(os_id: int, conn: Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT os_s.*, s.nome AS servico_nome, s.tempo_estimado_min
        FROM os_servicos os_s
        JOIN servicos s ON s.id = os_s.servico_id
        WHERE os_s.os_id = :os_id
        ORDER BY os_s.id;
        """,
        {"os_id": os_id},
        conn=conn,
    )


def add_os_peca(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO os_pecas (
            os_id, peca_id, quantidade, preco_unitario_momento,
            custo_unitario_momento, subtotal, baixado_estoque
        )
        VALUES (
            :os_id, :peca_id, :quantidade, :preco_unitario_momento,
            :custo_unitario_momento, :subtotal, :baixado_estoque
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def get_os_peca(item_id: int, os_id: int, conn: Connection) -> dict[str, Any] | None:
    return fetch_one(
        "SELECT * FROM os_pecas WHERE id = :id AND os_id = :os_id FOR UPDATE;",
        {"id": item_id, "os_id": os_id},
        conn=conn,
    )


def delete_os_peca(item_id: int, os_id: int, conn: Connection) -> int:
    return execute_non_query(
        "DELETE FROM os_pecas WHERE id = :id AND os_id = :os_id;",
        {"id": item_id, "os_id": os_id},
        conn=conn,
    )


def marcar_os_peca_baixada(item_id: int, baixado: bool, conn: Connection) -> None:
    execute_non_query(
        "UPDATE os_pecas SET baixado_estoque = :baixado WHERE id = :id;",
        {"id": item_id, "baixado": baixado},
        conn=conn,
    )


def list_os_pecas(os_id: int, conn: Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT os_p.*, p.sku, p.nome AS peca_nome, p.estoque_atual, p.unidade
        FROM os_pecas os_p
        JOIN pecas p ON p.id = os_p.peca_id
        WHERE os_p.os_id = :os_id
        ORDER BY os_p.id;
        """,
        {"os_id": os_id},
        conn=conn,
    )


def recalcular_totais_os(os_id: int, conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        UPDATE ordens_servico o
        SET valor_servicos = COALESCE((SELECT SUM(subtotal) FROM os_servicos WHERE os_id = o.id), 0),
            valor_pecas = COALESCE((SELECT SUM(subtotal) FROM os_pecas WHERE os_id = o.id), 0),
            valor_total = GREATEST(
                0,
                COALESCE((SELECT SUM(subtotal) FROM os_servicos WHERE os_id = o.id), 0)
                + COALESCE((SELECT SUM(subtotal) FROM os_pecas WHERE os_id = o.id), 0)
                - o.desconto
            )
        WHERE o.id = :os_id
        RETURNING valor_servicos, valor_pecas, desconto, valor_total;
        """,
        {"os_id": os_id},
        conn=conn,
    )
    assert row is not None
    return row


def update_status_os(
    os_id: int,
    novo_status: str,
    data_evento: datetime,
    conn: Connection,
) -> None:
    extra = ""
    if novo_status == "APROVADA":
        extra = ", data_aprovacao = :data_evento"
    elif novo_status == "EM_EXECUCAO":
        extra = ", data_inicio_execucao = COALESCE(data_inicio_execucao, :data_evento)"
    elif novo_status == "CONCLUIDA":
        extra = ", data_conclusao = :data_evento"

    execute_non_query(
        f"UPDATE ordens_servico SET status = :status {extra} WHERE id = :id;",
        {"id": os_id, "status": novo_status, "data_evento": data_evento},
        conn=conn,
    )


def list_historico_status(os_id: int, conn: Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT h.*, u.nome AS usuario_nome
        FROM os_historico_status h
        JOIN usuarios u ON u.id = h.usuario_id
        WHERE h.os_id = :os_id
        ORDER BY h.data_evento ASC, h.id ASC;
        """,
        {"os_id": os_id},
        conn=conn,
    )


def atualizar_km_moto_se_maior(moto_id: int, km_entrada: int, conn: Connection) -> None:
    execute_non_query(
        """
        UPDATE motos
        SET km_atual = GREATEST(km_atual, :km_entrada)
        WHERE id = :id;
        """,
        {"id": moto_id, "km_entrada": km_entrada},
        conn=conn,
    )
