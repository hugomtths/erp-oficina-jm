"""Regras de negócio integradas do Módulo Operacional (Ordens de Serviço de Motos)."""

from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import streamlit as st

from config.constants import OS_TRANSICOES_VALIDAS, PRAZO_GARANTIA_DIAS
from config.db import get_transaction
from repositories import cadastro_repo, estoque_repo, os_repo
from services import auth_service, estoque_service, venda_service
from services.auth_service import registrar_auditoria
from services.exceptions import RegraNegocioError


def _money(val: Decimal | float | int) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _as_datetime(val: datetime | date | None) -> datetime:
    if val is None:
        return datetime.now(timezone.utc)
    if isinstance(val, datetime):
        return val if val.tzinfo else val.replace(tzinfo=timezone.utc)
    return datetime(val.year, val.month, val.day, 12, 0, tzinfo=timezone.utc)


def abrir_os(
    usuario_id: int,
    *,
    cliente_id: int,
    moto_id: int,
    mecanico_id: int | None,
    km_entrada: int,
    problema_relatado: str,
    diagnostico: str | None = None,
    data_abertura: datetime | date | None = None,
    eh_garantia: bool = False,
    os_origem_garantia_id: int | None = None,
) -> dict[str, Any]:
    """Abre uma nova Ordem de Serviço validando cliente/moto e regra de garantia 90 dias."""
    if not cliente_id or not moto_id:
        raise RegraNegocioError("Selecione o cliente e a moto para abrir a OS.")
    if not problema_relatado or not problema_relatado.strip():
        raise RegraNegocioError("Descreva o problema relatado pelo cliente.")
    if km_entrada < 0:
        raise RegraNegocioError("A quilometragem de entrada não pode ser negativa.")

    dt_abertura = _as_datetime(data_abertura)

    with get_transaction() as conn:
        motos = cadastro_repo.list_motos(somente_ativos=False, cliente_id=int(cliente_id), conn=conn)
        if not any(m["id"] == int(moto_id) for m in motos):
            raise RegraNegocioError("A moto selecionada não pertence ao cliente informado.")

        if eh_garantia:
            if not os_origem_garantia_id:
                raise RegraNegocioError("OS de garantia exige o vínculo com a OS de origem.")
            orig = os_repo.get_os_detalhada(int(os_origem_garantia_id), conn=conn)
            if orig is None:
                raise RegraNegocioError("OS de origem da garantia não encontrada.")
            if orig["status"] not in ("CONCLUIDA", "FATURADA"):
                raise RegraNegocioError(
                    "Somente OS concluídas ou faturadas podem gerar retorno em garantia."
                )
            if orig["moto_id"] != int(moto_id):
                raise RegraNegocioError("A OS de garantia deve ser para a mesma motocicleta da OS original.")
            dt_ref = orig["data_conclusao"] or orig["data_abertura"]
            if dt_ref:
                dt_ref_aware = dt_ref if dt_ref.tzinfo else dt_ref.replace(tzinfo=timezone.utc)
                dias = (dt_abertura - dt_ref_aware).days
                if dias > PRAZO_GARANTIA_DIAS:
                    raise RegraNegocioError(
                        f"Prazo de garantia expirado: passaram-se {dias} dias "
                        f"(limite padrão: {PRAZO_GARANTIA_DIAS} dias)."
                    )
        else:
            os_origem_garantia_id = None

        numero_os = os_repo.gerar_proximo_numero_os(conn=conn)
        os_row = os_repo.create_os(
            {
                "numero_os": numero_os,
                "cliente_id": int(cliente_id),
                "moto_id": int(moto_id),
                "mecanico_id": int(mecanico_id) if mecanico_id else None,
                "data_abertura": dt_abertura,
                "km_entrada": int(km_entrada),
                "problema_relatado": problema_relatado.strip(),
                "diagnostico": (diagnostico or "").strip() or None,
                "eh_garantia": bool(eh_garantia),
                "os_origem_garantia_id": int(os_origem_garantia_id) if os_origem_garantia_id else None,
                "usuario_id": usuario_id,
            },
            conn=conn,
        )

        os_repo.atualizar_km_moto_se_maior(int(moto_id), int(km_entrada), conn=conn)
        os_repo.insert_historico_status(
            os_id=os_row["id"],
            status_anterior=None,
            status_novo="ABERTA",
            observacao="Abertura da Ordem de Serviço" + (" (Retorno/Garantia)" if eh_garantia else ""),
            usuario_id=usuario_id,
            data_evento=dt_abertura,
            conn=conn,
        )
        registrar_auditoria(
            usuario_id,
            "OPERACIONAL",
            "ordens_servico",
            os_row["id"],
            "ABRIR_OS",
            {"numero_os": numero_os, "eh_garantia": eh_garantia},
            conn=conn,
        )

    st.cache_data.clear()
    return os_row


