"""Tela informativa limpa para módulos analíticos em preparação."""

import streamlit as st

from ui.components import render_header


def render_placeholder(titulo: str, subtitulo: str, descricao: str) -> None:
    render_header(titulo, subtitulo)
    with st.container(border=True):
        st.markdown("#### Painel em preparação")
        st.write(descricao)
