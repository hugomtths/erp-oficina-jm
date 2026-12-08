"""Estilos CSS limpos e sóbrios para o ERP & BI da Oficina JM."""

import urllib.parse

import streamlit as st


# Ícone oficial "G" multicolorido do Google (SVG URL-encoded)
GOOGLE_G_SVG_DATA_URI = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'%3E"
    "%3Cpath fill='%23EA4335' d='M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 "
    "14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z'/%3E"
    "%3Cpath fill='%234285F4' d='M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 "
    "5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z'/%3E"
    "%3Cpath fill='%23FBBC05' d='M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 "
    "16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z'/%3E"
    "%3Cpath fill='%2334A853' d='M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 "
    "2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z'/%3E"
    "%3C/svg%3E"
)

# Fundo geométrico azul royal (#2148C0) com ondas orgânicas e arcos concêntricos sutis
_LOGIN_BG_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1440 900' preserveAspectRatio='xMidYMid slice'>
  <rect width='1440' height='900' fill='#2148C0'/>
  <path d='M460,0 C550,150 720,195 960,185 C1150,175 1270,285 1190,460 C1120,610 1005,730 1150,900 L1440,900 L1440,0 Z' fill='#264ECA'/>
  <path d='M780,0 C880,120 1060,150 1240,120 C1340,104 1400,140 1440,210 L1440,0 Z' fill='#2A53D1' opacity='0.55'/>
  <circle cx='0' cy='900' r='440' fill='#264ECA'/>
  <circle cx='0' cy='900' r='310' fill='#2148C0'/>
  <circle cx='0' cy='900' r='185' fill='#2850CE'/>
</svg>"""
LOGIN_BG_SVG_DATA_URI = "data:image/svg+xml," + urllib.parse.quote(_LOGIN_BG_SVG)

# Versão vertical do mesmo fundo geométrico azul royal otimizada para a sidebar
_SIDEBAR_BG_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 360 900' preserveAspectRatio='xMidYMid slice'>
  <rect width='360' height='900' fill='#2148C0'/>
  <path d='M120,0 C175,130 285,180 310,330 C330,450 230,545 275,685 C300,765 330,835 360,900 L360,0 Z' fill='#264ECA'/>
  <path d='M210,0 C255,95 315,135 360,190 L360,0 Z' fill='#2A53D1' opacity='0.55'/>
  <circle cx='0' cy='900' r='260' fill='#264ECA'/>
  <circle cx='0' cy='900' r='185' fill='#2148C0'/>
  <circle cx='0' cy='900' r='110' fill='#2850CE'/>
</svg>"""
SIDEBAR_BG_SVG_DATA_URI = "data:image/svg+xml," + urllib.parse.quote(_SIDEBAR_BG_SVG)