def atualizar_cabecalho_os(
    usuario_id: int,
    perfil_usuario: str,
    *,
    os_id: int,
    mecanico_id: int | None,
    diagnostico: str | None,
    desconto: float,
    justificativa_desconto: str | None,
) -> dict[str, Any]:
    with get_transaction() as conn:
        os_row = os_repo.get_os_for_update(os_id, conn=conn)
        if os_row is None:
            raise RegraNegocioError("OS não encontrada.")
        if os_row["status"] in ("FATURADA", "CANCELADA"):
            raise RegraNegocioError(f"OS com status {os_row['status']} não pode ser editada.")

        valor_bruto = _money(Decimal(str(os_row["valor_servicos"])) + Decimal(str(os_row["valor_pecas"])))
        desconto_dec = _money(desconto)
        venda_service.validar_desconto(valor_bruto, desconto_dec, perfil_usuario, justificativa_desconto)

        os_repo.update_os_cabecalho(
            os_id=os_id,
            mecanico_id=int(mecanico_id) if mecanico_id else None,
            diagnostico=(diagnostico or "").strip() or None,
            desconto=desconto_dec,
            justificativa_desconto=(justificativa_desconto or "").strip() or None,
            conn=conn,
        )
        totais = os_repo.recalcular_totais_os(os_id, conn=conn)
        registrar_auditoria(
            usuario_id,
            "OPERACIONAL",
            "ordens_servico",
            os_id,
            "ATUALIZAR_OS",
            {"desconto": str(desconto_dec), "valor_total": str(totais["valor_total"])},
            conn=conn,
        )

    st.cache_data.clear()
    return totais


def adicionar_servico_os(
    usuario_id: int,
    *,
    os_id: int,
    servico_id: int,
    quantidade: int = 1,
    valor_unitario: float | None = None,
) -> dict[str, Any]:
    if quantidade <= 0:
        raise RegraNegocioError("A quantidade do serviço deve ser maior que zero.")

    with get_transaction() as conn:
        os_row = os_repo.get_os_for_update(os_id, conn=conn)
        if os_row is None:
            raise RegraNegocioError("OS não encontrada.")
        if os_row["status"] in ("CONCLUIDA", "FATURADA", "CANCELADA"):
            raise RegraNegocioError(f"Não é possível adicionar serviços em OS com status {os_row['status']}.")

        servicos = cadastro_repo.list_servicos(somente_ativos=False, conn=conn)
        serv = next((s for s in servicos if s["id"] == int(servico_id)), None)
        if serv is None:
            raise RegraNegocioError("Serviço não encontrado.")

        val_unit = _money(
            0.0 if (os_row["eh_garantia"] and valor_unitario is None)
            else (valor_unitario if valor_unitario is not None else serv["preco_padrao"])
        )
        if val_unit < 0:
            raise RegraNegocioError("Valor unitário do serviço não pode ser negativo.")
        if val_unit == Decimal("0.00") and not os_row["eh_garantia"]:
            raise RegraNegocioError("Mão de obra zerada só é permitida em OS de Garantia.")

        subtotal = _money(Decimal(quantidade) * val_unit)
        item = os_repo.add_os_servico(
            {
                "os_id": os_id,
                "servico_id": int(servico_id),
                "quantidade": int(quantidade),
                "valor_unitario_momento": val_unit,
                "subtotal": subtotal,
            },
            conn=conn,
        )
        os_repo.recalcular_totais_os(os_id, conn=conn)
        registrar_auditoria(
            usuario_id,
            "OPERACIONAL",
            "os_servicos",
            item["id"],
            "ADICIONAR_SERVICO",
            {"os_id": os_id, "servico": serv["nome"], "subtotal": str(subtotal)},
            conn=conn,
        )

    st.cache_data.clear()
    return item


