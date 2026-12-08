"""Regras de negócio do Módulo Financeiro (CP, CR, Fluxo de Caixa e Conciliação)."""

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import streamlit as st
from sqlalchemy.engine import Connection

from config.constants import (
    CAT_FIN_COMPRA_PECAS,
    CAT_FIN_OS_MISTO,
    CAT_FIN_SERVICOS_OS,
    CAT_FIN_VENDA_BALCAO,
    FORMAS_PAGAMENTO_AVISTA,
)
from config.db import get_transaction
from repositories import financeiro_repo
from services.auth_service import registrar_auditoria
from services.exceptions import RegraNegocioError


def _money(val: Decimal | float | int) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def dividir_parcelas(valor_total: Decimal, parcelas: int) -> list[Decimal]:
    """Divide valor_total em N parcelas ajustando eventual resto de centavos na última."""
    if parcelas <= 1:
        return [_money(valor_total)]
    base = (valor_total / Decimal(parcelas)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    lista = [base for _ in range(parcelas - 1)]
    ultima = _money(valor_total - sum(lista, Decimal("0.00")))
    lista.append(ultima)
    return lista


def sincronizar_vencidos() -> None:
    """Atualiza status para VENCIDA em títulos abertos com vencimento anterior a hoje."""
    with get_transaction() as conn:
        financeiro_repo.atualizar_titulos_vencidos(conn=conn)


def gerar_contas_pagar_compra(
    conn: Connection,
    *,
    compra_id: int,
    fornecedor_id: int,
    fornecedor_nome: str,
    numero_nf: str | None,
    data_emissao: date,
    forma_pagamento: str,
    parcelas: int,
    valor_total: Decimal,
    usuario_id: int,
    pagar_imediatamente: bool = False,
    conta_financeira_id: int | None = None,
) -> list[dict[str, Any]]:
    """Gera títulos em Contas a Pagar a partir do recebimento de uma Compra."""
    if valor_total <= 0:
        return []

    cat_id = financeiro_repo.get_categoria_financeira_id_by_nome(
        CAT_FIN_COMPRA_PECAS, "DESPESA", conn=conn
    )
    if cat_id is None:
        raise RegraNegocioError("Categoria financeira de Compra de Peças não encontrada.")

    valores = dividir_parcelas(valor_total, parcelas)
    nf_label = f" (NF {numero_nf})" if numero_nf else ""
    titulos: list[dict[str, Any]] = []

    for idx, val in enumerate(valores, start=1):
        liquidar_agora = pagar_imediatamente and parcelas == 1
        venc = data_emissao if liquidar_agora else data_emissao + timedelta(days=30 * idx)
        status = "PAGA" if liquidar_agora else ("VENCIDA" if venc < date.today() else "ABERTA")

        cp = financeiro_repo.create_conta_pagar(
            {
                "fornecedor_id": fornecedor_id,
                "compra_id": compra_id,
                "categoria_id": cat_id,
                "numero_parcela": f"{idx}/{parcelas}",
                "descricao": f"Compra #{compra_id}{nf_label} - {fornecedor_nome}",
                "data_emissao": data_emissao,
                "data_vencimento": venc,
                "data_pagamento": data_emissao if liquidar_agora else None,
                "valor_original": val,
                "valor_pago": val if liquidar_agora else Decimal("0.00"),
                "status": status,
                "usuario_id": usuario_id,
            },
            conn=conn,
        )
        titulos.append(cp)

        if liquidar_agora:
            conta_id = conta_financeira_id or financeiro_repo.get_conta_financeira_padrao(
                forma_pagamento, conn=conn
            )
            if conta_id is None:
                raise RegraNegocioError("Nenhuma conta financeira ativa encontrada.")
            financeiro_repo.create_movimentacao_financeira(
                {
                    "conta_financeira_id": conta_id,
                    "categoria_id": cat_id,
                    "tipo": "SAIDA",
                    "data_movimento": data_emissao,
                    "valor": val,
                    "forma_pagamento": forma_pagamento,
                    "origem_tipo": "CONTA_PAGAR",
                    "origem_id": cp["id"],
                    "descricao": f"Pgto {cp['descricao']} ({cp['numero_parcela']})",
                    "usuario_id": usuario_id,
                },
                conn=conn,
            )

    return titulos


def gerar_contas_receber_venda(
    conn: Connection,
    *,
    venda_id: int,
    numero_venda: str,
    cliente_id: int,
    cliente_nome: str,
    tipo_origem: str,
    os_id: int | None,
    tem_pecas: bool,
    tem_servicos: bool,
    data_venda: date,
    forma_pagamento: str,
    parcelas: int,
    valor_liquido: Decimal,
    usuario_id: int,
    conta_financeira_id: int | None = None,
) -> list[dict[str, Any]]:
    """
    Gera Contas a Receber e (quando à vista) liquida imediatamente no Fluxo de Caixa.
    Decisão #4: DINHEIRO/PIX/DEBITO liquidam na hora; CREDITO/CREDIARIO geram N parcelas ABERTA.
    """
    if valor_liquido <= 0:
        return []

    if tipo_origem == "BALCAO":
        cat_nome = CAT_FIN_VENDA_BALCAO
    elif tem_servicos and not tem_pecas:
        cat_nome = CAT_FIN_SERVICOS_OS
    else:
        cat_nome = CAT_FIN_OS_MISTO

    cat_id = financeiro_repo.get_categoria_financeira_id_by_nome(cat_nome, "RECEITA", conn=conn)
    if cat_id is None:
        raise RegraNegocioError("Categoria financeira de Receita não encontrada.")

    a_vista = forma_pagamento in FORMAS_PAGAMENTO_AVISTA
    n_parcelas = 1 if a_vista else max(1, int(parcelas))
    valores = dividir_parcelas(valor_liquido, n_parcelas)
    titulos: list[dict[str, Any]] = []

    for idx, val in enumerate(valores, start=1):
        venc = data_venda if a_vista else data_venda + timedelta(days=30 * idx)
        status = "RECEBIDA" if a_vista else ("VENCIDA" if venc < date.today() else "ABERTA")

        cr = financeiro_repo.create_conta_receber(
            {
                "cliente_id": cliente_id,
                "venda_id": venda_id,
                "os_id": os_id,
                "categoria_id": cat_id,
                "numero_parcela": f"{idx}/{n_parcelas}",
                "descricao": f"{numero_venda} ({tipo_origem}) - {cliente_nome}",
                "data_emissao": data_venda,
                "data_vencimento": venc,
                "data_recebimento": data_venda if a_vista else None,
                "valor_original": val,
                "valor_recebido": val if a_vista else Decimal("0.00"),
                "status": status,
                "usuario_id": usuario_id,
            },
            conn=conn,
        )
        titulos.append(cr)

        if a_vista:
            conta_id = conta_financeira_id or financeiro_repo.get_conta_financeira_padrao(
                forma_pagamento, conn=conn
            )
            if conta_id is None:
                raise RegraNegocioError("Nenhuma conta financeira ativa encontrada.")
            financeiro_repo.create_movimentacao_financeira(
                {
                    "conta_financeira_id": conta_id,
                    "categoria_id": cat_id,
                    "tipo": "ENTRADA",
                    "data_movimento": data_venda,
                    "valor": val,
                    "forma_pagamento": forma_pagamento,
                    "origem_tipo": "CONTA_RECEBER",
                    "origem_id": cr["id"],
                    "descricao": f"Rec. {cr['descricao']} ({cr['numero_parcela']})",
                    "usuario_id": usuario_id,
                },
                conn=conn,
            )

    return titulos


def estornar_financeiro_venda(
    conn: Connection,
    *,
    venda_id: int,
    numero_venda: str,
    usuario_id: int,
) -> None:
    """Cancela CR abertas da venda e gera estorno no caixa para parcelas já recebidas."""
    titulos = financeiro_repo.list_contas_receber_by_venda(venda_id, conn=conn)
    for cr in titulos:
        if cr["status"] == "CANCELADA":
            continue
        if cr["status"] in ("ABERTA", "VENCIDA"):
            financeiro_repo.cancelar_conta_receber(cr["id"], conn=conn)
        elif cr["status"] == "RECEBIDA":
            movs = financeiro_repo.list_movimentacoes_by_origem("CONTA_RECEBER", cr["id"], conn=conn)
            for mov in movs:
                if mov["conciliado"]:
                    raise RegraNegocioError(
                        f"Não é possível estornar {numero_venda}: o recebimento já foi conciliado "
                        f"(Movimentação #{mov['id']})."
                    )
                financeiro_repo.create_movimentacao_financeira(
                    {
                        "conta_financeira_id": mov["conta_financeira_id"],
                        "categoria_id": mov["categoria_id"],
                        "tipo": "SAIDA",
                        "data_movimento": date.today(),
                        "valor": mov["valor"],
                        "forma_pagamento": mov["forma_pagamento"],
                        "origem_tipo": "ESTORNO",
                        "origem_id": cr["id"],
                        "descricao": f"Estorno de venda {numero_venda} (CR #{cr['id']})",
                        "usuario_id": usuario_id,
                    },
                    conn=conn,
                )
            financeiro_repo.cancelar_conta_receber(cr["id"], conn=conn)


def registrar_despesa_avulsa(
    usuario_id: int,
    *,
    categoria_id: int,
    descricao: str,
    data_emissao: date,
    data_vencimento: date,
    valor: float,
    fornecedor_id: int | None = None,
    pagar_agora: bool = False,
    conta_financeira_id: int | None = None,
    forma_pagamento: str = "PIX",
) -> dict[str, Any]:
    if not descricao or not descricao.strip():
        raise RegraNegocioError("Informe a descrição da despesa.")
    if valor <= 0:
        raise RegraNegocioError("O valor da despesa deve ser maior que zero.")

    val_dec = _money(valor)
    status = "PAGA" if pagar_agora else ("VENCIDA" if data_vencimento < date.today() else "ABERTA")

    with get_transaction() as conn:
        cp = financeiro_repo.create_conta_pagar(
            {
                "fornecedor_id": fornecedor_id,
                "compra_id": None,
                "categoria_id": int(categoria_id),
                "numero_parcela": "1/1",
                "descricao": descricao.strip(),
                "data_emissao": data_emissao,
                "data_vencimento": data_vencimento,
                "data_pagamento": data_emissao if pagar_agora else None,
                "valor_original": val_dec,
                "valor_pago": val_dec if pagar_agora else Decimal("0.00"),
                "status": status,
                "usuario_id": usuario_id,
            },
            conn=conn,
        )

        if pagar_agora:
            conta_id = conta_financeira_id or financeiro_repo.get_conta_financeira_padrao(
                forma_pagamento, conn=conn
            )
            if conta_id is None:
                raise RegraNegocioError("Selecione uma conta financeira válida.")
            financeiro_repo.create_movimentacao_financeira(
                {
                    "conta_financeira_id": int(conta_id),
                    "categoria_id": int(categoria_id),
                    "tipo": "SAIDA",
                    "data_movimento": data_emissao,
                    "valor": val_dec,
                    "forma_pagamento": forma_pagamento,
                    "origem_tipo": "DESPESA_AVULSA",
                    "origem_id": cp["id"],
                    "descricao": f"Despesa: {descricao.strip()}",
                    "usuario_id": usuario_id,
                },
                conn=conn,
            )

        registrar_auditoria(
            usuario_id,
            "FINANCEIRO",
            "contas_pagar",
            cp["id"],
            "CRIAR_DESPESA",
            {"valor": str(val_dec), "paga": pagar_agora},
            conn=conn,
        )

    st.cache_data.clear()
    return cp


def registrar_pagamento_cp(
    usuario_id: int,
    *,
    cp_id: int,
    conta_financeira_id: int,
    forma_pagamento: str,
    data_pagamento: date,
    valor_pago: float | None = None,
) -> dict[str, Any]:
    with get_transaction() as conn:
        cp = financeiro_repo.get_conta_pagar_for_update(cp_id, conn=conn)
        if cp is None:
            raise RegraNegocioError("Título a pagar não encontrado.")
        if cp["status"] not in ("ABERTA", "VENCIDA"):
            raise RegraNegocioError(f"Título #{cp_id} não pode ser pago (status atual: {cp['status']}).")

        val_final = _money(valor_pago if valor_pago is not None else cp["valor_original"])
        if val_final <= 0:
            raise RegraNegocioError("O valor pago deve ser maior que zero.")

        cp_atualizado = financeiro_repo.liquidar_conta_pagar(
            cp_id=cp_id,
            data_pagamento=data_pagamento,
            valor_pago=val_final,
            conn=conn,
        )
        financeiro_repo.create_movimentacao_financeira(
            {
                "conta_financeira_id": int(conta_financeira_id),
                "categoria_id": cp["categoria_id"],
                "tipo": "SAIDA",
                "data_movimento": data_pagamento,
                "valor": val_final,
                "forma_pagamento": forma_pagamento,
                "origem_tipo": "CONTA_PAGAR",
                "origem_id": cp_id,
                "descricao": f"Pgto {cp['descricao']} ({cp['numero_parcela']})",
                "usuario_id": usuario_id,
            },
            conn=conn,
        )
        registrar_auditoria(
            usuario_id,
            "FINANCEIRO",
            "contas_pagar",
            cp_id,
            "LIQUIDAR_PAGAMENTO",
            {"valor_pago": str(val_final), "conta_id": conta_financeira_id},
            conn=conn,
        )

    st.cache_data.clear()
    return cp_atualizado


def registrar_recebimento_cr(
    usuario_id: int,
    *,
    cr_id: int,
    conta_financeira_id: int,
    forma_pagamento: str,
    data_recebimento: date,
    valor_recebido: float | None = None,
) -> dict[str, Any]:
    with get_transaction() as conn:
        cr = financeiro_repo.get_conta_receber_for_update(cr_id, conn=conn)
        if cr is None:
            raise RegraNegocioError("Título a receber não encontrado.")
        if cr["status"] not in ("ABERTA", "VENCIDA"):
            raise RegraNegocioError(f"Título #{cr_id} não pode ser recebido (status atual: {cr['status']}).")

        val_final = _money(valor_recebido if valor_recebido is not None else cr["valor_original"])
        if val_final <= 0:
            raise RegraNegocioError("O valor recebido deve ser maior que zero.")

        cr_atualizado = financeiro_repo.liquidar_conta_receber(
            cr_id=cr_id,
            data_recebimento=data_recebimento,
            valor_recebido=val_final,
            conn=conn,
        )
        financeiro_repo.create_movimentacao_financeira(
            {
                "conta_financeira_id": int(conta_financeira_id),
                "categoria_id": cr["categoria_id"],
                "tipo": "ENTRADA",
                "data_movimento": data_recebimento,
                "valor": val_final,
                "forma_pagamento": forma_pagamento,
                "origem_tipo": "CONTA_RECEBER",
                "origem_id": cr_id,
                "descricao": f"Rec. {cr['descricao']} ({cr['numero_parcela']})",
                "usuario_id": usuario_id,
            },
            conn=conn,
        )
        registrar_auditoria(
            usuario_id,
            "FINANCEIRO",
            "contas_receber",
            cr_id,
            "LIQUIDAR_RECEBIMENTO",
            {"valor_recebido": str(val_final), "conta_id": conta_financeira_id},
            conn=conn,
        )

    st.cache_data.clear()
    return cr_atualizado


def registrar_conciliacao(
    usuario_id: int,
    *,
    conta_financeira_id: int,
    data_inicio: date,
    data_fim: date,
    mov_ids: list[int],
    saldo_informado: float,
    observacao: str = "",
) -> dict[str, Any]:
    """
    Fecha lote de conciliação financeira (Decisão #7):
    compara saldo_sistema vs saldo_informado e trava os lançamentos conciliados.
    """
    if data_fim < data_inicio:
        raise RegraNegocioError("A data final deve ser igual ou posterior à data inicial.")
    if not mov_ids:
        raise RegraNegocioError("Selecione ao menos uma movimentação pendente para conciliar.")

    with get_transaction() as conn:
        saldo_sistema = financeiro_repo.get_saldo_conta_ate_data(
            conta_financeira_id=int(conta_financeira_id),
            data_limite=data_fim,
            conn=conn,
        )
        saldo_inf_dec = _money(saldo_informado)
        diferenca = _money(saldo_inf_dec - saldo_sistema)
        status = "CONCILIADO" if diferenca == Decimal("0.00") else "COM_DIVERGENCIA"

        if status == "COM_DIVERGENCIA" and not observacao.strip():
            raise RegraNegocioError(
                f"Há diferença de R$ {diferenca:.2f} entre o saldo informado e o saldo do sistema. "
                "Informe uma justificativa obrigatória para fechar a conciliação."
            )

        conc = financeiro_repo.create_conciliacao(
            {
                "conta_financeira_id": int(conta_financeira_id),
                "data_inicio": data_inicio,
                "data_fim": data_fim,
                "saldo_sistema": saldo_sistema,
                "saldo_informado": saldo_inf_dec,
                "diferenca": diferenca,
                "status": status,
                "observacao": observacao.strip() or None,
                "usuario_id": usuario_id,
            },
            conn=conn,
        )
        qtd_marcadas = financeiro_repo.marcar_movimentacoes_conciliadas(
            mov_ids=[int(m) for m in mov_ids],
            conciliacao_id=conc["id"],
            conn=conn,
        )
        if qtd_marcadas == 0:
            raise RegraNegocioError("Nenhuma movimentação pendente foi marcada na conciliação.")

        registrar_auditoria(
            usuario_id,
            "FINANCEIRO",
            "conciliacoes_financeiras",
            conc["id"],
            "FECHAR_CONCILIACAO",
            {
                "conta_id": conta_financeira_id,
                "qtd_lancamentos": qtd_marcadas,
                "diferenca": str(diferenca),
                "status": status,
            },
            conn=conn,
        )

    st.cache_data.clear()
    return {**conc, "qtd_lancamentos": qtd_marcadas}
