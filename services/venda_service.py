"""Regras de negócio integradas do Módulo Vendas (Balcão + Faturamento Unificado de OS)."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import streamlit as st
from sqlalchemy.engine import Connection

from config.constants import (
    DESCONTO_MAX_ATENDENTE_PCT,
    FORMAS_PAGAMENTO_AVISTA,
    FORMAS_PAGAMENTO_VENDA,
)
from config.db import get_transaction
from repositories import cadastro_repo, estoque_repo, venda_repo
from services import estoque_service, financeiro_service
from services.auth_service import registrar_auditoria
from services.exceptions import RegraNegocioError


def _money(val: Decimal | float | int) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def validar_desconto(
    valor_bruto: Decimal,
    desconto: Decimal,
    perfil_usuario: str,
    justificativa: str | None,
) -> None:
    """Aplica a Decisão #5: até 10% para ATENDENTE; >10% apenas ADMIN com justificativa."""
    if desconto < Decimal("0.00"):
        raise RegraNegocioError("O desconto não pode ser negativo.")
    if desconto > valor_bruto:
        raise RegraNegocioError("O desconto não pode ultrapassar o valor bruto.")
    if valor_bruto <= Decimal("0.00") or desconto == Decimal("0.00"):
        return

    pct = (float(desconto) / float(valor_bruto)) * 100.0
    if pct > DESCONTO_MAX_ATENDENTE_PCT:
        if perfil_usuario.upper() != "ADMIN":
            raise RegraNegocioError(
                f"Desconto de {pct:.1f}% excede o limite de {DESCONTO_MAX_ATENDENTE_PCT:.0f}% "
                "permitido para o seu perfil. Solicite aprovação de um ADMIN."
            )
        if not justificativa or not justificativa.strip():
            raise RegraNegocioError(
                f"Desconto de {pct:.1f}% acima de {DESCONTO_MAX_ATENDENTE_PCT:.0f}% "
                "exige justificativa obrigatória."
            )