def remover_servico_os(usuario_id: int, *, os_id: int, item_id: int) -> None:
    with get_transaction() as conn:
        os_row = os_repo.get_os_for_update(os_id, conn=conn)
        if os_row is None:
            raise RegraNegocioError("OS não encontrada.")
        if os_row["status"] in ("CONCLUIDA", "FATURADA", "CANCELADA"):
            raise RegraNegocioError(f"Não é possível remover serviços em OS {os_row['status']}.")
        os_repo.delete_os_servico(item_id, os_id, conn=conn)
        os_repo.recalcular_totais_os(os_id, conn=conn)
        registrar_auditoria(
            usuario_id, "OPERACIONAL", "os_servicos", item_id, "REMOVER_SERVICO", {"os_id": os_id}, conn=conn
        )
    st.cache_data.clear()


def adicionar_peca_os(
    usuario_id: int,
    *,
    os_id: int,
    peca_id: int,
    quantidade: int,
    preco_unitario: float | None = None,
    data_movimento: date | None = None,
) -> tuple[dict[str, Any], str | None]:
    """
    Adiciona peça à OS (Decisão #2):
    - Em ABERTA/ORCAMENTO/APROVADA: consulta saldo (alerta se baixo), sem baixar ainda;
    - Em EM_EXECUCAO: baixa imediatamente no estoque (`SAIDA_OS`).
    """
    if quantidade <= 0:
        raise RegraNegocioError("A quantidade da peça deve ser maior que zero.")

    aviso_saldo = None
    with get_transaction() as conn:
        os_row = os_repo.get_os_for_update(os_id, conn=conn)
        if os_row is None:
            raise RegraNegocioError("OS não encontrada.")
        if os_row["status"] in ("CONCLUIDA", "FATURADA", "CANCELADA"):
            raise RegraNegocioError(f"Não é possível adicionar peças em OS com status {os_row['status']}.")

        peca = estoque_repo.lock_peca_for_update(int(peca_id), conn=conn)
        if peca is None:
            raise RegraNegocioError("Peça não encontrada.")

        ja_em_execucao = os_row["status"] == "EM_EXECUCAO"
        preco_unit = _money(
            0.0 if (os_row["eh_garantia"] and preco_unitario is None)
            else (preco_unitario if preco_unitario is not None else peca["preco_venda"])
        )
        custo_unit = _money(peca["custo_medio"])
        subtotal = _money(Decimal(quantidade) * preco_unit)

        if ja_em_execucao:
            estoque_service.registrar_movimentacao(
                conn=conn,
                peca_id=int(peca_id),
                tipo="SAIDA_OS",
                direcao="SAIDA",
                quantidade=int(quantidade),
                origem_tipo="OS",
                origem_id=os_id,
                usuario_id=usuario_id,
                motivo=f"Consumo na {os_row['numero_os']}",
                data_movimento=data_movimento or date.today(),
            )
        elif int(peca["estoque_atual"]) < quantidade:
            aviso_saldo = (
                f"Aviso de orçamento: saldo atual de '{peca['nome']}' é {peca['estoque_atual']} "
                f"(menor que {quantidade}). Será necessário repor estoque antes de iniciar execução."
            )

        item = os_repo.add_os_peca(
            {
                "os_id": os_id,
                "peca_id": int(peca_id),
                "quantidade": int(quantidade),
                "preco_unitario_momento": preco_unit,
                "custo_unitario_momento": custo_unit,
                "subtotal": subtotal,
                "baixado_estoque": ja_em_execucao,
            },
            conn=conn,
        )
        os_repo.recalcular_totais_os(os_id, conn=conn)
        registrar_auditoria(
            usuario_id,
            "OPERACIONAL",
            "os_pecas",
            item["id"],
            "ADICIONAR_PECA",
            {"os_id": os_id, "peca_id": peca_id, "quantidade": quantidade, "baixado": ja_em_execucao},
            conn=conn,
        )

    st.cache_data.clear()
    return item, aviso_saldo


