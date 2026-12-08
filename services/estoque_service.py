"""Regras de negócio transacionais do Módulo Estoque e Inventário."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import streamlit as st
from sqlalchemy.engine import Connection

from config.constants import MARGEM_MINIMA_ALERTA_PCT
from config.db import get_transaction
from repositories import estoque_repo
from services.auth_service import registrar_auditoria
from services.cadastro_service import calcular_margem_pct
from services.exceptions import RegraNegocioError


def _round_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def registrar_movimentacao(
    conn: Connection,
    *,
    peca_id: int,
    tipo: str,
    direcao: str,
    quantidade: int,
    origem_tipo: str,
    origem_id: int | None,
    usuario_id: int,
    custo_unitario_entrada: Decimal | float | None = None,
    motivo: str | None = None,
    data_movimento: date | None = None,
) -> dict[str, Any]:
    """
    Serviço transacional central de estoque (reutilizado por Compras, Vendas, OS e Inventário).

    Regras garantidas:
    - Bloqueio de linha (SELECT ... FOR UPDATE) contra race condition;
    - Proibição estrita de estoque negativo;
    - Recálculo de custo médio ponderado em entradas de compra;
    - Registro imutável (append-only) em `movimentacoes_estoque`.
    """
    if quantidade <= 0:
        raise RegraNegocioError("A quantidade movimentada deve ser maior que zero.")
    if direcao not in ("ENTRADA", "SAIDA"):
        raise RegraNegocioError(f"Direção de estoque inválida: {direcao}.")

    peca = estoque_repo.lock_peca_for_update(peca_id, conn=conn)
    if peca is None:
        raise RegraNegocioError(f"Peça ID {peca_id} não encontrada.")

    saldo_anterior = int(peca["estoque_atual"])
    custo_atual = Decimal(str(peca["custo_medio"]))
    preco_venda = Decimal(str(peca["preco_venda"]))

    if direcao == "SAIDA":
        if saldo_anterior < quantidade:
            raise RegraNegocioError(
                f"Estoque insuficiente para '{peca['nome']}' (SKU {peca['sku']}): "
                f"disponível {saldo_anterior}, solicitado {quantidade}."
            )
        saldo_posterior = saldo_anterior - quantidade
        novo_custo_medio = custo_atual
        custo_momento = custo_atual
    else:
        saldo_posterior = saldo_anterior + quantidade
        if tipo == "ENTRADA_COMPRA" and custo_unitario_entrada is not None:
            custo_ent = _round_money(Decimal(str(custo_unitario_entrada)))
            if custo_ent < 0:
                raise RegraNegocioError("O custo unitário de entrada não pode ser negativo.")
            if saldo_posterior > 0:
                total_anterior = Decimal(saldo_anterior) * custo_atual
                total_entrada = Decimal(quantidade) * custo_ent
                novo_custo_medio = _round_money(
                    (total_anterior + total_entrada) / Decimal(saldo_posterior)
                )
            else:
                novo_custo_medio = custo_ent
            custo_momento = custo_ent
        else:
            novo_custo_medio = custo_atual
            custo_momento = (
                _round_money(Decimal(str(custo_unitario_entrada)))
                if custo_unitario_entrada is not None
                else custo_atual
            )

    estoque_repo.update_saldo_e_custo_peca(
        peca_id=peca_id,
        novo_estoque=saldo_posterior,
        novo_custo_medio=novo_custo_medio,
        conn=conn,
    )

    mov = estoque_repo.insert_movimentacao(
        {
            "peca_id": peca_id,
            "tipo": tipo,
            "direcao": direcao,
            "quantidade": quantidade,
            "saldo_anterior": saldo_anterior,
            "saldo_posterior": saldo_posterior,
            "custo_unitario_momento": custo_momento,
            "origem_tipo": origem_tipo,
            "origem_id": origem_id,
            "motivo": motivo,
            "data_movimento": data_movimento or date.today(),
            "usuario_id": usuario_id,
        },
        conn=conn,
    )

    alerta_margem = None
    if tipo == "ENTRADA_COMPRA" and novo_custo_medio > 0:
        margem = calcular_margem_pct(preco_venda, novo_custo_medio)
        if margem < MARGEM_MINIMA_ALERTA_PCT:
            alerta_margem = (
                f"Peça '{peca['nome']}': novo custo médio R$ {novo_custo_medio:.2f} reduziu a "
                f"margem para {margem:.1f}% (abaixo de {MARGEM_MINIMA_ALERTA_PCT:.0f}%)."
            )

    return {
        "movimentacao": mov,
        "peca_nome": peca["nome"],
        "saldo_anterior": saldo_anterior,
        "saldo_posterior": saldo_posterior,
        "custo_medio_novo": novo_custo_medio,
        "alerta_margem": alerta_margem,
    }


def registrar_inventario(
    usuario_id: int,
    data_inventario: date,
    observacao: str,
    contagens: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Efetiva uma conferência de inventário físico de forma atômica.

    `contagens`: lista de dicts com `{"peca_id": int, "saldo_contado": int}`.
    """
    if not observacao or not observacao.strip():
        raise RegraNegocioError("Informe a justificativa/observação obrigatória do inventário.")
    if not contagens:
        raise RegraNegocioError("Adicione ao menos uma peça para conferir no inventário.")

    ajustes_gerados = 0
    with get_transaction() as conn:
        inv = estoque_repo.create_inventario(
            data_inventario=data_inventario,
            observacao=observacao.strip(),
            usuario_id=usuario_id,
            conn=conn,
        )

        for item in contagens:
            peca_id = int(item["peca_id"])
            saldo_contado = int(item["saldo_contado"])
            if saldo_contado < 0:
                raise RegraNegocioError("O saldo contado no inventário não pode ser negativo.")

            peca = estoque_repo.lock_peca_for_update(peca_id, conn=conn)
            if peca is None:
                raise RegraNegocioError(f"Peça ID {peca_id} não encontrada.")

            saldo_sistema = int(peca["estoque_atual"])
            diferenca = saldo_contado - saldo_sistema
            mov_id = None

            if diferenca != 0:
                direcao = "ENTRADA" if diferenca > 0 else "SAIDA"
                res = registrar_movimentacao(
                    conn=conn,
                    peca_id=peca_id,
                    tipo="AJUSTE_INVENTARIO",
                    direcao=direcao,
                    quantidade=abs(diferenca),
                    origem_tipo="INVENTARIO",
                    origem_id=inv["id"],
                    usuario_id=usuario_id,
                    motivo=f"Inventário #{inv['id']}: {observacao.strip()}",
                    data_movimento=data_inventario,
                )
                mov_id = res["movimentacao"]["id"]
                ajustes_gerados += 1

            estoque_repo.create_inventario_item(
                {
                    "inventario_id": inv["id"],
                    "peca_id": peca_id,
                    "saldo_sistema": saldo_sistema,
                    "saldo_contado": saldo_contado,
                    "diferenca": diferenca,
                    "movimentacao_id": mov_id,
                },
                conn=conn,
            )

        registrar_auditoria(
            usuario_id=usuario_id,
            modulo="ESTOQUE",
            entidade="inventarios",
            registro_id=inv["id"],
            acao="REGISTRAR_INVENTARIO",
            payload={"total_itens": len(contagens), "ajustes_gerados": ajustes_gerados},
            conn=conn,
        )

    st.cache_data.clear()
    return {
        "inventario_id": inv["id"],
        "total_itens": len(contagens),
        "ajustes_gerados": ajustes_gerados,
    }