def criar_venda_balcao(
    usuario_id: int,
    perfil_usuario: str,
    *,
    cliente_id: int,
    data_venda: date,
    forma_pagamento: str,
    parcelas: int,
    desconto: float,
    itens: list[dict[str, Any]],
    confirmar_venda: bool = True,
    justificativa_desconto: str | None = None,
    observacao: str | None = None,
    conta_financeira_id: int | None = None,
) -> dict[str, Any]:
    """
    Cria Orçamento (`confirmar_venda=False`) ou Venda Confirmada (`confirmar_venda=True`) de Balcão.
    Quando confirmada: valida/baixa Estoque + gera Financeiro (CR/Caixa) na mesma transação.
    """
    if not cliente_id:
        raise RegraNegocioError("Selecione o cliente.")
    if forma_pagamento not in FORMAS_PAGAMENTO_VENDA:
        raise RegraNegocioError(f"Forma de pagamento inválida: {forma_pagamento}.")
    if not itens:
        raise RegraNegocioError("Adicione ao menos uma peça à venda/orçamento.")

    n_parcelas = 1 if forma_pagamento in FORMAS_PAGAMENTO_AVISTA else max(1, min(12, int(parcelas)))
    desconto_dec = _money(desconto)

    with get_transaction() as conn:
        clientes = cadastro_repo.list_clientes(somente_ativos=False, conn=conn)
        cli = next((c for c in clientes if c["id"] == int(cliente_id)), None)
        if cli is None:
            raise RegraNegocioError("Cliente não encontrado.")

        valor_bruto = Decimal("0.00")
        itens_resolvidos = []
        for item in itens:
            peca_id = int(item["peca_id"])
            qtd = int(item["quantidade"])
            if qtd <= 0:
                raise RegraNegocioError("Todas as quantidades devem ser maiores que zero.")
            peca = estoque_repo.lock_peca_for_update(peca_id, conn=conn)
            if peca is None:
                raise RegraNegocioError(f"Peça ID {peca_id} não encontrada.")
            preco_unit = _money(
                item["preco_unitario"] if item.get("preco_unitario") is not None else peca["preco_venda"]
            )
            custo_unit = _money(peca["custo_medio"])
            subtotal = _money(Decimal(qtd) * preco_unit)
            valor_bruto += subtotal
            itens_resolvidos.append(
                {
                    "peca_id": peca_id,
                    "quantidade": qtd,
                    "preco_unitario_momento": preco_unit,
                    "custo_unitario_momento": custo_unit,
                    "subtotal": subtotal,
                }
            )

        validar_desconto(valor_bruto, desconto_dec, perfil_usuario, justificativa_desconto)
        valor_liquido = _money(valor_bruto - desconto_dec)
        numero_venda = venda_repo.gerar_proximo_numero_venda(conn=conn)
        status_inicial = "CONCLUIDA" if confirmar_venda else "ORCAMENTO"

        venda = venda_repo.create_venda(
            {
                "numero_venda": numero_venda,
                "cliente_id": int(cliente_id),
                "tipo_origem": "BALCAO",
                "os_id": None,
                "status": status_inicial,
                "data_venda": data_venda,
                "forma_pagamento": forma_pagamento,
                "parcelas": n_parcelas,
                "valor_bruto": valor_bruto,
                "desconto": desconto_dec,
                "justificativa_desconto": (justificativa_desconto or "").strip() or None,
                "valor_liquido": valor_liquido,
                "observacao": (observacao or "").strip() or None,
                "usuario_id": usuario_id,
            },
            conn=conn,
        )

        for it in itens_resolvidos:
            venda_repo.create_venda_item(
                {
                    "venda_id": venda["id"],
                    "tipo_item": "PECA",
                    "peca_id": it["peca_id"],
                    "servico_id": None,
                    "quantidade": it["quantidade"],
                    "preco_unitario_momento": it["preco_unitario_momento"],
                    "custo_unitario_momento": it["custo_unitario_momento"],
                    "subtotal": it["subtotal"],
                },
                conn=conn,
            )

            if confirmar_venda:
                estoque_service.registrar_movimentacao(
                    conn=conn,
                    peca_id=it["peca_id"],
                    tipo="SAIDA_VENDA",
                    direcao="SAIDA",
                    quantidade=it["quantidade"],
                    origem_tipo="VENDA",
                    origem_id=venda["id"],
                    usuario_id=usuario_id,
                    motivo=f"Venda Balcão {numero_venda}",
                    data_movimento=data_venda,
                )

        if confirmar_venda:
            financeiro_service.gerar_contas_receber_venda(
                conn=conn,
                venda_id=venda["id"],
                numero_venda=numero_venda,
                cliente_id=int(cliente_id),
                cliente_nome=cli["nome"],
                tipo_origem="BALCAO",
                os_id=None,
                tem_pecas=True,
                tem_servicos=False,
                data_venda=data_venda,
                forma_pagamento=forma_pagamento,
                parcelas=n_parcelas,
                valor_liquido=valor_liquido,
                usuario_id=usuario_id,
                conta_financeira_id=conta_financeira_id,
            )

        registrar_auditoria(
            usuario_id,
            "VENDAS",
            "vendas",
            venda["id"],
            "CONCLUIR_VENDA" if confirmar_venda else "CRIAR_ORCAMENTO",
            {"numero_venda": numero_venda, "valor_liquido": str(valor_liquido)},
            conn=conn,
        )

    st.cache_data.clear()
    return venda


def converter_orcamento_em_venda(
    usuario_id: int,
    *,
    venda_id: int,
    data_venda: date,
    forma_pagamento: str,
    parcelas: int,
    conta_financeira_id: int | None = None,
) -> dict[str, Any]:
    """Converte um Orçamento de balcão em Venda Concluída (baixa Estoque + gera Financeiro)."""
    if forma_pagamento not in FORMAS_PAGAMENTO_VENDA:
        raise RegraNegocioError(f"Forma de pagamento inválida: {forma_pagamento}.")
    n_parcelas = 1 if forma_pagamento in FORMAS_PAGAMENTO_AVISTA else max(1, min(12, int(parcelas)))

    with get_transaction() as conn:
        venda = venda_repo.get_venda_for_update(venda_id, conn=conn)
        if venda is None:
            raise RegraNegocioError("Orçamento/venda não encontrado.")
        if venda["status"] != "ORCAMENTO":
            raise RegraNegocioError(
                f"Somente orçamentos podem ser convertidos (status atual: {venda['status']})."
            )

        itens = venda_repo.list_venda_itens(venda_id, conn=conn)
        if not itens:
            raise RegraNegocioError("Orçamento sem itens não pode ser convertido.")

        for item in itens:
            if item["tipo_item"] == "PECA" and item["peca_id"]:
                estoque_service.registrar_movimentacao(
                    conn=conn,
                    peca_id=int(item["peca_id"]),
                    tipo="SAIDA_VENDA",
                    direcao="SAIDA",
                    quantidade=int(item["quantidade"]),
                    origem_tipo="VENDA",
                    origem_id=venda_id,
                    usuario_id=usuario_id,
                    motivo=f"Conversão Orçamento {venda['numero_venda']}",
                    data_movimento=data_venda,
                )

        venda_repo.atualizar_status_venda(
            venda_id=venda_id,
            status="CONCLUIDA",
            conn=conn,
            data_venda=data_venda,
            forma_pagamento=forma_pagamento,
            parcelas=n_parcelas,
        )

        financeiro_service.gerar_contas_receber_venda(
            conn=conn,
            venda_id=venda_id,
            numero_venda=venda["numero_venda"],
            cliente_id=int(venda["cliente_id"]),
            cliente_nome=venda["cliente_nome"],
            tipo_origem=venda["tipo_origem"],
            os_id=venda["os_id"],
            tem_pecas=any(i["tipo_item"] == "PECA" for i in itens),
            tem_servicos=any(i["tipo_item"] == "SERVICO" for i in itens),
            data_venda=data_venda,
            forma_pagamento=forma_pagamento,
            parcelas=n_parcelas,
            valor_liquido=Decimal(str(venda["valor_liquido"])),
            usuario_id=usuario_id,
            conta_financeira_id=conta_financeira_id,
        )

        registrar_auditoria(
            usuario_id,
            "VENDAS",
            "vendas",
            venda_id,
            "CONVERTER_ORCAMENTO",
            {"numero_venda": venda["numero_venda"], "forma_pagamento": forma_pagamento},
            conn=conn,
        )

    st.cache_data.clear()
    return venda