def remover_peca_os(usuario_id: int, *, os_id: int, item_id: int) -> None:
    with get_transaction() as conn:
        os_row = os_repo.get_os_for_update(os_id, conn=conn)
        if os_row is None:
            raise RegraNegocioError("OS não encontrada.")
        if os_row["status"] in ("CONCLUIDA", "FATURADA", "CANCELADA"):
            raise RegraNegocioError(f"Não é possível remover peças em OS {os_row['status']}.")

        item = os_repo.get_os_peca(item_id, os_id, conn=conn)
        if item is None:
            raise RegraNegocioError("Item de peça da OS não encontrado.")

        if item["baixado_estoque"]:
            estoque_service.registrar_movimentacao(
                conn=conn,
                peca_id=int(item["peca_id"]),
                tipo="ESTORNO",
                direcao="ENTRADA",
                quantidade=int(item["quantidade"]),
                origem_tipo="ESTORNO",
                origem_id=os_id,
                usuario_id=usuario_id,
                custo_unitario_entrada=Decimal(str(item["custo_unitario_momento"])),
                motivo=f"Remoção de peça da {os_row['numero_os']}",
                data_movimento=date.today(),
            )

        os_repo.delete_os_peca(item_id, os_id, conn=conn)
        os_repo.recalcular_totais_os(os_id, conn=conn)
        registrar_auditoria(
            usuario_id, "OPERACIONAL", "os_pecas", item_id, "REMOVER_PECA", {"os_id": os_id}, conn=conn
        )

    st.cache_data.clear()


def alterar_status_os(
    usuario_id: int,
    *,
    os_id: int,
    novo_status: str,
    observacao: str = "",
    data_evento: datetime | date | None = None,
) -> None:
    """
    Executa transição controlada da máquina de estados da OS:
    - Grava `os_historico_status`;
    - Ao entrar em `EM_EXECUCAO`: baixa peças pendentes no Estoque (`SAIDA_OS`);
    - Ao ir para `CANCELADA`: estorna peças já baixadas no Estoque (`ESTORNO`).
    """
    if novo_status == "FATURADA":
        raise RegraNegocioError("Use a ação específica 'Faturar OS' para encerrar e gerar o financeiro.")

    dt_ev = _as_datetime(data_evento)

    with get_transaction() as conn:
        os_row = os_repo.get_os_for_update(os_id, conn=conn)
        if os_row is None:
            raise RegraNegocioError("OS não encontrada.")

        atual = os_row["status"]
        validos = OS_TRANSICOES_VALIDAS.get(atual, ())
        if novo_status not in validos:
            raise RegraNegocioError(
                f"Transição inválida: não é permitido ir de '{atual}' para '{novo_status}'."
            )

        if novo_status == "EM_EXECUCAO":
            if not os_row["mecanico_id"]:
                raise RegraNegocioError("Atribua um mecânico responsável antes de iniciar a execução da OS.")
            pecas = os_repo.list_os_pecas(os_id, conn=conn)
            for p in pecas:
                if not p["baixado_estoque"]:
                    estoque_service.registrar_movimentacao(
                        conn=conn,
                        peca_id=int(p["peca_id"]),
                        tipo="SAIDA_OS",
                        direcao="SAIDA",
                        quantidade=int(p["quantidade"]),
                        origem_tipo="OS",
                        origem_id=os_id,
                        usuario_id=usuario_id,
                        motivo=f"Início de execução {os_row['numero_os']}",
                        data_movimento=dt_ev.date(),
                    )
                    os_repo.marcar_os_peca_baixada(int(p["id"]), True, conn=conn)

        elif novo_status == "CANCELADA":
            if not observacao.strip():
                raise RegraNegocioError("Informe o motivo obrigatório para cancelar a OS.")
            pecas = os_repo.list_os_pecas(os_id, conn=conn)
            for p in pecas:
                if p["baixado_estoque"]:
                    estoque_service.registrar_movimentacao(
                        conn=conn,
                        peca_id=int(p["peca_id"]),
                        tipo="ESTORNO",
                        direcao="ENTRADA",
                        quantidade=int(p["quantidade"]),
                        origem_tipo="ESTORNO",
                        origem_id=os_id,
                        usuario_id=usuario_id,
                        custo_unitario_entrada=Decimal(str(p["custo_unitario_momento"])),
                        motivo=f"Cancelamento {os_row['numero_os']}: {observacao.strip()}",
                        data_movimento=dt_ev.date(),
                    )
                    os_repo.marcar_os_peca_baixada(int(p["id"]), False, conn=conn)

        os_repo.update_status_os(os_id, novo_status, dt_ev, conn=conn)
        os_repo.insert_historico_status(
            os_id=os_id,
            status_anterior=atual,
            status_novo=novo_status,
            observacao=observacao.strip() or None,
            usuario_id=usuario_id,
            data_evento=dt_ev,
            conn=conn,
        )
        registrar_auditoria(
            usuario_id,
            "OPERACIONAL",
            "ordens_servico",
            os_id,
            f"STATUS_{novo_status}",
            {"de": atual, "para": novo_status, "observacao": observacao.strip()},
            conn=conn,
        )

    st.cache_data.clear()


