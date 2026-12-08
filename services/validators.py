"""Validadores e formatadores com máscara padrão BR (CPF, CNPJ e Telefone)."""

import re

from services.exceptions import RegraNegocioError


def _only_digits(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")


def _is_valid_cpf_digits(digits: str) -> bool:
    if len(digits) != 11 or digits == digits[0] * 11:
        return False
    soma1 = sum(int(digits[i]) * (10 - i) for i in range(9))
    dv1 = (soma1 * 10) % 11
    dv1 = 0 if dv1 == 10 else dv1
    if dv1 != int(digits[9]):
        return False

    soma2 = sum(int(digits[i]) * (11 - i) for i in range(10))
    dv2 = (soma2 * 10) % 11
    dv2 = 0 if dv2 == 10 else dv2
    return dv2 == int(digits[10])


def _is_valid_cnpj_digits(digits: str) -> bool:
    if len(digits) != 14 or digits == digits[0] * 14:
        return False
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    soma1 = sum(int(digits[i]) * pesos1[i] for i in range(12))
    resto1 = soma1 % 11
    dv1 = 0 if resto1 < 2 else 11 - resto1
    if dv1 != int(digits[12]):
        return False

    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    soma2 = sum(int(digits[i]) * pesos2[i] for i in range(13))
    resto2 = soma2 % 11
    dv2 = 0 if resto2 < 2 else 11 - resto2
    return dv2 == int(digits[13])


def validar_e_formatar_telefone(valor: str | None, obrigatorio: bool = True) -> str | None:
    """Valida telefone BR (10 ou 11 dígitos) e aplica máscara (DD) XXXXX-XXXX ou (DD) XXXX-XXXX."""
    raw = (valor or "").strip()
    if not raw:
        if obrigatorio:
            raise RegraNegocioError("O telefone é obrigatório. Use o padrão (DD) 9XXXX-XXXX.")
        return None

    # Impede letras no campo de telefone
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
    if digits == digits[0] * len(digits) or int(digits[:2]) < 11:
        raise RegraNegocioError("Telefone inválido. Informe um DDD válido (11 a 99) e número real.")

    ddd = digits[:2]
    if len(digits) == 11:
        if digits[2] != "9":
            raise RegraNegocioError(
                "Celular com 11 dígitos deve iniciar com 9 após o DDD (ex.: (87) 99999-8888)."
            )
        return f"({ddd}) {digits[2:7]}-{digits[7:]}"
    return f"({ddd}) {digits[2:6]}-{digits[6:]}"


def validar_e_formatar_cpf_cnpj(
    valor: str | None,
    *,
    permitir_cnpj: bool = True,
    somente_cnpj: bool = False,
    obrigatorio: bool = False,
) -> str | None:
    """Valida CPF (11 dígitos) e/ou CNPJ (14 dígitos) com dígito verificador e aplica máscara oficial."""
    raw = (valor or "").strip()
    if not raw:
        if obrigatorio:
            alvo = "CNPJ" if somente_cnpj else "CPF/CNPJ"
            raise RegraNegocioError(f"O campo {alvo} é obrigatório.")
        return None

    if re.search(r"[A-Za-z]", raw):
        raise RegraNegocioError("CPF/CNPJ fora do padrão: informe apenas números ou a máscara oficial.")

    digits = _only_digits(raw)

    if somente_cnpj:
        if len(digits) != 14 or not _is_valid_cnpj_digits(digits):
            raise RegraNegocioError(
                "CNPJ inválido. Informe um CNPJ válido com 14 dígitos no padrão 00.000.000/0001-00."
            )
        return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"

    if len(digits) == 11:
        if not _is_valid_cpf_digits(digits):
            raise RegraNegocioError(
                "CPF inválido (dígitos verificadores não conferem). Use o padrão 000.000.000-00."
            )
        return f"{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:]}"

    if permitir_cnpj and len(digits) == 14:
        if not _is_valid_cnpj_digits(digits):
            raise RegraNegocioError(
                "CNPJ inválido (dígitos verificadores não conferem). Use o padrão 00.000.000/0001-00."
            )
        return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"

    esperado = "CPF (000.000.000-00) ou CNPJ (00.000.000/0001-00)" if permitir_cnpj else "CPF (000.000.000-00)"
    raise RegraNegocioError(f"Documento fora do padrão. Informe um {esperado} válido.")
