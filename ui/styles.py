"""Estilos CSS limpos e sóbrios para o ERP & BI da Oficina JM."""

import streamlit as st


CUSTOM_CSS = """
<style>
    /* Layout principal com respiro abaixo do header fixo do Streamlit */
    .block-container {
        padding-top: 4rem !important;
        padding-bottom: 2.5rem;
        max-width: 1380px;
    }

    /* Tipografia mais nítida */
    h1 {
        font-size: 1.75rem !important;
        font-weight: 700 !important;
        letter-spacing: -0.02em;
        color: #0F172A;
        margin-bottom: 0.2rem !important;
    }
    h2 {
        font-size: 1.25rem !important;
        font-weight: 600 !important;
        color: #0F172A;
    }
    h3 {
        font-size: 1.05rem !important;
        font-weight: 600 !important;
        color: #1E293B;
    }

    /* Sidebar limpa com borda sutil */
    section[data-testid="stSidebar"] {
        background-color: #FFFFFF;
        border-right: 1px solid #E2E8F0;
    }

    /* Cards de KPI / métricas */
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 14px 18px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    div[data-testid="stMetric"] label {
        color: #64748B !important;
        font-size: 0.82rem !important;
        font-weight: 500 !important;
    }
    div[data-testid="stMetricValue"] {
        color: #0F172A !important;
        font-size: 1.45rem !important;
        font-weight: 700 !important;
    }

    /* Containers com borda como cards brancos */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #FFFFFF;
        border-color: #E2E8F0 !important;
        border-radius: 10px !important;
    }

    /* Formulários com acabamento suave */
    div[data-testid="stForm"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 1.1rem 1.25rem;
    }

    /* Abas limpas */
    button[data-baseweb="tab"] {
        font-weight: 500 !important;
        padding-left: 0.9rem !important;
        padding-right: 0.9rem !important;
    }

    /* Expanders sutis */
    div[data-testid="stExpander"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
    }

    /* Tabelas com borda suave */
    div[data-testid="stDataFrame"] {
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        overflow: hidden;
    }

    /* Card de marca na sidebar */
    .jm-brand {
        padding: 0.25rem 0 0.75rem 0;
        border-bottom: 1px solid #E2E8F0;
        margin-bottom: 0.75rem;
    }
    .jm-brand-title {
        font-size: 1.15rem;
        font-weight: 700;
        color: #0F172A;
        letter-spacing: -0.01em;
    }
    .jm-brand-sub {
        font-size: 0.78rem;
        color: #64748B;
        margin-top: 2px;
    }

    /* Card de perfil na sidebar */
    .jm-user-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 10px 12px;
        margin-bottom: 0.6rem;
    }
    .jm-user-name {
        font-size: 0.9rem;
        font-weight: 600;
        color: #0F172A;
        margin-bottom: 2px;
    }
    .jm-user-email {
        font-size: 0.76rem;
        color: #64748B;
        word-break: break-all;
    }
    .jm-role-pill {
        display: inline-block;
        margin-top: 6px;
        padding: 2px 8px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 600;
        background-color: #FEE2E2;
        color: #991B1B;
    }

    /* Cabeçalho de página */
    .jm-page-header {
        margin-top: 0.25rem;
        margin-bottom: 1.15rem;
        padding-bottom: 0.85rem;
        border-bottom: 1px solid #E2E8F0;
    }
    .jm-page-title {
        font-size: 1.6rem;
        font-weight: 700;
        color: #0F172A;
        letter-spacing: -0.02em;
        line-height: 1.3;
    }
    .jm-page-subtitle {
        font-size: 0.9rem;
        color: #64748B;
        margin-top: 4px;
    }

    /* Badges semânticos */
    .jm-badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        letter-spacing: 0.01em;
    }
    .jm-badge-ok { background-color: #DCFCE7; color: #166534; }
    .jm-badge-warn { background-color: #FEF3C7; color: #92400E; }
    .jm-badge-danger { background-color: #FEE2E2; color: #991B1B; }
    .jm-badge-info { background-color: #DBEAFE; color: #1E40AF; }
    .jm-badge-neutral { background-color: #F1F5F9; color: #475569; }
</style>
"""


def inject_styles() -> None:
    """Injeta a folha de estilos customizada na sessão atual do Streamlit."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