def faturar_os(
    usuario_id: int,
    perfil_usuario: str,
    *,
    os_id: int,
    data_faturamento: date,
    forma_pagamento: str,
    parcelas: int = 1,
    conta_financeira_id: int | None = None,
) -> dict[str, Any]:
    """
    Fatura uma OS CONCLUIDA de forma atômica:
    1. Valida permissão (`ADMIN` ou `ATENDENTE`);
    2. Gera registro unificado em `vendas` (tipo_origem='OS') + `venda_itens` + Financeiro (CR/Caixa);
    3. Atualiza status da OS para `FATURADA` e registra em `os_historico_status` e `audit_logs`.
    """
    if not auth_service.has_permission(perfil_usuario, "os_faturar"):
        raise RegraNegocioError("Apenas ADMIN ou ATENDENTE podem faturar Ordens de Serviço.")

    dt_ev = _as_datetime(data_faturamento)

    with get_transaction() as conn:
        os_row = os_repo.get_os_for_update(os_id, conn=conn)
        if os_row is None:
            raise RegraNegocioError("OS não encontrada.")
        if os_row["status"] != "CONCLUIDA":
            raise RegraNegocioError(
                f"Apenas OS com status CONCLUIDA podem ser faturadas (atual: {os_row['status']})."
            )

        os_pecas = os_repo.list_os_pecas(os_id, conn=conn)
        os_servicos = os_repo.list_os_servicos(os_id, conn=conn)
        if not os_pecas and not os_servicos:
            raise RegraNegocioError("A OS não possui nenhum serviço ou peça lançada para faturamento.")

        # Segurança extra: se alguma peça não tiver sido baixada ainda, baixa agora
        for p in os_pecas:
            if not p["baixado_estoque"]:
                estoque_service.registrar_movimentacao(
                    conn=conn,
                    peca_id=int(p["peca_id"]),
                    tipo="SAIDA_OS",
                    direcao="SAIDA",
                    quantidade=int(p["quantidade"]),
                    origem_tipo="OS",
                    origem_id=os_id,
                    usuario_id=usuario_id,
                    motivo=f"Faturamento {os_row['numero_os']}",
                    data_movimento=data_faturamento,
                )
                os_repo.marcar_os_peca_baixada(int(p["id"]), True, conn=conn)

        venda = venda_service.criar_venda_de_os(
            conn=conn,
            os_row=os_row,
            os_pecas=os_pecas,
            os_servicos=os_servicos,
            data_faturamento=data_faturamento,
            forma_pagamento=forma_pagamento,
            parcelas=parcelas,
            usuario_id=usuario_id,
            conta_financeira_id=conta_financeira_id,
        )

        os_repo.update_status_os(os_id, "FATURADA", dt_ev, conn=conn)
        os_repo.insert_historico_status(
            os_id=os_id,
            status_anterior="CONCLUIDA",
            status_novo="FATURADA",
            observacao=f"Faturada via {venda['numero_venda']} ({forma_pagamento} {parcelas}x)",
            usuario_id=usuario_id,
            data_evento=dt_ev,
            conn=conn,
        )
        registrar_auditoria(
            usuario_id,
            "OPERACIONAL",
            "ordens_servico",
            os_id,
            "FATURAR_OS",
            {"numero_os": os_row["numero_os"], "numero_venda": venda["numero_venda"]},
            conn=conn,
        )

    st.cache_data.clear()
    return venda


