"""Interface Streamlit.

Execução, dentro da pasta do projeto:
    python -m streamlit run app/ui/streamlit_app.py
"""

import sys
from pathlib import Path

# Permite "from app..." também quando o executável do Streamlit é chamado direto
RAIZ = str(Path(__file__).resolve().parents[2])
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import streamlit as st  # noqa: E402

from app.core import dados as fonte  # noqa: E402
from app.core.eventos import placar  # noqa: E402
from app.ui import abas  # noqa: E402
from app.ui.seletor import procurar_partida  # noqa: E402

PARTIDA_EXEMPLO = 3869685

st.set_page_config(page_title="Análise de partidas", page_icon="⚽", layout="wide")

with st.sidebar:
    st.title("⚽ Análise de partidas")
    st.session_state.setdefault("id_partida", PARTIDA_EXEMPLO)
    procurar_partida()
    with st.form("selecao"):
        informado = st.number_input(
            "ID da partida (StatsBomb)", min_value=1, step=1, key="id_partida"
        )
        carregar = st.form_submit_button("Carregar partida", type="primary", width="stretch")
    if carregar or "match_id" not in st.session_state:
        st.session_state["match_id"] = int(informado)
    st.caption(f"Exemplo: {PARTIDA_EXEMPLO}, final da Copa de 2022.")
    st.caption("Dados abertos da StatsBomb.")

try:
    with st.spinner("Carregando a partida..."):
        partida = fonte.obter_dados_partida(st.session_state["match_id"])
except fonte.ErroDados as erro:
    st.error(str(erro))
    st.stop()

resultado = placar(partida)
casa, fora = resultado["times"]
esquerda, direita = st.columns(2)
esquerda.metric(f"{casa} (mandante)", resultado["gols"][casa], border=True)
direita.metric(f"{fora} (visitante)", resultado["gols"][fora], border=True)
if resultado["penaltis"]:
    st.caption(
        f"Disputa de pênaltis: {casa} {resultado['penaltis'][casa]} x "
        f"{resultado['penaltis'][fora]} {fora}"
    )

paginas = {
    "Visão geral": abas.visao_geral,
    "Eventos": abas.eventos,
    "Jogadores": abas.jogadores,
    "Comparação": abas.comparacao,
    "Resumo e narração": abas.textos,
    "Agente": abas.agente,
}
for aba, desenhar in zip(st.tabs(list(paginas)), paginas.values()):
    with aba:
        desenhar(partida)
