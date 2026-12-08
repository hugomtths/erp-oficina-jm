"""Componentes e formatadores reutilizáveis de interface (UX Oficina JM)."""

from datetime import date, datetime
from decimal import Decimal
import html
import math
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as st_components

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


def aplicar_ordenacao_nome(df: pd.DataFrame, col_nome: str, ordem: str) -> pd.DataFrame:
    """Ordena o DataFrame alfabeticamente (A-Z ou Z-A) pela coluna de nome."""
    if df.empty or col_nome not in df.columns:
        return df
    asc = ordem != "Z → A"
    return df.sort_values(
        by=col_nome,
        ascending=asc,
        key=lambda s: s.astype(str).str.casefold(),
        kind="mergesort",
    ).reset_index(drop=True)


def inject_input_masks() -> None:
    """
    Aplica máscaras interativas em tempo real (bloqueando letras em campos numéricos)
    para Telefone, CPF/CNPJ, CNPJ e Placa nos inputs nativos do Streamlit.
    """
    st_components.html(
        """
        <script>
        (function() {
            const doc = window.parent.document;
            if (!doc) return;

            function formatPhone(raw) {
                const d = raw.replace(/\\D/g, '').slice(0, 11);
                if (d.length === 0) return '';
                if (d.length <= 2) return '(' + d;
                if (d.length <= 6) return '(' + d.slice(0, 2) + ') ' + d.slice(2);
                if (d.length <= 10) return '(' + d.slice(0, 2) + ') ' + d.slice(2, 6) + '-' + d.slice(6);
                return '(' + d.slice(0, 2) + ') ' + d.slice(2, 7) + '-' + d.slice(7);
            }

            function formatCpf(d) {
                if (d.length <= 3) return d;
                if (d.length <= 6) return d.slice(0, 3) + '.' + d.slice(3);
                if (d.length <= 9) return d.slice(0, 3) + '.' + d.slice(3, 6) + '.' + d.slice(6);
                return d.slice(0, 3) + '.' + d.slice(3, 6) + '.' + d.slice(6, 9) + '-' + d.slice(9, 11);
            }

            function formatCnpj(d) {
                if (d.length <= 2) return d;
                if (d.length <= 5) return d.slice(0, 2) + '.' + d.slice(2);
                if (d.length <= 8) return d.slice(0, 2) + '.' + d.slice(2, 5) + '.' + d.slice(5);
                if (d.length <= 12) return d.slice(0, 2) + '.' + d.slice(2, 5) + '.' + d.slice(5, 8) + '/' + d.slice(8);
                return d.slice(0, 2) + '.' + d.slice(2, 5) + '.' + d.slice(5, 8) + '/' + d.slice(8, 12) + '-' + d.slice(12, 14);
            }

            function formatCpfCnpj(raw) {
                const d = raw.replace(/\\D/g, '').slice(0, 14);
                return d.length <= 11 ? formatCpf(d) : formatCnpj(d);
            }

            function formatOnlyCnpj(raw) {
                const d = raw.replace(/\\D/g, '').slice(0, 14);
                return formatCnpj(d);
            }

            function formatPlaca(raw) {
                return raw.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 7);
            }

            const nativeSetter = Object.getOwnPropertyDescriptor(
                window.parent.HTMLInputElement.prototype,
                'value'
            ).set;

            function setReactValue(input, newVal) {
                if (input.value === newVal) return;
                nativeSetter.call(input, newVal);
                input.dispatchEvent(new Event('input', { bubbles: true }));
            }

            function attachMask(input, formatter, numericMode) {
                if (input.dataset.jmMaskBound === '1') return;
                input.dataset.jmMaskBound = '1';
                if (numericMode) {
                    input.setAttribute('inputmode', 'numeric');
                }
                input.addEventListener('input', function() {
                    const formatted = formatter(input.value);
                    if (formatted !== input.value) {
                        setReactValue(input, formatted);
                    }
                });
                input.addEventListener('keypress', function(e) {
                    if (numericMode && e.key && e.key.length === 1 && !/\\d/.test(e.key)) {
                        e.preventDefault();
                    }
                });
            }

            function scanInputs() {
                const inputs = doc.querySelectorAll('input[type="text"], input:not([type])');
                inputs.forEach(function(inp) {
                    const ph = (inp.getAttribute('placeholder') || '').trim();
                    if (ph === '(87) 99999-8888' || ph === '(87) 3761-1020') {
                        attachMask(inp, formatPhone, true);
                    } else if (ph === '000.000.000-00 ou 00.000.000/0001-00') {
                        attachMask(inp, formatCpfCnpj, true);
                    } else if (ph === '00.000.000/0001-00') {
                        attachMask(inp, formatOnlyCnpj, true);
                    } else if (ph === 'ABC1D23') {
                        attachMask(inp, formatPlaca, false);
                    }
                });
            }

            scanInputs();
            if (!window.parent.__jmMaskObserver) {
                const obs = new MutationObserver(scanInputs);
                obs.observe(doc.body, { childList: true, subtree: true });
                window.parent.__jmMaskObserver = obs;
            }
        })();
        </script>
        """,
        height=0,
    )


def get_session_user() -> dict[str, Any]:
    """Recupera o usuário autenticado sincronizado do session_state."""
    user = st.session_state.get("erp_user")
    if not user:
        st.error("Sessão de usuário não inicializada. Recarregue a página.")
        st.stop()
    return user
