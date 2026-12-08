"""Regras de negócio e validações do Módulo Cadastro."""

from decimal import Decimal
from typing import Any

import streamlit as st
from sqlalchemy.exc import IntegrityError

from config.constants import MARGEM_MINIMA_ALERTA_PCT
from config.db import get_transaction
from repositories import cadastro_repo
from services.auth_service import registrar_auditoria
from services.exceptions import RegraNegocioError
from services.validators import validar_e_formatar_cpf_cnpj, validar_e_formatar_telefone


def _clean_opt(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def _handle_integrity_error(exc: IntegrityError, entidade: str) -> None:
    msg = str(exc.orig).lower() if exc.orig else str(exc).lower()
    if "unique" in msg or "duplicate key" in msg:
        raise RegraNegocioError(
            f"Já existe um registro em {entidade} com esse identificador único "
            "(CPF/CNPJ, placa, SKU ou nome)."
        ) from exc
    if "foreign key" in msg:
        raise RegraNegocioError(
            f"Não foi possível concluir a operação em {entidade} por vínculo referencial."
        ) from exc
    raise RegraNegocioError(f"Erro de integridade ao salvar {entidade}: {exc}") from exc


def calcular_margem_pct(preco_venda: float | Decimal, custo_medio: float | Decimal) -> float:
    preco = float(preco_venda)
    custo = float(custo_medio)
    if preco <= 0:
        return 0.0
    return round(((preco - custo) / preco) * 100.0, 2)


# ------------------------------------------------------------------------------
# CLIENTES
# ------------------------------------------------------------------------------


def salvar_cliente(
    usuario_id: int,
    nome: str,
    telefone: str,
    cpf_cnpj: str | None = None,
    email: str | None = None,
    endereco: str | None = None,
    observacoes: str | None = None,
    cliente_id: int | None = None,
    ativo: bool = True,
) -> dict[str, Any]:
    if not nome or not nome.strip():
        raise RegraNegocioError("O nome do cliente é obrigatório.")

    telefone_fmt = validar_e_formatar_telefone(telefone, obrigatorio=True)
    doc_fmt = validar_e_formatar_cpf_cnpj(cpf_cnpj, permitir_cnpj=True, obrigatorio=False)

    payload = {
        "nome": nome.strip(),
        "cpf_cnpj": doc_fmt,
        "telefone": telefone_fmt,
        "email": _clean_opt(email),
        "endereco": _clean_opt(endereco),
        "observacoes": _clean_opt(observacoes),
        "ativo": bool(ativo),
    }

    try:
        with get_transaction() as conn:
            if cliente_id is None:
                row = cadastro_repo.create_cliente(payload, conn=conn)
                acao = "CRIAR"
            else:
                row = cadastro_repo.update_cliente(cliente_id, payload, conn=conn)
                acao = "ATUALIZAR" if ativo else "INATIVAR"
            registrar_auditoria(
                usuario_id, "CADASTRO", "clientes", row["id"], acao, payload, conn=conn
            )
    except IntegrityError as exc:
        _handle_integrity_error(exc, "Clientes")

    st.cache_data.clear()
    return row


# ------------------------------------------------------------------------------
# MOTOS
# ------------------------------------------------------------------------------


def salvar_moto(
    usuario_id: int,
    cliente_id: int,
    placa: str,
    marca: str,
    modelo: str,
    ano: int | None = None,
    cilindrada: int | None = None,
    cor: str | None = None,
    km_atual: int = 0,
    moto_id: int | None = None,
    ativo: bool = True,
) -> dict[str, Any]:
    if not cliente_id:
        raise RegraNegocioError("Selecione o cliente proprietário da moto.")
    placa_norm = (placa or "").strip().upper().replace(" ", "")
    if len(placa_norm) < 7:
        raise RegraNegocioError("Informe uma placa válida (ex.: ABC1D23 ou ABC-1234).")
    if not marca or not marca.strip():
        raise RegraNegocioError("A marca da moto é obrigatória.")
    if not modelo or not modelo.strip():
        raise RegraNegocioError("O modelo da moto é obrigatório.")
    if km_atual < 0:
        raise RegraNegocioError("A quilometragem não pode ser negativa.")

    payload = {
        "cliente_id": int(cliente_id),
        "placa": placa_norm,
        "marca": marca.strip(),
        "modelo": modelo.strip(),
        "ano": int(ano) if ano else None,
        "cilindrada": int(cilindrada) if cilindrada else None,
        "cor": _clean_opt(cor),
        "km_atual": int(km_atual),
        "ativo": bool(ativo),
    }

    try:
        with get_transaction() as conn:
            if moto_id is None:
                row = cadastro_repo.create_moto(payload, conn=conn)
                acao = "CRIAR"
            else:
                row = cadastro_repo.update_moto(moto_id, payload, conn=conn)
                acao = "ATUALIZAR" if ativo else "INATIVAR"
            registrar_auditoria(
                usuario_id, "CADASTRO", "motos", row["id"], acao, payload, conn=conn
            )
    except IntegrityError as exc:
        _handle_integrity_error(exc, "Motos")

    st.cache_data.clear()
    return row


# ------------------------------------------------------------------------------
# FORNECEDORES
# ------------------------------------------------------------------------------


def salvar_fornecedor(
    usuario_id: int,
    razao_social: str,
    nome_fantasia: str | None = None,
    cnpj: str | None = None,
    telefone: str | None = None,
    email: str | None = None,
    endereco: str | None = None,
    fornecedor_id: int | None = None,
    ativo: bool = True,
) -> dict[str, Any]:
    if not razao_social or not razao_social.strip():
        raise RegraNegocioError("A razão social do fornecedor é obrigatória.")

    cnpj_fmt = validar_e_formatar_cpf_cnpj(cnpj, somente_cnpj=True, obrigatorio=False)
    telefone_fmt = validar_e_formatar_telefone(telefone, obrigatorio=False)

    payload = {
        "razao_social": razao_social.strip(),
        "nome_fantasia": _clean_opt(nome_fantasia),
        "cnpj": cnpj_fmt,
        "telefone": telefone_fmt,
        "email": _clean_opt(email),
        "endereco": _clean_opt(endereco),
        "ativo": bool(ativo),
    }

    try:
        with get_transaction() as conn:
            if fornecedor_id is None:
                row = cadastro_repo.create_fornecedor(payload, conn=conn)
                acao = "CRIAR"
            else:
                row = cadastro_repo.update_fornecedor(fornecedor_id, payload, conn=conn)
                acao = "ATUALIZAR" if ativo else "INATIVAR"
            registrar_auditoria(
                usuario_id, "CADASTRO", "fornecedores", row["id"], acao, payload, conn=conn
            )
    except IntegrityError as exc:
        _handle_integrity_error(exc, "Fornecedores")

    st.cache_data.clear()
    return row


# ------------------------------------------------------------------------------
# PEÇAS
# ------------------------------------------------------------------------------


def salvar_peca(
    usuario_id: int,
    sku: str,
    nome: str,
    categoria_id: int,
    preco_venda: float,
    estoque_minimo: int = 5,
    marca: str | None = None,
    localizacao_estoque: str = "GERAL",
    unidade: str = "UN",
    custo_medio_inicial: float = 0.0,
    peca_id: int | None = None,
    ativo: bool = True,
) -> tuple[dict[str, Any], str | None]:
    """Cria ou atualiza peça e retorna (registro, alerta_margem_opcional)."""
    sku_norm = (sku or "").strip().upper()
    if not sku_norm:
        raise RegraNegocioError("O código SKU da peça é obrigatório.")
    if not nome or not nome.strip():
        raise RegraNegocioError("O nome da peça é obrigatório.")
    if not categoria_id:
        raise RegraNegocioError("Selecione a categoria da peça.")
    if preco_venda < 0 or custo_medio_inicial < 0:
        raise RegraNegocioError("Preços e custos não podem ser negativos.")
    if estoque_minimo < 0:
        raise RegraNegocioError("O estoque mínimo não pode ser negativo.")

    payload = {
        "sku": sku_norm,
        "nome": nome.strip(),
        "categoria_id": int(categoria_id),
        "marca": _clean_opt(marca),
        "localizacao_estoque": (localizacao_estoque or "GERAL").strip().upper(),
        "unidade": (unidade or "UN").strip().upper(),
        "custo_medio": Decimal(str(round(custo_medio_inicial, 2))),
        "preco_venda": Decimal(str(round(preco_venda, 2))),
        "estoque_minimo": int(estoque_minimo),
        "ativo": bool(ativo),
    }

    try:
        with get_transaction() as conn:
            if peca_id is None:
                row = cadastro_repo.create_peca(payload, conn=conn)
                acao = "CRIAR"
            else:
                row = cadastro_repo.update_peca(peca_id, payload, conn=conn)
                acao = "ATUALIZAR" if ativo else "INATIVAR"
            registrar_auditoria(
                usuario_id, "CADASTRO", "pecas", row["id"], acao, payload, conn=conn
            )
    except IntegrityError as exc:
        _handle_integrity_error(exc, "Peças")

    st.cache_data.clear()

    alerta = None
    custo_ref = float(row["custo_medio"])
    preco_ref = float(row["preco_venda"])
    if custo_ref > 0:
        margem = calcular_margem_pct(preco_ref, custo_ref)
        if margem < MARGEM_MINIMA_ALERTA_PCT:
            alerta = (
                f"Atenção de rentabilidade: a margem atual da peça '{row['nome']}' é de "
                f"{margem:.1f}% (abaixo do piso recomendado de {MARGEM_MINIMA_ALERTA_PCT:.0f}%)."
            )
    return row, alerta


# ------------------------------------------------------------------------------
# SERVIÇOS
# ------------------------------------------------------------------------------


def salvar_servico(
    usuario_id: int,
    nome: str,
    categoria_id: int,
    preco_padrao: float,
    tempo_estimado_min: int = 60,
    descricao: str | None = None,
    servico_id: int | None = None,
    ativo: bool = True,
) -> dict[str, Any]:
    if not nome or not nome.strip():
        raise RegraNegocioError("O nome do serviço é obrigatório.")
    if not categoria_id:
        raise RegraNegocioError("Selecione a categoria do serviço.")
    if preco_padrao < 0:
        raise RegraNegocioError("O preço padrão do serviço não pode ser negativo.")
    if tempo_estimado_min <= 0:
        raise RegraNegocioError("O tempo estimado deve ser maior que zero.")

    payload = {
        "nome": nome.strip(),
        "categoria_id": int(categoria_id),
        "descricao": _clean_opt(descricao),
        "preco_padrao": Decimal(str(round(preco_padrao, 2))),
        "tempo_estimado_min": int(tempo_estimado_min),
        "ativo": bool(ativo),
    }

    try:
        with get_transaction() as conn:
            if servico_id is None:
                row = cadastro_repo.create_servico(payload, conn=conn)
                acao = "CRIAR"
            else:
                row = cadastro_repo.update_servico(servico_id, payload, conn=conn)
                acao = "ATUALIZAR" if ativo else "INATIVAR"
            registrar_auditoria(
                usuario_id, "CADASTRO", "servicos", row["id"], acao, payload, conn=conn
            )
    except IntegrityError as exc:
        _handle_integrity_error(exc, "Serviços")

    st.cache_data.clear()
    return row


# ------------------------------------------------------------------------------
# MECÂNICOS, CONTAS E CATEGORIAS
# ------------------------------------------------------------------------------


def salvar_mecanico(
    usuario_id: int,
    nome: str,
    telefone: str | None = None,
    especialidade: str | None = None,
    comissao_pct: float = 0.0,
    mecanico_id: int | None = None,
    ativo: bool = True,
) -> dict[str, Any]:
    if not nome or not nome.strip():
        raise RegraNegocioError("O nome do mecânico é obrigatório.")
    if comissao_pct < 0 or comissao_pct > 100:
        raise RegraNegocioError("A comissão deve estar entre 0% e 100%.")

    telefone_fmt = validar_e_formatar_telefone(telefone, obrigatorio=False)

    payload = {
        "nome": nome.strip(),
        "telefone": telefone_fmt,
        "especialidade": _clean_opt(especialidade),
        "comissao_pct": Decimal(str(round(comissao_pct, 2))),
        "ativo": bool(ativo),
    }

    with get_transaction() as conn:
        if mecanico_id is None:
            row = cadastro_repo.create_mecanico(payload, conn=conn)
            acao = "CRIAR"
        else:
            row = cadastro_repo.update_mecanico(mecanico_id, payload, conn=conn)
            acao = "ATUALIZAR" if ativo else "INATIVAR"
        registrar_auditoria(
            usuario_id, "CADASTRO", "mecanicos", row["id"], acao, payload, conn=conn
        )

    st.cache_data.clear()
    return row


def criar_conta_financeira(
    usuario_id: int, nome: str, tipo: str, saldo_inicial: float = 0.0
) -> dict[str, Any]:
    if not nome or not nome.strip():
        raise RegraNegocioError("O nome da conta financeira é obrigatório.")
    if tipo not in ("CAIXA", "BANCO"):
        raise RegraNegocioError("Tipo de conta inválido (use CAIXA ou BANCO).")

    payload = {
        "nome": nome.strip(),
        "tipo": tipo,
        "saldo_inicial": Decimal(str(round(saldo_inicial, 2))),
    }
    try:
        with get_transaction() as conn:
            row = cadastro_repo.create_conta_financeira(payload, conn=conn)
            registrar_auditoria(
                usuario_id, "CADASTRO", "contas_financeiras", row["id"], "CRIAR", payload, conn=conn
            )
    except IntegrityError as exc:
        _handle_integrity_error(exc, "Contas Financeiras")

    st.cache_data.clear()
    return row


def criar_categoria_financeira(usuario_id: int, nome: str, tipo: str) -> dict[str, Any]:
    if not nome or not nome.strip():
        raise RegraNegocioError("O nome da categoria financeira é obrigatório.")
    if tipo not in ("RECEITA", "DESPESA"):
        raise RegraNegocioError("Tipo inválido (use RECEITA ou DESPESA).")
    try:
        with get_transaction() as conn:
            row = cadastro_repo.create_categoria_financeira(nome.strip(), tipo, conn=conn)
            registrar_auditoria(
                usuario_id,
                "CADASTRO",
                "categorias_financeiras",
                row["id"],
                "CRIAR",
                {"nome": nome.strip(), "tipo": tipo},
                conn=conn,
            )
    except IntegrityError as exc:
        _handle_integrity_error(exc, "Categorias Financeiras")

    st.cache_data.clear()
    return row


def criar_categoria_item(usuario_id: int, nome: str, tipo: str) -> dict[str, Any]:
    if not nome or not nome.strip():
        raise RegraNegocioError("O nome da categoria é obrigatório.")
    if tipo not in ("PECA", "SERVICO"):
        raise RegraNegocioError("Tipo inválido (use PECA ou SERVICO).")
    try:
        with get_transaction() as conn:
            row = cadastro_repo.create_categoria_item(nome.strip(), tipo, conn=conn)
            registrar_auditoria(
                usuario_id,
                "CADASTRO",
                "categorias_item",
                row["id"],
                "CRIAR",
                {"nome": nome.strip(), "tipo": tipo},
                conn=conn,
            )
    except IntegrityError as exc:
        _handle_integrity_error(exc, "Categorias de Itens")

    st.cache_data.clear()
    return row