def criar_venda_de_os(
    conn: Connection,
    *,
    os_row: dict[str, Any],
    os_pecas: list[dict[str, Any]],
    os_servicos: list[dict[str, Any]],
    data_faturamento: date,
    forma_pagamento: str,
    parcelas: int,
    usuario_id: int,
    conta_financeira_id: int | None = None,
) -> dict[str, Any]:
    """
    Cria o registro de faturamento unificado em `vendas` (tipo_origem='OS') dentro da
    mesma transação do faturamento da OS (Decisão #1). Não baixa estoque novamente pois
    as peças da OS já foram baixadas na entrada em EM_EXECUCAO.
    """
    if forma_pagamento not in FORMAS_PAGAMENTO_VENDA:
        raise RegraNegocioError(f"Forma de pagamento inválida: {forma_pagamento}.")
    n_parcelas = 1 if forma_pagamento in FORMAS_PAGAMENTO_AVISTA else max(1, min(12, int(parcelas)))

    valor_bruto = _money(Decimal(str(os_row["valor_servicos"])) + Decimal(str(os_row["valor_pecas"])))
    desconto = _money(Decimal(str(os_row["desconto"])))
    valor_liquido = _money(Decimal(str(os_row["valor_total"])))
    numero_venda = venda_repo.gerar_proximo_numero_venda(conn=conn)

    venda = venda_repo.create_venda(
        {
            "numero_venda": numero_venda,
            "cliente_id": int(os_row["cliente_id"]),
            "tipo_origem": "OS",
            "os_id": int(os_row["id"]),
            "status": "CONCLUIDA",
            "data_venda": data_faturamento,
            "forma_pagamento": forma_pagamento,
            "parcelas": n_parcelas,
            "valor_bruto": valor_bruto,
            "desconto": desconto,
            "justificativa_desconto": os_row["justificativa_desconto"],
            "valor_liquido": valor_liquido,
            "observacao": f"Faturamento automático da {os_row['numero_os']}"
            + (" (GARANTIA)" if os_row["eh_garantia"] else ""),
            "usuario_id": usuario_id,
        },
        conn=conn,
    )

    for p in os_pecas:
        venda_repo.create_venda_item(
            {
                "venda_id": venda["id"],
                "tipo_item": "PECA",
                "peca_id": int(p["peca_id"]),
                "servico_id": None,
                "quantidade": int(p["quantidade"]),
                "preco_unitario_momento": Decimal(str(p["preco_unitario_momento"])),
                "custo_unitario_momento": Decimal(str(p["custo_unitario_momento"])),
                "subtotal": Decimal(str(p["subtotal"])),
            },
            conn=conn,
        )

    for s in os_servicos:
        venda_repo.create_venda_item(
            {
                "venda_id": venda["id"],
                "tipo_item": "SERVICO",
                "peca_id": None,
                "servico_id": int(s["servico_id"]),
                "quantidade": int(s["quantidade"]),
                "preco_unitario_momento": Decimal(str(s["valor_unitario_momento"])),
                "custo_unitario_momento": Decimal("0.00"),
                "subtotal": Decimal(str(s["subtotal"])),
            },
            conn=conn,
        )

    financeiro_service.gerar_contas_receber_venda(
        conn=conn,
        venda_id=venda["id"],
        numero_venda=numero_venda,
        cliente_id=int(os_row["cliente_id"]),
        cliente_nome=os_row["cliente_nome"],
        tipo_origem="OS",
        os_id=int(os_row["id"]),
        tem_pecas=bool(os_pecas),
        tem_servicos=bool(os_servicos),
        data_venda=data_faturamento,
        forma_pagamento=forma_pagamento,
        parcelas=n_parcelas,
        valor_liquido=valor_liquido,
        usuario_id=usuario_id,
        conta_financeira_id=conta_financeira_id,
    )

    return venda


