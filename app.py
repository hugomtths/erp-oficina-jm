"""Ponto de entrada do ERP & BI da Oficina JM (Navegação RBAC + Autenticação Google)."""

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
from ui import cadastros, em_breve, estoque, inicio, usuarios_logs

st.set_page_config(
    page_title="Oficina JM | ERP & BI",
    page_icon="🏍️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def render_login_screen() -> None:
    """Tela pública exigindo autenticação obrigatória via conta Google."""
    st.markdown("## 🏍️ Oficina JM — Sistema Integrado de Gestão (ERP & BI)")
    st.caption("Manutenção de Motocicletas & Comércio de Peças")
    st.divider()

    _, col_center, _ = st.columns([1, 2, 1])
    with col_center:
        st.subheader("Acesso Restrito")
        st.write(
            "Para acessar os módulos operacionais, financeiros e gerenciais da Oficina JM, "
            "faça login utilizando sua conta Google autorizada."
        )

        if not is_auth_configured():
            st.warning(
                "A autenticação Google ainda não foi configurada neste ambiente. "
                "Copie `.streamlit/secrets.example.toml` para `.streamlit/secrets.toml` "
                "(ou configure *App Settings → Secrets* no Streamlit Cloud)."
            )
            return

        if st.button("Entrar com conta Google", type="primary", use_container_width=True):
            login_google()


def _sync_session_user() -> dict:
    """Garante que o usuário Google autenticado está sincronizado na tabela `usuarios`."""
    google_user = get_current_user()
    assert google_user is not None

    if not is_database_configured():
        st.error("Banco de dados PostgreSQL (Supabase) não configurado em `secrets.toml`.")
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
        st.error(str(exc))
        if st.button("Sair da conta Google"):
            st.session_state.pop("erp_user", None)
            logout()
        st.stop()
    except Exception as exc:
        st.error(f"Erro ao sincronizar usuário com o banco de dados: {exc}")
        st.stop()


def _page_compras() -> None:
    em_breve.render_placeholder(
        "🛒 Compras & Fornecedores",
        "Fase 5",
        "Pedidos de compra, recebimento de mercadorias com entrada automática no Estoque, "
        "recálculo de custo médio e geração automática em Contas a Pagar.",
    )


def _page_os() -> None:
    em_breve.render_placeholder(
        "🔧 Ordens de Serviço (Motos)",
        "Fase 5",
        "Ciclo completo de OS (Abertura → Orçamento → Aprovação → Execução → Conclusão → Faturamento), "
        "histórico de status, baixa automática de peças e garantia/retorno.",
    )


def _page_vendas() -> None:
    em_breve.render_placeholder(
        "🧾 Vendas (Balcão & Faturamento)",
        "Fase 5",
        "Orçamentos, vendas de peças no balcão, faturamento unificado de OS, comprovantes e "
        "integração automática com Estoque e Financeiro.",
    )


def _page_financeiro() -> None:
    em_breve.render_placeholder(
        "💰 Financeiro (CP, CR, Fluxo e Conciliação)",
        "Fase 5",
        "Contas a Pagar, Contas a Receber, Fluxo de Caixa Realizado/Previsto e Conciliação Financeira por conta e período.",
    )


def _page_bi() -> None:
    em_breve.render_placeholder(
        "📊 Business Intelligence (Dashboard)",
        "Fase 7 (2ª VA)",
        "Módulo analítico conectado exclusivamente aos dados gerados pelo ERP na 1ª VA: "
        "KPIs financeiros, operacionais de oficina e Curva ABC de estoque.",
    )


def _build_navigation(perfil: str) -> dict[str, list[st.Page]]:
    groups: dict[str, list[st.Page]] = {}

    def add(group: str, modulo: str, page: st.Page) -> None:
        if auth_service.has_permission(perfil, modulo):
            groups.setdefault(group, []).append(page)

    add("Geral", "inicio", st.Page(inicio.render, title="Painel Inicial", icon="🏠", url_path="inicio", default=True))

    add("Cadastros & Estoque", "cadastros", st.Page(cadastros.render, title="Cadastros Base", icon="📋", url_path="cadastros"))
    add("Cadastros & Estoque", "estoque", st.Page(estoque.render, title="Estoque & Inventário", icon="📦", url_path="estoque"))

    add("Operações", "compras", st.Page(_page_compras, title="Compras", icon="🛒", url_path="compras"))
    add("Operações", "ordens_servico", st.Page(_page_os, title="Ordens de Serviço", icon="🔧", url_path="ordens-servico"))
    add("Operações", "vendas", st.Page(_page_vendas, title="Vendas (Balcão/OS)", icon="🧾", url_path="vendas"))

    add("Financeiro", "financeiro", st.Page(_page_financeiro, title="Gestão Financeira", icon="💰", url_path="financeiro"))

    add("Análise & Gestão", "dashboard_bi", st.Page(_page_bi, title="Dashboard BI (2ª VA)", icon="📊", url_path="dashboard-bi"))
    add("Análise & Gestão", "usuarios_logs", st.Page(usuarios_logs.render, title="Usuários & Auditoria", icon="🔐", url_path="usuarios-logs"))

    return groups


def main() -> None:
    if not is_logged_in():
        st.session_state.pop("erp_user", None)
        render_login_screen()
        return

    user = _sync_session_user()

    with st.sidebar:
        st.markdown("### 🏍️ Oficina JM")
        st.caption("ERP & Business Intelligence")
        st.divider()
        st.markdown(f"**{user['nome']}**")
        st.caption(user["email_google"])
        st.markdown(f"Perfil: `{user['perfil']}`")
        if st.button("Sair", use_container_width=True):
            st.session_state.pop("erp_user", None)
            logout()
        st.divider()

    nav_groups = _build_navigation(user["perfil"])
    pg = st.navigation(nav_groups)
    pg.run()


if __name__ == "__main__":
    main()