CUSTOM_CSS = f"""
<style>
    /* Layout principal com respiro abaixo do header fixo do Streamlit */
    .block-container {{
        padding-top: 4rem !important;
        padding-bottom: 2.5rem;
        max-width: 1380px;
    }}

    /* Tipografia mais nítida */
    h1 {{
        font-size: 1.75rem !important;
        font-weight: 700 !important;
        letter-spacing: -0.02em;
        color: #0F172A;
        margin-bottom: 0.2rem !important;
    }}
    h2 {{
        font-size: 1.25rem !important;
        font-weight: 600 !important;
        color: #0F172A;
    }}
    h3 {{
        font-size: 1.05rem !important;
        font-weight: 600 !important;
        color: #1E293B;
    }}

    /* Sidebar com o fundo geométrico azul royal da tela de login */
    section[data-testid="stSidebar"],
    section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {{
        background-color: #2148C0 !important;
        background-image: url("{SIDEBAR_BG_SVG_DATA_URI}") !important;
        background-size: cover !important;
        background-position: center bottom !important;
        background-repeat: no-repeat !important;
        border-right: 1px solid rgba(15, 23, 42, 0.12) !important;
    }}
    section[data-testid="stSidebar"] > div,
    section[data-testid="stSidebar"] [data-testid="stSidebarHeader"],
    section[data-testid="stSidebar"] [data-testid="stSidebarNav"],
    section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{
        background: transparent !important;
        background-color: transparent !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button,
    section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button {{
        color: #FFFFFF !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] svg,
    section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg,
    section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] span {{
        color: #FFFFFF !important;
        fill: #FFFFFF !important;
    }}

    /* Navegação interna da sidebar em alto contraste branco */
    section[data-testid="stSidebar"] [data-testid="stNavSectionHeader"] {{
        color: rgba(255, 255, 255, 0.72) !important;
        font-size: 0.74rem !important;
        font-weight: 600 !important;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }}
    section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] {{
        color: rgba(255, 255, 255, 0.92) !important;
        border-radius: 8px !important;
        transition: background-color 0.15s ease;
    }}
    section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] span,
    section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] p,
    section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] svg {{
        color: rgba(255, 255, 255, 0.92) !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"]:hover {{
        background-color: rgba(255, 255, 255, 0.15) !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-current="page"] {{
        background-color: rgba(255, 255, 255, 0.22) !important;
        font-weight: 600 !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-current="page"] span {{
        color: #FFFFFF !important;
        font-weight: 600 !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"] {{
        border-color: rgba(255, 255, 255, 0.18) !important;
    }}

    /* Botão Sair dentro da sidebar azul */
    section[data-testid="stSidebar"] button[kind="secondary"] {{
        background-color: rgba(255, 255, 255, 0.14) !important;
        color: #FFFFFF !important;
        border: 1px solid rgba(255, 255, 255, 0.28) !important;
        border-radius: 8px !important;
    }}
    section[data-testid="stSidebar"] button[kind="secondary"]:hover {{
        background-color: rgba(255, 255, 255, 0.24) !important;
        border-color: rgba(255, 255, 255, 0.45) !important;
    }}
    section[data-testid="stSidebar"] button[kind="secondary"] p,
    section[data-testid="stSidebar"] button[kind="secondary"] span {{
        color: #FFFFFF !important;
    }}

    /* Cards de KPI / métricas */
    div[data-testid="stMetric"] {{
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 14px 18px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }}
    div[data-testid="stMetric"] label {{
        color: #64748B !important;
        font-size: 0.82rem !important;
        font-weight: 500 !important;
    }}
    div[data-testid="stMetricValue"] {{
        color: #0F172A !important;
        font-size: 1.45rem !important;
        font-weight: 700 !important;
    }}

    /* Containers com borda como cards brancos */
    div[data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: #FFFFFF;
        border-color: #E2E8F0 !important;
        border-radius: 10px !important;
    }}

    /* Formulários com acabamento suave */
    div[data-testid="stForm"] {{
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 1.1rem 1.25rem;
    }}

    /* Abas limpas */
    button[data-baseweb="tab"] {{
        font-weight: 500 !important;
        padding-left: 0.9rem !important;
        padding-right: 0.9rem !important;
    }}

    /* Expanders sutis */
    div[data-testid="stExpander"] {{
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
    }}

    /* Tabelas com borda suave */
    div[data-testid="stDataFrame"] {{
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        overflow: hidden;
    }}

    /* Card de marca na sidebar azul */
    .jm-brand {{
        padding: 0.25rem 0 0.75rem 0;
        border-bottom: 1px solid rgba(255, 255, 255, 0.20);
        margin-bottom: 0.75rem;
    }}
    .jm-brand-title {{
        font-size: 1.2rem;
        font-weight: 700;
        color: #FFFFFF;
        letter-spacing: -0.01em;
    }}
    .jm-brand-sub {{
        font-size: 0.78rem;
        color: rgba(255, 255, 255, 0.78);
        margin-top: 2px;
    }}

    /* Card de perfil na sidebar azul */
    .jm-user-card {{
        background-color: rgba(255, 255, 255, 0.12);
        border: 1px solid rgba(255, 255, 255, 0.22);
        border-radius: 8px;
        padding: 10px 12px;
        margin-bottom: 0.65rem;
    }}
    .jm-user-name {{
        font-size: 0.9rem;
        font-weight: 600;
        color: #FFFFFF;
        margin-bottom: 2px;
    }}
    .jm-user-email {{
        font-size: 0.76rem;
        color: rgba(255, 255, 255, 0.80);
        word-break: break-all;
    }}
    .jm-role-pill {{
        display: inline-block;
        margin-top: 6px;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 600;
        background-color: rgba(255, 255, 255, 0.22);
        color: #FFFFFF;
    }}

    /* Cabeçalho de página */
    .jm-page-header {{
        margin-top: 0.25rem;
        margin-bottom: 1.15rem;
        padding-bottom: 0.85rem;
        border-bottom: 1px solid #E2E8F0;
    }}
    .jm-page-title {{
        font-size: 1.6rem;
        font-weight: 700;
        color: #0F172A;
        letter-spacing: -0.02em;
        line-height: 1.3;
    }}
    .jm-page-subtitle {{
        font-size: 0.9rem;
        color: #64748B;
        margin-top: 4px;
    }}

    /* Badges semânticos */
    .jm-badge {{
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        letter-spacing: 0.01em;
    }}
    .jm-badge-ok {{ background-color: #DCFCE7; color: #166534; }}
    .jm-badge-warn {{ background-color: #FEF3C7; color: #92400E; }}
    .jm-badge-danger {{ background-color: #FEE2E2; color: #991B1B; }}
    .jm-badge-info {{ background-color: #DBEAFE; color: #1E40AF; }}
    .jm-badge-neutral {{ background-color: #F1F5F9; color: #475569; }}
</style>
"""


