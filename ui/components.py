"""Componentes e formatadores reutilizáveis de interface (UX Oficina JM)."""

from datetime import date, datetime
from decimal import Decimal
import html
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
    if isinstance(valor, (datetime, date)):
        return valor.strftime("%d/%m/%Y")
    return str(valor)


def fmt_datetime(valor: datetime | str | None) -> str:
    if valor is None:
        return "-"
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M")
    return str(valor)


def fmt_bool(valor: bool | None) -> str:
    return "Sim" if valor else "Não"


def mostrar_erro(exc: Exception) -> None:
    """Exibe erros de regra de negócio de forma amigável e erros técnicos com detalhe."""
    if isinstance(exc, RegraNegocioError):
        st.error(str(exc), icon=":material/error:")
    else:
        st.error(f"Erro inesperado ao processar a operação: {exc}", icon=":material/error:")


def notificar_sucesso(mensagem: str, avisos: list[str] | None = None) -> None:
    """Agenda confirmação persistente após st.rerun() (evita que o st.success desapareça)."""
    st.session_state["flash_success"] = mensagem
    if avisos:
        st.session_state["flash_warnings"] = list(avisos)


def exibir_notificacoes() -> None:
    """Exibe mensagens de sucesso/aviso agendadas antes do último st.rerun()."""
    msg = st.session_state.pop("flash_success", None)
    if msg:
        st.success(msg, icon=":material/check_circle:")
        st.toast(msg, icon=":material/check_circle:")
    avisos = st.session_state.pop("flash_warnings", None) or []
    for aviso in avisos:
        st.warning(aviso, icon=":material/warning:")


def render_header(titulo: str, subtitulo: str) -> None:
    """Renderiza cabeçalho limpo de página e exibe notificações pendentes pós-rerun."""
    st.markdown(
        f"""
        <div class="jm-page-header">
            <div class="jm-page-title">{html.escape(titulo)}</div>
            <div class="jm-page-subtitle">{html.escape(subtitulo)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    exibir_notificacoes()


def render_status_badge(status: str) -> str:
    """Retorna HTML de badge semântico para status operacionais e financeiros."""
    st_up = (status or "").upper()
    if st_up in ("OK", "CONCLUIDA", "FATURADA", "RECEBIDA", "PAGA", "CONCILIADO", "ATIVO"):
        cls = "jm-badge-ok"
    elif st_up in ("ATENCAO", "ORCAMENTO", "APROVADA", "PEDIDO", "ABERTA", "COM_DIVERGENCIA"):
        cls = "jm-badge-warn"
    elif st_up in ("CRITICO", "VENCIDA", "CANCELADA", "INATIVO"):
        cls = "jm-badge-danger"
    elif st_up in ("EM_EXECUCAO", "GARANTIA"):
        cls = "jm-badge-info"
    else:
        cls = "jm-badge-neutral"
    return f'<span class="jm-badge {cls}">{html.escape(st_up)}</span>'


def get_session_user() -> dict[str, Any]:
    """Recupera o usuário autenticado sincronizado do session_state."""
    user = st.session_state.get("erp_user")
    if not user:
        st.error("Sessão de usuário não inicializada. Recarregue a página.")
        st.stop()
    return user
