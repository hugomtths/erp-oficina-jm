"""Repositório do Módulo Financeiro (CP, CR, Fluxo de Caixa e Conciliação)."""

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.engine import Connection

from repositories.base import execute_non_query, execute_returning, fetch_all, fetch_one


def get_categoria_financeira_id_by_nome(
    nome: str,
    tipo: str,
    conn: Connection | None = None,
) -> int | None:
    row = fetch_one(
        """
        SELECT id FROM categorias_financeiras
        WHERE nome = :nome AND tipo = :tipo AND ativo = TRUE;
        """,
        {"nome": nome, "tipo": tipo},
        conn=conn,
    )
    if row:
        return int(row["id"])
    fallback = fetch_one(
        "SELECT id FROM categorias_financeiras WHERE tipo = :tipo AND ativo = TRUE ORDER BY id LIMIT 1;",
        {"tipo": tipo},
        conn=conn,
    )
    return int(fallback["id"]) if fallback else None


def get_conta_financeira_padrao(
    forma_pagamento: str,
    conn: Connection | None = None,
) -> int | None:
    """Retorna a conta financeira padrão compatível com a forma de pagamento."""
    tipo_pref = "CAIXA" if forma_pagamento == "DINHEIRO" else "BANCO"
    row = fetch_one(
        """
        SELECT id FROM contas_financeiras
        WHERE tipo = :tipo AND ativo = TRUE
        ORDER BY id LIMIT 1;
        """,
        {"tipo": tipo_pref},
        conn=conn,
    )
    if row:
        return int(row["id"])
    fallback = fetch_one(
        "SELECT id FROM contas_financeiras WHERE ativo = TRUE ORDER BY id LIMIT 1;",
        conn=conn,
    )
    return int(fallback["id"]) if fallback else None


def atualizar_titulos_vencidos(conn: Connection) -> None:
    """Atualiza status para VENCIDA em títulos ABERTA cuja data_vencimento já passou."""
    execute_non_query(
        """
        UPDATE contas_pagar
        SET status = 'VENCIDA'
        WHERE status = 'ABERTA' AND data_vencimento < CURRENT_DATE;
        """,
        {},
        conn=conn,
    )
    execute_non_query(
        """
        UPDATE contas_receber
        SET status = 'VENCIDA'
        WHERE status = 'ABERTA' AND data_vencimento < CURRENT_DATE;
        """,
        {},
        conn=conn,
    )


# ------------------------------------------------------------------------------
# CONTAS A PAGAR
# ------------------------------------------------------------------------------


