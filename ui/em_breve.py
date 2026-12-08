"""Telas placeholder para módulos programados na Fase 7 (2ª VA)."""

import streamlit as st

from ui.components import render_header


def render_placeholder(titulo: str, fase: str, descricao: str) -> None:
    render_header(titulo, f"Previsto na {fase} do Plano de Ação.")
    with st.container(border=True):
        st.markdown("#### Módulo em preparação")
        st.write(descricao)
