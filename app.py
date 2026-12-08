"""Ponto de entrada do ERP + BI da Oficina JM (Walking Skeleton - Fase 2)."""

import sys

import streamlit as st

from config.auth import (
    get_current_user,
    is_auth_configured,
    is_logged_in,
    login_google,
    logout,
)
from config.db import is_database_configured, test_connection

st.set_page_config(
    page_title="Oficina JM | ERP & BI",
    page_icon="🏍️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def render_login_screen() -> None:
    """Renderiza a tela pública de acesso obrigatório via conta Google."""
    st.markdown("## 🏍️ Oficina JM — Sistema Integrado de Gestão (ERP & BI)")
    st.caption("Manutenção de Motocicletas & Comércio de Peças")
    st.divider()

    col_left, col_center, col_right = st.columns([1, 2, 1])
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
                "(ou preencha *App Settings → Secrets* no Streamlit Cloud) com as credenciais OAuth."
            )
            return

        if st.button(
            "Entrar com conta Google",
            type="primary",
            use_container_width=True,
        ):
            login_google()


def render_infrastructure_status(user: dict) -> None:
    """Tela inicial de verificação da infraestrutura obrigatória (Fase 2)."""
    st.title("🏍️ Oficina JM — Painel Inicial")
    st.caption(
        "Fase 2 ativa (Walking Skeleton): validação da infraestrutura obrigatória "
        "(Python, Streamlit, Google OAuth, PostgreSQL/Supabase e Streamlit Cloud)."
    )
    st.divider()

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Autenticação Google", "Ativa", delta=user["perfil"])
    with col2:
        st.metric("Python Runtime", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    with col3:
        st.metric("Streamlit", st.__version__)

    st.subheader("Conectividade com PostgreSQL (Supabase)")
    if not is_database_configured():
        st.warning(
            "A URL do banco PostgreSQL ainda não foi configurada em `[database].url` "
            "no arquivo `.streamlit/secrets.toml` (ou nos Secrets do Streamlit Cloud)."
        )
    else:
        if st.button("Testar conexão agora", type="secondary"):
            st.cache_resource.clear()

        result = test_connection()
        if result["ok"]:
            st.success("Conexão com PostgreSQL no Supabase validada com sucesso!")
            st.code(
                f"Hora do servidor (DB): {result['server_time']}\n"
                f"Versão PostgreSQL:    {result['pg_version']}",
                language="text",
            )
        else:
            st.error("Não foi possível conectar ao PostgreSQL no Supabase.")
            st.code(result["error"] or "Erro desconhecido", language="text")

    st.info(
        "Próximo marco do projeto: **Fase 3 (Modelagem MER + Script SQL no Supabase)** "
        "seguida da **Fase 4 (Cadastros Base e Estoque)**."
    )


def main() -> None:
    if not is_logged_in():
        render_login_screen()
        return

    user = get_current_user()
    assert user is not None

    with st.sidebar:
        st.markdown("### 🏍️ Oficina JM")
        st.caption("ERP & Business Intelligence")
        st.divider()
        st.markdown(f"**Usuário:** {user['name']}")
        st.caption(user["email"])
        st.markdown(f"**Perfil:** `{user['perfil']}`")
        if st.button("Sair", use_container_width=True):
            logout()
        st.divider()
        st.caption("Módulos em construção conforme `docs/plano-de-acao.md`.")

    render_infrastructure_status(user)


if __name__ == "__main__":
    main()
