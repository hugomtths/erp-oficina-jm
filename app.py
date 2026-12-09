"""Ponto de entrada do ERP & BI da Oficina JM (Navegação RBAC + Autenticação Google)."""

import html

import streamlit as st

from config.auth import (
    get_current_user,
    is_auth_configured,
    is_logged_in,
    login_google,
    logout,
)
from config.db import is_database_configured
from services import auth_service
from services.exceptions import RegraNegocioError
from ui import (
    cadastros,
    compras,
    em_breve,
    estoque,
    financeiro,
    inicio,
    ordens_servico,
    usuarios_logs,
    vendas,
)
from ui.components import inject_input_masks
from ui.styles import inject_login_styles, inject_styles

st.set_page_config(
    page_title="Oficina JM | ERP & BI",
    page_icon=":material/two_wheeler:",
    layout="wide",
    initial_sidebar_state="expanded",
)


_TWO_WHEELER_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' width='30' height='30' fill='#FFFFFF' aria-hidden='true'>"
    "<path d='M20 11c-.18 0-.36.03-.53.05L17.41 9H20V6l-3.72 1.86L13.41 5H9v2h3.59l2 2H11l-4 2-2-2H0v2h4"
    "c-2.21 0-4 1.79-4 4s1.79 4 4 4 4-1.79 4-4l2 2h3l3.49-6.1 1.01 1.01c-.91.73-1.5 1.84-1.5 3.09 0 2.21 "
    "1.79 4 4 4s4-1.79 4-4-1.79-4-4-4zM4 17c-1.1 0-2-.9-2-2s.9-2 2-2 2 .9 2 2-.9 2-2 2zm16 0c-1.1 0-2-.9-2-2"
    "s.9-2 2-2 2 .9 2 2-.9 2-2 2z'/>"
    "</svg>"
)


def render_login_screen() -> None:
    """Tela pública de acesso centralizada com fundo geométrico azul e botão oficial Google."""
    inject_login_styles()

    with st.container(border=True, key="login_card"):
        st.markdown(
            f"""
            <div class="jm-login-head">
                <div class="jm-login-emblem">{_TWO_WHEELER_SVG}</div>
                <div class="jm-login-title">Oficina JM</div>
                <div class="jm-login-subtitle">Sistema Integrado de Gestão · Motos & Peças</div>
            </div>
            <div class="jm-login-divider"></div>
            <div class="jm-login-desc">
                Entre com sua conta Google autorizada para acessar ordens de serviço,
                controle de estoque, vendas e gestão financeira.
            </div>
            """,
            unsafe_allow_html=True,
        )

        if not is_auth_configured():
            st.warning(
                "A autenticação Google ainda não foi configurada neste ambiente. "
                "Preencha `.streamlit/secrets.toml` ou os *Secrets* no Streamlit Cloud.",
                icon=":material/warning:",
            )
        else:
            if st.button(
                "Continuar com o Google",
                key="btn_google_login",
                use_container_width=True,
            ):
                login_google()

        st.markdown(
            """
            <div class="jm-login-footnote">Acesso protegido por autenticação Google</div>
            """,
            unsafe_allow_html=True,
        )


def _sync_session_user() -> dict:
    """Garante sincronização do usuário Google autenticado na tabela `usuarios`."""
    google_user = get_current_user()
    assert google_user is not None

    if not is_database_configured():
        st.error(
            "Banco de dados PostgreSQL (Supabase) não configurado em `secrets.toml`.",
            icon=":material/error:",
        )
        st.stop()

    cached = st.session_state.get("erp_user")
    if cached and cached.get("email_google") == google_user["email"]:
        return cached

    try:
        db_user = auth_service.sync_google_user(
            email=google_user["email"],
            nome=google_user["name"],
        )
        st.session_state["erp_user"] = db_user
        return db_user
    except RegraNegocioError as exc:
        st.error(str(exc), icon=":material/block:")
        if st.button("Sair da conta Google", icon=":material/logout:"):
            st.session_state.pop("erp_user", None)
            logout()
        st.stop()
    except Exception as exc:
        st.error(f"Erro ao sincronizar usuário com o banco de dados: {exc}", icon=":material/error:")
        st.stop()


def _page_bi() -> None:
    em_breve.render_placeholder(
        "Dashboard BI",
        "Indicadores gerenciais, desempenho financeiro, produtividade da oficina e giro de estoque.",
        "O painel analítico interativo será habilitado nesta seção, consolidando diretamente os dados "
        "operacionais e financeiros registrados na Oficina JM.",
    )


def _build_navigation(perfil: str) -> dict[str, list[st.Page]]:
    groups: dict[str, list[st.Page]] = {}

    def add(group: str, modulo: str, page: st.Page) -> None:
        if auth_service.has_permission(perfil, modulo):
            groups.setdefault(group, []).append(page)

    add(
        "Visão Geral",
        "inicio",
        st.Page(inicio.render, title="Painel Inicial", icon=":material/dashboard:", url_path="inicio", default=True),
    )

    add(
        "Base & Estoque",
        "cadastros",
        st.Page(cadastros.render, title="Cadastros Base", icon=":material/contacts:", url_path="cadastros"),
    )
    add(
        "Base & Estoque",
        "estoque",
        st.Page(estoque.render, title="Estoque & Inventário", icon=":material/inventory_2:", url_path="estoque"),
    )

    add(
        "Operações",
        "compras",
        st.Page(compras.render, title="Compras", icon=":material/shopping_cart:", url_path="compras"),
    )
    add(
        "Operações",
        "ordens_servico",
        st.Page(ordens_servico.render, title="Ordens de Serviço", icon=":material/build:", url_path="ordens-servico"),
    )
    add(
        "Operações",
        "vendas",
        st.Page(vendas.render, title="Vendas (Balcão / OS)", icon=":material/point_of_sale:", url_path="vendas"),
    )

    add(
        "Financeiro",
        "financeiro",
        st.Page(financeiro.render, title="Gestão Financeira", icon=":material/account_balance:", url_path="financeiro"),
    )

    add(
        "Análise & Gestão",
        "dashboard_bi",
        st.Page(_page_bi, title="Dashboard BI", icon=":material/monitoring:", url_path="dashboard-bi"),
    )
    add(
        "Análise & Gestão",
        "usuarios_logs",
        st.Page(
            usuarios_logs.render,
            title="Usuários & Auditoria",
            icon=":material/admin_panel_settings:",
            url_path="usuarios-logs",
        ),
    )

    return groups


def main() -> None:
    inject_input_masks()

    if not is_logged_in():
        st.session_state.pop("erp_user", None)
        render_login_screen()
        return

    inject_styles()
    user = _sync_session_user()

    with st.sidebar:
        st.markdown(
            """
            <div class="jm-brand">
                <div class="jm-brand-title">Oficina JM</div>
                <div class="jm-brand-sub">ERP de Motos & Peças</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""
            <div class="jm-user-card">
                <div class="jm-user-name">{html.escape(str(user['nome']))}</div>
                <div class="jm-user-email">{html.escape(str(user['email_google']))}</div>
                <span class="jm-role-pill">{html.escape(str(user['perfil']))}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Sair", icon=":material/logout:", use_container_width=True):
            st.session_state.pop("erp_user", None)
            logout()

    nav_groups = _build_navigation(user["perfil"])
    pg = st.navigation(nav_groups)
    pg.run()


if __name__ == "__main__":
    main()
