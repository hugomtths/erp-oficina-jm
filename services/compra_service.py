"""Regras de negócio integradas do Módulo Compras (Compras -> Estoque + Financeiro)."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import streamlit as st

from config.constants import FORMAS_PAGAMENTO_COMPRA
from config.db import get_transaction
from repositories import compra_repo
from services import estoque_service, financeiro_service
from services.auth_service import registrar_auditoria
from services.exceptions import RegraNegocioError


def _money(val: Decimal | float | int) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def criar_pedido_compra(
    usuario_id: int,
    *,
    fornecedor_id: int,
    data_compra: date,
    forma_pagamento: str,
    parcelas: int,
    itens: list[dict[str, Any]],
    numero_nf: str | None = None,
    observacao: str | None = None,
    receber_imediatamente: bool = False,
    pagar_imediatamente: bool = False,
    conta_financeira_id: int | None = None,
) -> dict[str, Any]:
    """
    Cria pedido de compra com múltiplos itens.
    Se `receber_imediatamente=True`, já efetiva entrada no Estoque e Contas a Pagar na mesma transação.
    """
    if not fornecedor_id:
        raise RegraNegocioError("Selecione o fornecedor da compra.")
    if forma_pagamento not in FORMAS_PAGAMENTO_COMPRA:
        raise RegraNegocioError(f"Forma de pagamento inválida: {forma_pagamento}.")
    if parcelas < 1 or parcelas > 24:
        raise RegraNegocioError("O número de parcelas deve estar entre 1 e 24.")
    if not itens:
        raise RegraNegocioError("Adicione ao menos uma peça ao pedido de compra.")

    itens_validados = []
    valor_total = Decimal("0.00")
    for item in itens:
        qtd = int(item["quantidade"])
        custo = _money(item["custo_unitario"])
        if qtd <= 0:
            raise RegraNegocioError("Todas as quantidades de compra devem ser maiores que zero.")
        if custo < 0:
            raise RegraNegocioError("O custo unitário não pode ser negativo.")
        subtotal = _money(Decimal(qtd) * custo)
        valor_total += subtotal
        itens_validados.append(
            {
                "peca_id": int(item["peca_id"]),
                "quantidade": qtd,
                "custo_unitario": custo,
                "subtotal": subtotal,
            }
        )

    alertas_margem: list[str] = []
    with get_transaction() as conn:
        compra = compra_repo.create_compra(
            {
                "fornecedor_id": int(fornecedor_id),
                "numero_nf": (numero_nf or "").strip() or None,
                "data_compra": data_compra,
                "forma_pagamento": forma_pagamento,
                "parcelas": int(parcelas),
                "valor_total": valor_total,
                "observacao": (observacao or "").strip() or None,
                "usuario_id": usuario_id,
            },
            conn=conn,
        )

        for it in itens_validados:
            compra_repo.create_compra_item(
                {"compra_id": compra["id"], **it},
                conn=conn,
            )

        registrar_auditoria(
            usuario_id,
            "COMPRAS",
            "compras",
            compra["id"],
            "CRIAR_PEDIDO",
            {"valor_total": str(valor_total), "qtd_itens": len(itens_validados)},
            conn=conn,
        )

        if receber_imediatamente:
            alertas_margem = _executar_recebimento_na_transacao(
                conn=conn,
                compra_id=compra["id"],
                data_recebimento=data_compra,
                usuario_id=usuario_id,
                pagar_imediatamente=pagar_imediatamente,
                conta_financeira_id=conta_financeira_id,
            )

    st.cache_data.clear()
    return {
        "compra_id": compra["id"],
        "valor_total": valor_total,
        "recebida": receber_imediatamente,
        "alertas_margem": alertas_margem,
    }


def _executar_recebimento_na_transacao(
    conn,
    *,
    compra_id: int,
    data_recebimento: date,
    usuario_id: int,
    pagar_imediatamente: bool,
    conta_financeira_id: int | None,
) -> list[str]:
    compra = compra_repo.get_compra_for_update(compra_id, conn=conn)
    if compra is None:
        raise RegraNegocioError(f"Compra #{compra_id} não encontrada.")
    if compra["status"] != "PEDIDO":
        raise RegraNegocioError(
            f"Apenas compras com status PEDIDO podem ser recebidas (atual: {compra['status']})."
        )

    itens = compra_repo.list_compra_itens(compra_id, conn=conn)
    if not itens:
        raise RegraNegocioError("A compra não possui itens para recebimento.")

    alertas: list[str] = []
    for item in itens:
        res_est = estoque_service.registrar_movimentacao(
            conn=conn,
            peca_id=int(item["peca_id"]),
            tipo="ENTRADA_COMPRA",
            direcao="ENTRADA",
            quantidade=int(item["quantidade"]),
            origem_tipo="COMPRA",
            origem_id=compra_id,
            usuario_id=usuario_id,
            custo_unitario_entrada=Decimal(str(item["custo_unitario"])),
            motivo=f"Recebimento Compra #{compra_id} ({compra['fornecedor_nome']})",
            data_movimento=data_recebimento,
        )
        if res_est.get("alerta_margem"):
            alertas.append(res_est["alerta_margem"])

    financeiro_service.gerar_contas_pagar_compra(
        conn=conn,
        compra_id=compra_id,
        fornecedor_id=int(compra["fornecedor_id"]),
        fornecedor_nome=compra["fornecedor_nome"],
        numero_nf=compra["numero_nf"],
        data_emissao=data_recebimento,
        forma_pagamento=compra["forma_pagamento"],
        parcelas=int(compra["parcelas"]),
        valor_total=Decimal(str(compra["valor_total"])),
        usuario_id=usuario_id,
        pagar_imediatamente=pagar_imediatamente,
        conta_financeira_id=conta_financeira_id,
    )

    compra_repo.marcar_compra_recebida(compra_id, data_recebimento, conn=conn)
    registrar_auditoria(
        usuario_id,
        "COMPRAS",
        "compras",
        compra_id,
        "RECEBER_COMPRA",
        {"data_recebimento": str(data_recebimento), "pagar_imediatamente": pagar_imediatamente},
        conn=conn,
    )
    return alertas


def confirmar_recebimento_compra(
    usuario_id: int,
    *,
    compra_id: int,
    data_recebimento: date,
    pagar_imediatamente: bool = False,
    conta_financeira_id: int | None = None,
) -> list[str]:
    """Recebe pedido de compra de forma atômica (Estoque + Custo Médio + Contas a Pagar)."""
    with get_transaction() as conn:
        alertas = _executar_recebimento_na_transacao(
            conn=conn,
            compra_id=compra_id,
            data_recebimento=data_recebimento,
            usuario_id=usuario_id,
            pagar_imediatamente=pagar_imediatamente,
            conta_financeira_id=conta_financeira_id,
        )
    st.cache_data.clear()
    return alertas


def cancelar_pedido_compra(usuario_id: int, compra_id: int) -> None:
    with get_transaction() as conn:
        compra = compra_repo.get_compra_for_update(compra_id, conn=conn)
        if compra is None:
            raise RegraNegocioError("Compra não encontrada.")
        if compra["status"] != "PEDIDO":
            raise RegraNegocioError(
                "Somente compras com status PEDIDO podem ser canceladas. "
                "Compras já recebidas preservam histórico de estoque e financeiro."
            )
        compra_repo.cancelar_compra(compra_id, conn=conn)
        registrar_auditoria(
            usuario_id, "COMPRAS", "compras", compra_id, "CANCELAR_PEDIDO", None, conn=conn
        )
    st.cache_data.clear()
