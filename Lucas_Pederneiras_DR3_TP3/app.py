"""Interface do Mala Pronta (Streamlit).

Para executar:  streamlit run app.py
"""
import uuid

import streamlit as st

from agente import criar_agente, mensagem_de_erro, perguntar

# (rótulo do botão, pergunta enviada ao agente)
EXEMPLOS = [
    ("🌤️ Clima", "Vou para Lisboa semana que vem, preciso de casaco?"),
    ("💱 Câmbio", "Quanto são 3000 euros em reais?"),
    ("📍 Destinos", "Me fale sobre Tóquio, quero conhecer a cidade."),
    ("🧮 Orçamento", "Tenho R$ 8000 para 5 dias em Tóquio, gastando 15000 ienes por dia. Sobra dinheiro?"),
]

AVATARES = {"user": "🧑‍✈️", "assistant": "🧳"}

# Estilo da página (CSS): banner com degradê, botões arredondados e chat em "cartões" (cores neutras servem para claro e escuro)
ESTILO = """
<style>
.banner {
    background: linear-gradient(135deg, #0E9AA7 0%, #1B6CA8 100%);
    color: white;
    padding: 28px 32px;
    border-radius: 18px;
    text-align: center;
    margin-bottom: 18px;
    box-shadow: 0 6px 18px rgba(14, 154, 167, 0.25);
}
.banner h1 { color: white; margin: 0; font-size: 2.2rem; }
.banner p { margin: 6px 0 0 0; font-size: 1.05rem; opacity: 0.92; }
div.stButton > button {
    border-radius: 14px;
    border: 1px solid #0E9AA7;
    padding: 10px 14px;
    transition: all 0.15s ease;
}
div.stButton > button:hover {
    background: #0E9AA7;
    color: white;
    transform: translateY(-2px);
    box-shadow: 0 4px 10px rgba(14, 154, 167, 0.3);
}
/* Botão "Nova conversa" fixo no rodapé, ao lado esquerdo da caixa de texto */
.st-key-nova_conversa {
    position: fixed;
    bottom: 4.1rem;
    left: max(1rem, calc(50vw - 360px));
    width: 150px;
    z-index: 1000;
}
[data-testid="stChatInput"] {
    margin-left: 160px;
    width: calc(100% - 160px);
}
[data-testid="stChatMessage"] {
    background: rgba(127, 127, 127, 0.10);  /* funciona nos temas claro e escuro */
    border-radius: 16px;
    border: 1px solid rgba(127, 127, 127, 0.25);
    padding: 12px 16px;
}
</style>
"""

st.set_page_config(page_title="Mala Pronta", page_icon="🧳", layout="centered")
st.markdown(ESTILO, unsafe_allow_html=True)

# Banner do topo
st.markdown(
    """
    <div class="banner">
        <h1>🧳 Mala Pronta</h1>
        <p>Seu assistente de planejamento de viagens.</p>
        <p>Consulte clima, câmbio, destinos e orçamento em uma única conversa.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# st.session_state guarda os dados entre as interações da página
if "agente" not in st.session_state:
    try:
        st.session_state.agente = criar_agente()
    except ValueError as erro:  # chave ausente
        st.error(str(erro))
        st.stop()
    except Exception as erro:  # qualquer outra falha ao iniciar
        st.error(f"Não foi possível iniciar o agente: {mensagem_de_erro(erro)}")
        st.stop()
    st.session_state.id_conversa = str(uuid.uuid4())
    st.session_state.historico = []  # lista de (papel, texto, passos)


def mostrar_mensagem(papel, texto, passos):
    """Desenha uma mensagem do chat e, se houver, os passos do raciocínio (ReAct)."""
    st.write(texto)
    if passos:
        with st.expander(f"🧠 Raciocínio do agente ({len(passos)} passos)"):
            for passo in passos:
                if passo.startswith("Pensamento:"):
                    st.markdown("💭 **" + passo.replace("Pensamento:", "Pensamento:**", 1))
                elif passo.startswith("Ação:"):
                    st.markdown("🔧 **" + passo.replace("Ação:", "Ação:**", 1))
                else:
                    st.markdown("👁️ **" + passo.replace("Observação:", "Observação:**", 1))


# Exemplos clicáveis, lado a lado
st.markdown("##### ✨ Experimente")
exemplo_clicado = None
colunas = st.columns(len(EXEMPLOS))
for coluna, (rotulo, texto_exemplo) in zip(colunas, EXEMPLOS):
    if coluna.button(rotulo, use_container_width=True, help=texto_exemplo):
        exemplo_clicado = texto_exemplo

# Botão para começar uma conversa nova (zera a memória).
# A "key" permite estilizá-lo no CSS acima para ficar ao lado da caixa de texto.
if st.button("🔄 Nova conversa", key="nova_conversa"):
    st.session_state.id_conversa = str(uuid.uuid4())  # novo id = memória zerada
    st.session_state.historico = []
    st.rerun()

st.divider()

# Mensagem de boas-vindas quando a conversa está vazia
aviso = st.empty()  # espaço reservado, para poder apagar a mensagem depois
if not st.session_state.historico:
    aviso.info("Olá! Pergunte sobre o clima, converta moedas, conheça um destino ou calcule o orçamento da viagem.")

# Mostra o histórico
for papel, texto, passos in st.session_state.historico:
    with st.chat_message(papel, avatar=AVATARES[papel]):
        mostrar_mensagem(papel, texto, passos)

# Entrada do usuário (digitada ou exemplo clicado)
pergunta = st.chat_input("Pergunte sobre sua viagem...") or exemplo_clicado

if pergunta:
    aviso.empty()  # some com a boas-vindas assim que a conversa começa
    st.session_state.historico.append(("user", pergunta, []))
    with st.chat_message("user", avatar=AVATARES["user"]):
        st.write(pergunta)

    with st.chat_message("assistant", avatar=AVATARES["assistant"]):
        with st.spinner("Consultando as ferramentas..."):
            try:
                resposta, passos = perguntar(
                    st.session_state.agente, pergunta, st.session_state.id_conversa
                )
            except Exception as erro:  # erro de rede, chave inválida, sem saldo...
                resposta, passos = f"Desculpe, {mensagem_de_erro(erro)}", []
        mostrar_mensagem("assistant", resposta, passos)

    st.session_state.historico.append(("assistant", resposta, passos))