def gerar_comprovante_os_texto(os_id: int) -> str:
    """Gera comprovante imprimível da Ordem de Serviço."""
    o = os_repo.get_os_detalhada(os_id)
    if o is None:
        return ""
    servs = os_repo.list_os_servicos(os_id)
    pecas = os_repo.list_os_pecas(os_id)

    abertura_br = (
        o["data_abertura"].strftime("%d/%m/%Y %H:%M")
        if hasattr(o["data_abertura"], "strftime")
        else str(o["data_abertura"])
    )
    linhas = [
        "========================================================",
        "               OFICINA JM - MOTOS & PEÇAS               ",
        "                   ORDEM DE SERVIÇO                     ",
        "========================================================",
        f"OS:        {o['numero_os']}  | Status: {o['status']}" + (" [GARANTIA]" if o["eh_garantia"] else ""),
        f"Abertura:  {abertura_br}",
        f"Cliente:   {o['cliente_nome']} | Tel: {o['cliente_telefone']}",
        f"Moto:      {o['marca']} {o['modelo']} ({o['ano'] or '-'}) | Placa: {o['placa']} | KM: {o['km_entrada']}",
        f"Mecânico:  {o['mecanico_nome'] or 'Não atribuído'}",
        f"Relato:    {o['problema_relatado']}",
        f"Diagnóst.: {o['diagnostico'] or '-'}",
        "--------------------------------------------------------",
        "SERVIÇOS (MÃO DE OBRA):",
    ]
    if servs:
        for s in servs:
            linhas.append(
                f"- {s['servico_nome']} | {s['quantidade']} x R$ {float(s['valor_unitario_momento']):.2f} = "
                f"R$ {float(s['subtotal']):.2f}"
            )
    else:
        linhas.append("- Nenhum serviço lançado")

    linhas.append("--------------------------------------------------------")
    linhas.append("PEÇAS APLICADAS:")
    if pecas:
        for p in pecas:
            linhas.append(
                f"- {p['sku']} - {p['peca_nome']} | {p['quantidade']} x R$ {float(p['preco_unitario_momento']):.2f} = "
                f"R$ {float(p['subtotal']):.2f}"
            )
    else:
        linhas.append("- Nenhuma peça aplicada")

    linhas.extend(
        [
            "--------------------------------------------------------",
            f"Total Serviços: R$ {float(o['valor_servicos']):.2f}",
            f"Total Peças:    R$ {float(o['valor_pecas']):.2f}",
            f"Desconto:       R$ {float(o['desconto']):.2f}",
            f"TOTAL DA OS:    R$ {float(o['valor_total']):.2f}",
            f"Venda / Fatura: {o['numero_venda'] or 'Ainda não faturada'}",
            "========================================================",
        ]
    )
    return "\n".join(linhas)
