"""Listas da barra lateral que preenchem o ID da partida."""

import streamlit as st

from app.core import catalogo
from app.core.dados import ErroDados


def _preencher_id(chave: str) -> None:
    if st.session_state[chave] is not None:
        st.session_state["id_partida"] = st.session_state[chave]


def procurar_partida() -> None:
    """Competição, temporada e partida; a escolha vai para o campo de ID."""
    st.markdown("**Procurar partida**")
    try:
        competicoes = catalogo.listar_competicoes()
        competicao = st.selectbox(
            "Competição", list(competicoes), index=None, placeholder="Escolha",
            key="competicao",
        )
        if competicao is None:
            return
        temporadas = competicoes[competicao]
        # A chave inclui a escolha anterior: trocar de competição zera as listas
        temporada = st.selectbox(
            "Temporada", list(temporadas), key=f"temporada_{competicao}"
        )
        partidas = catalogo.listar_partidas(*temporadas[temporada])
    except ErroDados as erro:
        st.caption(str(erro))
        return

    chave = f"partida_{competicao}_{temporada}"
    st.selectbox(
        "Partida", list(partidas), index=None, placeholder="Escolha",
        format_func=partidas.get, key=chave, on_change=_preencher_id, args=(chave,),
    )
    if st.session_state.get(chave) is not None:
        st.caption("ID preenchido abaixo. Clique em **Carregar partida**.")
