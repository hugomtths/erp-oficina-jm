"""Validadores e formatadores com máscara padrão BR (CPF, CNPJ e Telefone)."""

import re

from services.exceptions import RegraNegocioError


def _only_digits(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")


def validar_e_formatar_telefone(valor: str | None, obrigatorio: bool = True) -> str | None:
    """Valida telefone BR (10 ou 11 dígitos, sem letras) e aplica máscara (DD) XXXXX-XXXX ou (DD) XXXX-XXXX."""
    raw = (valor or "").strip()
    if not raw:
        if obrigatorio:
            raise RegraNegocioError("O telefone é obrigatório. Use o padrão (DD) 9XXXX-XXXX.")
        return None

    if re.search(r"[A-Za-z]", raw):
        raise RegraNegocioError(
            "Telefone fora do padrão: não informe letras. Use (DD) 9XXXX-XXXX ou (DD) XXXX-XXXX."
        )

    digits = _only_digits(raw)
    if len(digits) not in (10, 11):
        raise RegraNegocioError(
            "Telefone fora do padrão: informe DDD + número com 10 dígitos (fixo) ou 11 dígitos (celular). "
            "Exemplo: (87) 99999-8888."
        )
    if int(digits[:2]) < 11:
        raise RegraNegocioError("Telefone inválido. Informe um DDD válido (11 a 99).")

    ddd = digits[:2]
    if len(digits) == 11:
        return f"({ddd}) {digits[2:7]}-{digits[7:]}"
    return f"({ddd}) {digits[2:6]}-{digits[6:]}"


def validar_e_formatar_cpf_cnpj(
    valor: str | None,
    *,
    permitir_cnpj: bool = True,
    somente_cnpj: bool = False,
    obrigatorio: bool = False,
) -> str | None:
    """Valida formato e tamanho de CPF (11 dígitos) e/ou CNPJ (14 dígitos) sem exigir DV, aplicando máscara."""
    raw = (valor or "").strip()
    if not raw:
        if obrigatorio:
            alvo = "CNPJ" if somente_cnpj else "CPF/CNPJ"
            raise RegraNegocioError(f"O campo {alvo} é obrigatório.")
        return None

    if re.search(r"[A-Za-z]", raw):
        raise RegraNegocioError("CPF/CNPJ fora do padrão: informe apenas números.")

    digits = _only_digits(raw)

    if somente_cnpj:
        if len(digits) != 14:
            raise RegraNegocioError(
                "CNPJ fora do padrão: informe exatamente 14 dígitos no formato 00.000.000/0001-00."
            )
        return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"

    if len(digits) == 11:
        return f"{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:]}"

    if permitir_cnpj and len(digits) == 14:
        return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"

    esperado = "CPF (11 dígitos) ou CNPJ (14 dígitos)" if permitir_cnpj else "CPF (11 dígitos)"
    raise RegraNegocioError(f"Documento fora do padrão: informe um {esperado}.")
