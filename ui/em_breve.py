"""Telas placeholder para módulos programados nas Fases 5 e 7."""

import streamlit as st

from ui.components import render_header


def render_placeholder(titulo: str, fase: str, descricao: str) -> None:
    render_header(titulo, f"Previsto na {fase} do Plano de Ação.")
    st.info(descricao)
