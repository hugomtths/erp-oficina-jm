"""Exceções de domínio para validações e regras de negócio do ERP."""


class RegraNegocioError(ValueError):
    """Erro esperado de validação ou violação de regra de negócio."""
