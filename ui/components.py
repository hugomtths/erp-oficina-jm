"""Componentes e formatadores reutilizáveis de interface (UX Oficina JM)."""

from datetime import date, datetime
from decimal import Decimal
import html
import math
from typing import Any

import pandas as pd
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
    """Agenda confirmação via toast após st.rerun() (sem alterar a árvore de layout)."""
    st.session_state["flash_success"] = mensagem
    if avisos:
        st.session_state["flash_warnings"] = list(avisos)


def exibir_notificacoes() -> None:
    """Exibe confirmações exclusivamente via st.toast (mantendo a tela limpa e sem ghosting)."""
    msg = st.session_state.pop("flash_success", None)
    if msg:
        st.toast(msg, icon=":material/check_circle:")
    avisos = st.session_state.pop("flash_warnings", None) or []
    for aviso in avisos:
        st.toast(aviso, icon=":material/warning:")


def render_paginated_dataframe(
    df: pd.DataFrame,
    key_prefix: str,
    default_page_size: int = 10,
    page_sizes: tuple[int, ...] = (10, 20, 50, 100),
) -> None:
    """Renderiza dataframe com paginação limpa e controle de itens por página."""
    total_rows = len(df)
    if total_rows == 0:
        return

    page_key = f"pg_num_{key_prefix}"
    size_key = f"pg_size_{key_prefix}"

    if size_key not in st.session_state:
        st.session_state[size_key] = default_page_size
    if page_key not in st.session_state:
        st.session_state[page_key] = 1

    page_size = int(st.session_state[size_key])
    total_pages = max(1, math.ceil(total_rows / page_size))

    # Garante página válida após troca de filtros ou page_size
    if st.session_state[page_key] > total_pages:
        st.session_state[page_key] = total_pages
    if st.session_state[page_key] < 1:
        st.session_state[page_key] = 1

    current_page = int(st.session_state[page_key])
    start_idx = (current_page - 1) * page_size
    end_idx = min(start_idx + page_size, total_rows)

    st.dataframe(df.iloc[start_idx:end_idx], use_container_width=True, hide_index=True)

    # Barra de paginação compacta (exibe controles completos se houver mais de 10 linhas)
    if total_rows <= min(page_sizes):
        st.caption(f"Mostrando {total_rows} de {total_rows} registros")
        return

    c_info, c_size, c_prev, c_page, c_next = st.columns(
        [2.6, 1.3, 1.0, 1.2, 1.0], vertical_alignment="center"
    )
    c_info.caption(f"Mostrando {start_idx + 1}–{end_idx} de {total_rows} registros")

    def _on_size_change() -> None:
        st.session_state[page_key] = 1

    c_size.selectbox(
        "Por página",
        options=list(page_sizes),
        key=size_key,
        on_change=_on_size_change,
        label_visibility="collapsed",
        format_func=lambda n: f"{n} / pág.",
    )

    if c_prev.button(
        "Anterior",
        key=f"pg_prev_{key_prefix}",
        icon=":material/chevron_left:",
        disabled=current_page <= 1,
        use_container_width=True,
    ):
        st.session_state[page_key] = current_page - 1
        st.rerun()

    c_page.markdown(
        f"<div style='text-align:center; font-size:0.84rem; color:#475569; font-weight:500;'>"
        f"Página {current_page} de {total_pages}</div>",
        unsafe_allow_html=True,
    )

    if c_next.button(
        "Próxima",
        key=f"pg_next_{key_prefix}",
        icon=":material/chevron_right:",
        disabled=current_page >= total_pages,
        use_container_width=True,
    ):
        st.session_state[page_key] = current_page + 1
        st.rerun()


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
