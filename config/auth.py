"""Autenticação via Google OAuth (OIDC nativo do Streamlit) e perfil RBAC inicial."""

from typing import Any

import streamlit as st


def is_auth_configured() -> bool:
    """Verifica se os parâmetros OAuth do Google estão configurados em st.secrets."""
    try:
        auth = st.secrets.get("auth", {})
        google = auth.get("google", {})
        client_id = str(google.get("client_id", "")).strip()
        client_secret = str(google.get("client_secret", "")).strip()
        cookie_secret = str(auth.get("cookie_secret", "")).strip()
        return (
            bool(client_id)
            and bool(client_secret)
            and bool(cookie_secret)
            and "SEU_GOOGLE_CLIENT_ID" not in client_id
            and "SUBSTITUA_POR" not in cookie_secret
        )
    except Exception:
        return False


def is_logged_in() -> bool:
    """Retorna True se existe um usuário autenticado na sessão atual."""
    if not is_auth_configured():
        return False
    return bool(getattr(st.user, "is_logged_in", False))


def resolve_initial_profile(email: str) -> str:
    """Resolve o perfil inicial RBAC a partir da lista admin_emails em st.secrets."""
    app_cfg = st.secrets.get("app", {})
    admin_emails = {
        str(item).strip().lower() for item in app_cfg.get("admin_emails", [])
    }
    if email.strip().lower() in admin_emails:
        return "ADMIN"
    return str(app_cfg.get("default_profile", "ATENDENTE")).strip().upper()


def get_current_user() -> dict[str, Any] | None:
    """Retorna os metadados padronizados do usuário Google autenticado."""
    if not is_logged_in():
        return None

    email = str(getattr(st.user, "email", "") or "").strip().lower()
    name = str(getattr(st.user, "name", "") or email or "Usuário").strip()
    picture = getattr(st.user, "picture", None)

    return {
        "email": email,
        "name": name,
        "picture": picture,
        "perfil": resolve_initial_profile(email),
    }


def login_google() -> None:
    """Dispara o fluxo de login OAuth 2.0 / OIDC com a conta Google."""
    st.login("google")


def logout() -> None:
    """Encerra a sessão autenticada do usuário."""
    st.logout()