def cancelar_venda(usuario_id: int, venda_id: int, motivo: str) -> None:
    """Cancela orçamento ou estorna venda de balcão concluída (Estoque + Financeiro)."""
    if not motivo or not motivo.strip():
        raise RegraNegocioError("Informe o motivo obrigatório para cancelamento/estorno.")

    with get_transaction() as conn:
        venda = venda_repo.get_venda_for_update(venda_id, conn=conn)
        if venda is None:
            raise RegraNegocioError("Venda não encontrada.")
        if venda["status"] == "CANCELADA":
            raise RegraNegocioError("Esta venda já está cancelada.")
        if venda["tipo_origem"] == "OS":
            raise RegraNegocioError(
                "Vendas originadas de Ordem de Serviço faturada não podem ser estornadas por aqui "
                "para preservar a rastreabilidade da OS."
            )

        if venda["status"] == "CONCLUIDA":
            itens = venda_repo.list_venda_itens(venda_id, conn=conn)
            for item in itens:
                if item["tipo_item"] == "PECA" and item["peca_id"]:
                    estoque_service.registrar_movimentacao(
                        conn=conn,
                        peca_id=int(item["peca_id"]),
                        tipo="ESTORNO",
                        direcao="ENTRADA",
                        quantidade=int(item["quantidade"]),
                        origem_tipo="ESTORNO",
                        origem_id=venda_id,
                        usuario_id=usuario_id,
                        custo_unitario_entrada=Decimal(str(item["custo_unitario_momento"])),
                        motivo=f"Estorno Venda {venda['numero_venda']}: {motivo.strip()}",
                        data_movimento=date.today(),
                    )
            financeiro_service.estornar_financeiro_venda(
                conn=conn,
                venda_id=venda_id,
                numero_venda=venda["numero_venda"],
                usuario_id=usuario_id,
            )

        venda_repo.atualizar_status_venda(venda_id, "CANCELADA", conn=conn)
        registrar_auditoria(
            usuario_id,
            "VENDAS",
            "vendas",
            venda_id,
            "CANCELAR_VENDA",
            {"numero_venda": venda["numero_venda"], "motivo": motivo.strip()},
            conn=conn,
        )

    st.cache_data.clear()


def gerar_comprovante_texto(venda_id: int) -> str:
    """Gera comprovante imprimível em texto estruturado de uma venda."""
    v = venda_repo.get_venda_detalhada(venda_id)
    if v is None:
        return ""
    itens = venda_repo.list_venda_itens(venda_id)
    data_br = v["data_venda"].strftime("%d/%m/%Y") if hasattr(v["data_venda"], "strftime") else str(v["data_venda"])
    linhas = [
        "========================================================",
        "               OFICINA JM - MOTOS & PEÇAS               ",
        "                 COMPROVANTE DE VENDA                   ",
        "========================================================",
        f"Número:    {v['numero_venda']}   | Status: {v['status']}",
        f"Origem:    {v['tipo_origem']}" + (f" ({v['numero_os']})" if v["numero_os"] else ""),
        f"Data:      {data_br}",
        f"Cliente:   {v['cliente_nome']} ({v['cliente_doc'] or 'Doc não informado'})",
        f"Pagamento: {v['forma_pagamento']} ({v['parcelas']}x)",
        f"Atendente: {v['usuario_nome']}",
        "--------------------------------------------------------",
        "ITENS:",
    ]
    for it in itens:
        linhas.append(
            f"- [{it['tipo_item']}] {it['codigo']} - {it['item_nome']} | "
            f"{it['quantidade']} x R$ {float(it['preco_unitario_momento']):.2f} = "
            f"R$ {float(it['subtotal']):.2f}"
        )
    linhas.extend(
        [
            "--------------------------------------------------------",
            f"Valor Bruto:   R$ {float(v['valor_bruto']):.2f}",
            f"Desconto:      R$ {float(v['desconto']):.2f}",
            f"VALOR LÍQUIDO: R$ {float(v['valor_liquido']):.2f}",
            "========================================================",
        ]
    )
    return "\n".join(linhas)