def create_conta_pagar(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO contas_pagar (
            fornecedor_id, compra_id, categoria_id, numero_parcela, descricao,
            data_emissao, data_vencimento, data_pagamento, valor_original, valor_pago,
            status, usuario_id
        )
        VALUES (
            :fornecedor_id, :compra_id, :categoria_id, :numero_parcela, :descricao,
            :data_emissao, :data_vencimento, :data_pagamento, :valor_original, :valor_pago,
            :status, :usuario_id
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def get_conta_pagar_for_update(cp_id: int, conn: Connection) -> dict[str, Any] | None:
    return fetch_one(
        "SELECT * FROM contas_pagar WHERE id = :id FOR UPDATE;",
        {"id": cp_id},
        conn=conn,
    )


def liquidar_conta_pagar(
    cp_id: int,
    data_pagamento: date,
    valor_pago: Decimal,
    conn: Connection,
) -> dict[str, Any]:
    row = execute_returning(
        """
        UPDATE contas_pagar
        SET status = 'PAGA',
            data_pagamento = :data_pagamento,
            valor_pago = :valor_pago
        WHERE id = :id
        RETURNING *;
        """,
        {
            "id": cp_id,
            "data_pagamento": data_pagamento,
            "valor_pago": valor_pago,
        },
        conn=conn,
    )
    assert row is not None
    return row


def cancelar_conta_pagar(cp_id: int, conn: Connection) -> None:
    execute_non_query(
        "UPDATE contas_pagar SET status = 'CANCELADA' WHERE id = :id;",
        {"id": cp_id},
        conn=conn,
    )


def list_contas_pagar(
    status: str = "TODOS",
    data_inicio: date | None = None,
    data_fim: date | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    if status and status != "TODOS":
        conds.append("cp.status = :status")
        params["status"] = status
    if data_inicio is not None:
        conds.append("cp.data_vencimento >= :data_inicio")
        params["data_inicio"] = data_inicio
    if data_fim is not None:
        conds.append("cp.data_vencimento <= :data_fim")
        params["data_fim"] = data_fim
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"""
        SELECT
            cp.*,
            COALESCE(f.razao_social, 'Despesa Operacional') AS fornecedor_nome,
            cat.nome AS categoria_nome
        FROM contas_pagar cp
        LEFT JOIN fornecedores f ON f.id = cp.fornecedor_id
        JOIN categorias_financeiras cat ON cat.id = cp.categoria_id
        {where}
        ORDER BY
            CASE cp.status
                WHEN 'VENCIDA' THEN 1
                WHEN 'ABERTA' THEN 2
                WHEN 'PAGA' THEN 3
                ELSE 4
            END,
            cp.data_vencimento ASC,
            cp.id DESC;
        """,
        params,
        conn=conn,
    )


# ------------------------------------------------------------------------------
# CONTAS A RECEBER
# ------------------------------------------------------------------------------


def create_conta_receber(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO contas_receber (
            cliente_id, venda_id, os_id, categoria_id, numero_parcela, descricao,
            data_emissao, data_vencimento, data_recebimento, valor_original, valor_recebido,
            status, usuario_id
        )
        VALUES (
            :cliente_id, :venda_id, :os_id, :categoria_id, :numero_parcela, :descricao,
            :data_emissao, :data_vencimento, :data_recebimento, :valor_original, :valor_recebido,
            :status, :usuario_id
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def get_conta_receber_for_update(cr_id: int, conn: Connection) -> dict[str, Any] | None:
    return fetch_one(
        "SELECT * FROM contas_receber WHERE id = :id FOR UPDATE;",
        {"id": cr_id},
        conn=conn,
    )


def list_contas_receber_by_venda(venda_id: int, conn: Connection) -> list[dict[str, Any]]:
    return fetch_all(
        "SELECT * FROM contas_receber WHERE venda_id = :venda_id ORDER BY id FOR UPDATE;",
        {"venda_id": venda_id},
        conn=conn,
    )


def liquidar_conta_receber(
    cr_id: int,
    data_recebimento: date,
    valor_recebido: Decimal,
    conn: Connection,
) -> dict[str, Any]:
    row = execute_returning(
        """
        UPDATE contas_receber
        SET status = 'RECEBIDA',
            data_recebimento = :data_recebimento,
            valor_recebido = :valor_recebido
        WHERE id = :id
        RETURNING *;
        """,
        {
            "id": cr_id,
            "data_recebimento": data_recebimento,
            "valor_recebido": valor_recebido,
        },
        conn=conn,
    )
    assert row is not None
    return row


def cancelar_conta_receber(cr_id: int, conn: Connection) -> None:
    execute_non_query(
        "UPDATE contas_receber SET status = 'CANCELADA' WHERE id = :id;",
        {"id": cr_id},
        conn=conn,
    )


def list_contas_receber(
    status: str = "TODOS",
    origem: str = "TODOS",
    data_inicio: date | None = None,
    data_fim: date | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    if status and status != "TODOS":
        conds.append("cr.status = :status")
        params["status"] = status
    if origem == "OS":
        conds.append("cr.os_id IS NOT NULL")
    elif origem == "BALCAO":
        conds.append("cr.os_id IS NULL")
    if data_inicio is not None:
        conds.append("cr.data_vencimento >= :data_inicio")
        params["data_inicio"] = data_inicio
    if data_fim is not None:
        conds.append("cr.data_vencimento <= :data_fim")
        params["data_fim"] = data_fim
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    return fetch_all(
        f"""
        SELECT
            cr.*,
            c.nome AS cliente_nome,
            cat.nome AS categoria_nome,
            COALESCE(v.tipo_origem, CASE WHEN cr.os_id IS NOT NULL THEN 'OS' ELSE 'AVULSA' END) AS origem_label,
            v.numero_venda
        FROM contas_receber cr
        JOIN clientes c ON c.id = cr.cliente_id
        JOIN categorias_financeiras cat ON cat.id = cr.categoria_id
        LEFT JOIN vendas v ON v.id = cr.venda_id
        {where}
        ORDER BY
            CASE cr.status
                WHEN 'VENCIDA' THEN 1
                WHEN 'ABERTA' THEN 2
                WHEN 'RECEBIDA' THEN 3
                ELSE 4
            END,
            cr.data_vencimento ASC,
            cr.id DESC;
        """,
        params,
        conn=conn,
    )


# ------------------------------------------------------------------------------
# MOVIMENTAÇÕES FINANCEIRAS (FLUXO DE CAIXA) E CONCILIAÇÃO
# ------------------------------------------------------------------------------


def create_movimentacao_financeira(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO movimentacoes_financeiras (
            conta_financeira_id, categoria_id, tipo, data_movimento, valor,
            forma_pagamento, origem_tipo, origem_id, descricao, usuario_id
        )
        VALUES (
            :conta_financeira_id, :categoria_id, :tipo, :data_movimento, :valor,
            :forma_pagamento, :origem_tipo, :origem_id, :descricao, :usuario_id
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def list_movimentacoes_by_origem(
    origem_tipo: str,
    origem_id: int,
    conn: Connection,
) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT * FROM movimentacoes_financeiras
        WHERE origem_tipo = :origem_tipo AND origem_id = :origem_id;
        """,
        {"origem_tipo": origem_tipo, "origem_id": origem_id},
        conn=conn,
    )


def list_movimentacoes_financeiras(
    conta_financeira_id: int | None = None,
    tipo: str = "TODOS",
    conciliado: bool | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    limit: int | None = None,
    conn: Connection | None = None,
) -> list[dict[str, Any]]:
    conds = []
    params: dict[str, Any] = {}
    if conta_financeira_id is not None:
        conds.append("mf.conta_financeira_id = :conta_id")
        params["conta_id"] = conta_financeira_id
    if tipo and tipo != "TODOS":
        conds.append("mf.tipo = :tipo")
        params["tipo"] = tipo
    if conciliado is not None:
        conds.append("mf.conciliado = :conciliado")
        params["conciliado"] = conciliado
    if data_inicio is not None:
        conds.append("mf.data_movimento >= :data_inicio")
        params["data_inicio"] = data_inicio
    if data_fim is not None:
        conds.append("mf.data_movimento <= :data_fim")
        params["data_fim"] = data_fim

    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    limit_clause = ""
    if limit is not None:
        limit_clause = "LIMIT :limit"
        params["limit"] = limit
    return fetch_all(
        f"""
        SELECT
            mf.*,
            cf.nome AS conta_nome,
            cat.nome AS categoria_nome,
            u.nome AS usuario_nome
        FROM movimentacoes_financeiras mf
        JOIN contas_financeiras cf ON cf.id = mf.conta_financeira_id
        JOIN categorias_financeiras cat ON cat.id = mf.categoria_id
        JOIN usuarios u ON u.id = mf.usuario_id
        {where}
        ORDER BY mf.data_movimento DESC, mf.id DESC
        {limit_clause};
        """,
        params,
        conn=conn,
    )


def get_resumo_fluxo_caixa(
    conta_financeira_id: int | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    conn: Connection | None = None,
) -> dict[str, Decimal]:
    """Consolida saldo inicial, entradas/saídas do período, saldo realizado e previsto."""
    conta_filter = "AND id = :conta_id" if conta_financeira_id is not None else ""
    mov_conta_filter = "AND conta_financeira_id = :conta_id" if conta_financeira_id is not None else ""
    params: dict[str, Any] = {}
    if conta_financeira_id is not None:
        params["conta_id"] = conta_financeira_id
    if data_inicio is not None:
        params["data_inicio"] = data_inicio
    if data_fim is not None:
        params["data_fim"] = data_fim

    row_ini = fetch_one(
        f"SELECT COALESCE(SUM(saldo_inicial), 0) AS saldo_inicial FROM contas_financeiras WHERE ativo = TRUE {conta_filter};",
        params,
        conn=conn,
    )
    saldo_inicial = Decimal(str((row_ini or {}).get("saldo_inicial", 0)))

    # Saldo acumulado até o dia anterior ao data_inicio
    saldo_anterior_movs = Decimal("0.00")
    if data_inicio is not None:
        row_ant = fetch_one(
            f"""
            SELECT COALESCE(SUM(CASE WHEN tipo = 'ENTRADA' THEN valor ELSE -valor END), 0) AS saldo
            FROM movimentacoes_financeiras
            WHERE data_movimento < :data_inicio {mov_conta_filter};
            """,
            params,
            conn=conn,
        )
        saldo_anterior_movs = Decimal(str((row_ant or {}).get("saldo", 0)))

    conds_per = ["1=1"]
    if conta_financeira_id is not None:
        conds_per.append("conta_financeira_id = :conta_id")
    if data_inicio is not None:
        conds_per.append("data_movimento >= :data_inicio")
    if data_fim is not None:
        conds_per.append("data_movimento <= :data_fim")

    row_per = fetch_one(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN tipo = 'ENTRADA' THEN valor ELSE 0 END), 0) AS entradas,
            COALESCE(SUM(CASE WHEN tipo = 'SAIDA' THEN valor ELSE 0 END), 0) AS saidas
        FROM movimentacoes_financeiras
        WHERE {' AND '.join(conds_per)};
        """,
        params,
        conn=conn,
    )
    entradas = Decimal(str((row_per or {}).get("entradas", 0)))
    saidas = Decimal(str((row_per or {}).get("saidas", 0)))
    saldo_realizado = saldo_inicial + saldo_anterior_movs + entradas - saidas

    # Previsão em aberto (CP e CR globais no período ou até data_fim)
    row_prev = fetch_one(
        """
        SELECT
            (SELECT COALESCE(SUM(valor_original), 0) FROM contas_receber WHERE status IN ('ABERTA', 'VENCIDA')) AS cr_aberto,
            (SELECT COALESCE(SUM(valor_original), 0) FROM contas_pagar WHERE status IN ('ABERTA', 'VENCIDA')) AS cp_aberto;
        """,
        conn=conn,
    )
    cr_aberto = Decimal(str((row_prev or {}).get("cr_aberto", 0)))
    cp_aberto = Decimal(str((row_prev or {}).get("cp_aberto", 0)))

    return {
        "saldo_inicial_base": saldo_inicial + saldo_anterior_movs,
        "entradas": entradas,
        "saidas": saidas,
        "resultado_periodo": entradas - saidas,
        "saldo_realizado": saldo_realizado,
        "cr_aberto": cr_aberto,
        "cp_aberto": cp_aberto,
        "saldo_previsto": saldo_realizado + cr_aberto - cp_aberto,
    }


def get_saldo_conta_ate_data(
    conta_financeira_id: int,
    data_limite: date,
    conn: Connection | None = None,
) -> Decimal:
    """Calcula o saldo contábil do sistema de uma conta até uma data limite."""
    row = fetch_one(
        """
        SELECT
            cf.saldo_inicial + COALESCE((
                SELECT SUM(CASE WHEN mf.tipo = 'ENTRADA' THEN mf.valor ELSE -mf.valor END)
                FROM movimentacoes_financeiras mf
                WHERE mf.conta_financeira_id = cf.id
                  AND mf.data_movimento <= :data_limite
            ), 0) AS saldo_sistema
        FROM contas_financeiras cf
        WHERE cf.id = :conta_id;
        """,
        {"conta_id": conta_financeira_id, "data_limite": data_limite},
        conn=conn,
    )
    return Decimal(str((row or {}).get("saldo_sistema", 0)))


def create_conciliacao(data: dict[str, Any], conn: Connection) -> dict[str, Any]:
    row = execute_returning(
        """
        INSERT INTO conciliacoes_financeiras (
            conta_financeira_id, data_inicio, data_fim, saldo_sistema,
            saldo_informado, diferenca, status, observacao, usuario_id
        )
        VALUES (
            :conta_financeira_id, :data_inicio, :data_fim, :saldo_sistema,
            :saldo_informado, :diferenca, :status, :observacao, :usuario_id
        )
        RETURNING *;
        """,
        data,
        conn=conn,
    )
    assert row is not None
    return row


def marcar_movimentacoes_conciliadas(
    mov_ids: list[int],
    conciliacao_id: int,
    conn: Connection,
) -> int:
    if not mov_ids:
        return 0
    return execute_non_query(
        """
        UPDATE movimentacoes_financeiras
        SET conciliado = TRUE,
            conciliacao_id = :conciliacao_id
        WHERE id = ANY(:mov_ids) AND conciliado = FALSE;
        """,
        {"conciliacao_id": conciliacao_id, "mov_ids": mov_ids},
        conn=conn,
    )


def list_conciliacoes(limit: int | None = None, conn: Connection | None = None) -> list[dict[str, Any]]:
    params: dict[str, Any] = {}
    limit_clause = ""
    if limit is not None:
        limit_clause = "LIMIT :limit"
        params["limit"] = limit
    return fetch_all(
        f"""
        SELECT
            c.*,
            cf.nome AS conta_nome,
            u.nome AS usuario_nome,
            (SELECT COUNT(*) FROM movimentacoes_financeiras mf WHERE mf.conciliacao_id = c.id) AS qtd_lancamentos
        FROM conciliacoes_financeiras c
        JOIN contas_financeiras cf ON cf.id = c.conta_financeira_id
        JOIN usuarios u ON u.id = c.usuario_id
        ORDER BY c.created_at DESC
        {limit_clause};
        """,
        params,
        conn=conn,
    )
