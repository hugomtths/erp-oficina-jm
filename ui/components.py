"""Componentes e formatadores reutilizáveis de interface (UX Oficina JM)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import streamlit as st

from services.exceptions import RegraNegocioError


def fmt_moeda(valor: float | Decimal | int | None) -> str:
    """Formata valor numérico no padrão monetário brasileiro (R$ 1.234,56)."""
    num = float(valor or 0.0)
    texto = f"{num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def fmt_data(valor: date | datetime | str | None) -> str:
    if valor is None:
        return "-"
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return str(valor)


def fmt_datetime(valor: datetime | str | None) -> str:
    if valor is None:
        return "-"
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M")
    return str(valor)


def mostrar_erro(exc: Exception) -> None:
    """Exibe erros de regra de negócio de forma amigável e erros técnicos com detalhe."""
    if isinstance(exc, RegraNegocioError):
        st.error(str(exc))
    else:
        st.error(f"Erro inesperado ao processar a operação: {exc}")


def render_header(titulo: str, subtitulo: str) -> None:
    st.title(titulo)
    st.caption(subtitulo)
    st.divider()


def get_session_user() -> dict[str, Any]:
    """Recupera o usuário autenticado sincronizado do session_state."""
    user = st.session_state.get("erp_user")
    if not user:
        st.error("Sessão de usuário não inicializada. Recarregue a página.")
        st.stop()
    return user