def inject_styles() -> None:
    """Injeta a folha de estilos customizada do ERP."""
    st.html(CUSTOM_CSS)


def inject_login_styles() -> None:
    """Injeta o visual da tela de login azul royal geométrico com card centralizado."""
    login_css = f"""
    <style>
        header[data-testid="stHeader"] {{
            background: transparent !important;
        }}
        section[data-testid="stSidebar"] {{
            display: none !important;
        }}
        [data-testid="stAppViewContainer"] {{
            background-color: #2148C0 !important;
            background-image: url("{LOGIN_BG_SVG_DATA_URI}") !important;
            background-size: cover !important;
            background-position: center !important;
            background-repeat: no-repeat !important;
            background-attachment: fixed !important;
        }}
        section[data-testid="stMain"] {{
            min-height: 100vh !important;
            display: flex !important;
            flex-direction: column !important;
            justify-content: center !important;
        }}
        [data-testid="stMainBlockContainer"],
        .block-container {{
            padding-top: 0 !important;
            padding-bottom: 0 !important;
            max-width: 1200px !important;
            width: 100% !important;
            min-height: 100vh !important;
            display: flex !important;
            flex-direction: column !important;
            justify-content: center !important;
            margin: 0 auto !important;
        }}
        [data-testid="stMainBlockContainer"] > div:first-child {{
            margin-top: auto !important;
            margin-bottom: auto !important;
            width: 100% !important;
        }}

        /* Card central de autenticação */
        .st-key-login_card {{
            width: 100%;
            max-width: 430px;
            margin: 0 auto !important;
            background: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.25) !important;
            border-radius: 14px !important;
            padding: 2.1rem 2.1rem 1.8rem 2.1rem !important;
            box-shadow: 0 24px 60px rgba(10, 26, 84, 0.38) !important;
        }}

        /* Cabeçalho do card */
        .jm-login-head {{
            text-align: center;
            margin-bottom: 1.25rem;
        }}
        .jm-login-emblem {{
            width: 54px;
            height: 54px;
            margin: 0 auto 0.9rem auto;
            border-radius: 14px;
            background: #2148C0;
            color: #FFFFFF;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.25rem;
            font-weight: 800;
            letter-spacing: 0.03em;
            box-shadow: 0 8px 18px rgba(33, 72, 192, 0.30);
        }}
        .jm-login-title {{
            font-size: 1.55rem;
            font-weight: 700;
            color: #0F172A;
            letter-spacing: -0.02em;
            line-height: 1.2;
        }}
        .jm-login-subtitle {{
            font-size: 0.88rem;
            color: #64748B;
            margin-top: 4px;
        }}
        .jm-login-divider {{
            height: 1px;
            background: #E2E8F0;
            margin: 1.25rem 0;
        }}
        .jm-login-desc {{
            font-size: 0.9rem;
            color: #475569;
            text-align: center;
            line-height: 1.5;
            margin-bottom: 1.25rem;
        }}

        /* Botão oficial branco do Google com ícone multicolorido */
        .st-key-btn_google_login button {{
            background-color: #FFFFFF !important;
            color: #1F1F1F !important;
            border: 1px solid #DADCE0 !important;
            border-radius: 8px !important;
            height: 48px !important;
            padding: 0 18px !important;
            box-shadow: 0 1px 3px rgba(60, 64, 67, 0.12) !important;
            transition: background-color 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            gap: 12px !important;
        }}
        .st-key-btn_google_login button::before {{
            content: "";
            display: inline-block;
            width: 20px;
            height: 20px;
            flex-shrink: 0;
            background-image: url("{GOOGLE_G_SVG_DATA_URI}");
            background-size: contain;
            background-repeat: no-repeat;
            background-position: center;
        }}
        .st-key-btn_google_login button:hover {{
            background-color: #F8F9FA !important;
            border-color: #C6C9CE !important;
            box-shadow: 0 2px 6px rgba(60, 64, 67, 0.2) !important;
        }}
        .st-key-btn_google_login button:active {{
            background-color: #F1F3F4 !important;
        }}
        .st-key-btn_google_login button p {{
            color: #1F1F1F !important;
            font-size: 0.95rem !important;
            font-weight: 500 !important;
            margin: 0 !important;
        }}

        /* Rodapé discreto no card */
        .jm-login-footnote {{
            text-align: center;
            font-size: 0.76rem;
            color: #94A3B8;
            margin-top: 1.15rem;
        }}
    </style>
    """
    st.html(login_css)
