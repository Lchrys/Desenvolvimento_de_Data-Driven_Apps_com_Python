"""Conteúdo de cada aba. Usa o núcleo diretamente, sem depender da API."""

import uuid

import pandas as pd
import streamlit as st

from app.agent.agente import perguntar
from app.core.dados import DadosPartida
from app.core.eventos import eventos_principais, filtrar, times_da_partida
from app.core.jogadores import (
    METRICAS,
    comparar_jogadores,
    listar_jogadores,
    perfil_jogador,
    tabela_estatisticas,
)
from app.llm.cliente import ErroLLM
from app.llm.textos import analisar_jogador, narrar_partida, resumir_partida
from app.ui import graficos
from app.ui.rotulos import ESTILOS, EVENTOS, PERIODOS
from app.ui.rotulos import METRICAS as NOMES

# Rótulo curto do botão -> pergunta enviada
EXEMPLOS = {
    "Quem deu mais passes?": "Quem deu mais passes na partida?",
    "Quem mais finalizou no 1º tempo?": (
        "Qual jogador teve mais finalizações no primeiro tempo?"
    ),
    "Compare os artilheiros": "Compare os dois jogadores que mais marcaram.",
}


def _tabela_de_eventos(lista) -> pd.DataFrame:
    linhas = []
    for e in lista:
        if e.tipo == "substituicao":
            complemento = f"entra {e.substituto}"
        elif e.assistente:
            complemento = f"assistência de {e.assistente}"
        else:
            complemento = e.detalhe or ""
        if e.assistente and e.detalhe:
            complemento = f"{e.detalhe}, {complemento}"
        linhas.append(
            {
                "Minuto": "—" if e.periodo == 5 else f"{e.minuto}'",
                "Período": PERIODOS[e.periodo],
                "Evento": EVENTOS[e.tipo],
                "Time": e.time,
                "Jogador": e.jogador,
                "Complemento": complemento,
            }
        )
    return pd.DataFrame(linhas)


def _mostrar_eventos(lista) -> None:
    # Colunas curtas estreitas, para o complemento aparecer inteiro
    st.dataframe(
        _tabela_de_eventos(lista),
        hide_index=True,
        width="stretch",
        column_config={
            "Minuto": st.column_config.TextColumn(width=60),
            "Time": st.column_config.TextColumn(width=90),
            "Complemento": st.column_config.TextColumn(width=260),
        },
    )


def _escolher_periodo(dados: DadosPartida, chave: str) -> int | None:
    disputados = sorted(int(p) for p in dados.eventos["period"].unique() if p != 5)
    return st.selectbox(
        "Período",
        [None, *disputados],
        format_func=lambda p: "Jogo todo" if p is None else PERIODOS[p],
        key=chave,
    )


def _escolher_jogador(dados: DadosPartida, rotulo: str, chave: str, posicao: int = 0) -> int:
    """Seleção entre quem entrou em campo, dos que mais finalizaram para os demais."""
    tabela = tabela_estatisticas(dados).sort_values(
        ["gols", "finalizacoes", "minutos"], ascending=False
    )
    nomes = {j["jogador_id"]: f"{j['nome']} ({j['time']})" for j in listar_jogadores(dados)}
    opcoes = [int(i) for i in tabela["jogador_id"]]
    return st.selectbox(
        rotulo,
        opcoes,
        index=min(posicao, len(opcoes) - 1),
        format_func=nomes.get,
        key=chave,
    )


def visao_geral(dados: DadosPartida) -> None:
    times = times_da_partida(dados)

    st.subheader("Lances principais")
    principais = [e for e in eventos_principais(dados) if e.tipo != "substituicao"]
    if principais:
        _mostrar_eventos(principais)
    else:
        st.info("A partida não teve gols nem cartões.")

    st.subheader("Números dos times")
    metricas = [
        "finalizacoes", "finalizacoes_no_alvo", "xg", "passes_certos",
        "desarmes", "interceptacoes", "dribles_certos", "faltas_cometidas",
    ]
    somas = tabela_estatisticas(dados).groupby("time")[metricas].sum().round(2)
    valores = {time: {m: somas.at[time, m] for m in metricas} for time in times}
    st.plotly_chart(graficos.paineis(valores, metricas, graficos.CORES_TIMES), width="stretch")
    with st.expander("Ver como tabela"):
        st.dataframe(somas.loc[times].rename(columns=NOMES).T, width="stretch")


def eventos(dados: DadosPartida) -> None:
    times = times_da_partida(dados)
    todos = eventos_principais(dados)
    jogadores = {e.jogador_id: e.jogador for e in todos}

    colunas = st.columns(4)
    tipos = colunas[0].multiselect(
        "Tipo de evento", list(EVENTOS), format_func=EVENTOS.get, placeholder="Todos",
        key="filtro_tipos",
    )
    time = colunas[1].selectbox(
        "Time", [None, *times], format_func=lambda t: t or "Os dois", key="filtro_time"
    )
    periodo = colunas[2].selectbox(
        "Período",
        [None, *sorted({e.periodo for e in todos})],
        format_func=lambda p: "Todos" if p is None else PERIODOS[p],
        key="filtro_periodo",
    )
    jogador_id = colunas[3].selectbox(
        "Jogador",
        [None, *sorted(jogadores, key=jogadores.get)],
        format_func=lambda i: "Todos" if i is None else jogadores[i],
        key="filtro_jogador",
    )

    lista = filtrar(todos, tipos, time, periodo, jogador_id)
    st.caption(f"{len(lista)} evento(s)")
    if lista:
        _mostrar_eventos(lista)
    else:
        st.info("Nenhum evento com esses filtros.")


def jogadores(dados: DadosPartida) -> None:
    st.subheader("Perfil do jogador")
    esquerda, direita = st.columns([2, 1])
    with esquerda:
        jogador_id = _escolher_jogador(dados, "Jogador", "perfil_jogador")
    with direita:
        periodo = _escolher_periodo(dados, "perfil_periodo")

    perfil = perfil_jogador(dados, jogador_id, periodo)
    numeros = perfil["estatisticas"]
    st.markdown(
        f"**{perfil['nome_completo']}** · {perfil['time']} · camisa {perfil['camisa']} · "
        f"{'titular' if perfil['titular'] else 'saiu do banco'}"
    )
    destaques = ["minutos", "gols", "assistencias", "finalizacoes", "passes", "desarmes"]
    for coluna, metrica in zip(st.columns(len(destaques)), destaques):
        coluna.metric(NOMES[metrica], numeros[metrica])
    with st.expander("Todas as estatísticas"):
        st.dataframe(
            pd.DataFrame(
                {"Estatística": [NOMES[m] for m in METRICAS],
                 "Valor": [float(numeros[m]) for m in METRICAS]}
            ),
            hide_index=True,
            width="stretch",
        )

    gerados = st.session_state.setdefault("textos", {})
    chave = (dados.match_id, "jogador", jogador_id, periodo)
    if st.button("Gerar análise do jogador", type="primary"):
        try:
            with st.spinner("Analisando a atuação..."):
                gerados[chave] = analisar_jogador(dados, jogador_id, periodo)
        except ErroLLM as erro:
            st.error(str(erro))
    if analise := gerados.get(chave):
        st.markdown(analise)

    st.subheader("Ranking da partida")
    esquerda, meio, direita = st.columns([2, 1, 1])
    metrica = esquerda.selectbox(
        "Estatística", METRICAS, index=METRICAS.index("passes"), format_func=NOMES.get,
        key="ranking_metrica",
    )
    with meio:
        periodo_ranking = _escolher_periodo(dados, "ranking_periodo")
    quantidade = direita.slider("Quantos jogadores", 5, 20, 10, key="ranking_quantidade")

    tabela = tabela_estatisticas(dados, periodo_ranking)
    com_registro = tabela[tabela[metrica] > 0]
    if com_registro.empty:
        st.info("Nenhum jogador registrou essa estatística no período.")
    else:
        st.plotly_chart(
            graficos.ranking(com_registro, metrica, times_da_partida(dados), quantidade),
            width="stretch",
        )

    st.markdown("**Todos os jogadores** (clique no título de uma coluna para ordenar)")
    st.dataframe(
        tabela[["nome", "time", *METRICAS]].rename(
            columns={"nome": "Jogador", "time": "Time", **NOMES}
        ),
        hide_index=True,
        width="stretch",
    )


def comparacao(dados: DadosPartida) -> None:
    esquerda, meio, direita = st.columns([2, 2, 1])
    with esquerda:
        a = _escolher_jogador(dados, "Primeiro jogador", "comparar_a", 0)
    with meio:
        b = _escolher_jogador(dados, "Segundo jogador", "comparar_b", 1)
    with direita:
        periodo = _escolher_periodo(dados, "comparar_periodo")

    if a == b:
        st.warning("Escolha dois jogadores diferentes.")
        return

    resultado = comparar_jogadores(dados, a, b, periodo)
    nome_a, nome_b = resultado["jogador_a"]["nome"], resultado["jogador_b"]["nome"]
    valores = {
        nome_a: resultado["jogador_a"]["estatisticas"],
        nome_b: resultado["jogador_b"]["estatisticas"],
    }
    metricas = [
        "gols", "finalizacoes", "finalizacoes_no_alvo", "xg",
        "passes_certos", "precisao_passes", "dribles_certos", "desarmes",
    ]
    st.plotly_chart(
        graficos.paineis(valores, metricas, graficos.CORES_JOGADORES), width="stretch"
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Estatística": NOMES[c["metrica"]],
                    nome_a: float(c["valor_a"]),
                    nome_b: float(c["valor_b"]),
                    "Melhor": c["melhor"] or "empate",
                }
                for c in resultado["comparacao"]
            ]
        ),
        hide_index=True,
        width="stretch",
    )


def textos(dados: DadosPartida) -> None:
    # Os textos ficam guardados para não chamar o modelo a cada clique na página
    gerados = st.session_state.setdefault("textos", {})

    st.subheader("Resumo da partida")
    if st.button("Gerar resumo", type="primary"):
        try:
            with st.spinner("Escrevendo o resumo..."):
                gerados[(dados.match_id, "resumo")] = resumir_partida(dados)
        except ErroLLM as erro:
            st.error(str(erro))
    if texto := gerados.get((dados.match_id, "resumo")):
        st.markdown(texto)

    st.subheader("Narração personalizada")
    estilo = st.radio("Estilo", list(ESTILOS), format_func=ESTILOS.get, horizontal=True)
    if st.button("Gerar narração", type="primary"):
        try:
            with st.spinner("Narrando..."):
                gerados[(dados.match_id, estilo)] = narrar_partida(dados, estilo)
        except ErroLLM as erro:
            st.error(str(erro))
    if texto := gerados.get((dados.match_id, estilo)):
        st.markdown(texto)

    st.caption("Textos gerados por IA podem conter imprecisões. Confira os números nas outras abas.")


def _mostrar_passos(passos) -> None:
    if not passos:
        return
    with st.expander(f"Raciocínio do agente ({len(passos)} passo(s))"):
        for numero, passo in enumerate(passos, start=1):
            st.markdown(f"**{numero}. Pensamento:** {passo.pensamento}")
            st.markdown(f"**Ação:** `{passo.ferramenta}` {passo.argumentos}")
            st.markdown("**Observação:**")
            st.code(passo.observacao, language="json", wrap_lines=True, height=150)


def agente(dados: DadosPartida) -> None:
    conversas = st.session_state.setdefault("conversas", {})

    def nova_conversa():
        return {"id": uuid.uuid4().hex, "mensagens": []}

    conversa = conversas.setdefault(dados.match_id, nova_conversa())

    st.caption("Pergunte sobre esta partida. O agente lembra das últimas 3 perguntas.")
    colunas = st.columns(len(EXEMPLOS))
    escolhida = None
    for coluna, (rotulo, exemplo) in zip(colunas, EXEMPLOS.items()):
        if coluna.button(rotulo, help=exemplo, width="stretch"):
            escolhida = exemplo
    if conversa["mensagens"] and st.button("Nova conversa"):
        conversas[dados.match_id] = nova_conversa()
        st.rerun()

    historico = st.container()
    pergunta = st.chat_input("Ex.: quem fez mais desarmes no segundo tempo?", max_chars=500)
    pergunta = pergunta or escolhida

    with historico:
        for mensagem in conversa["mensagens"]:
            with st.chat_message(mensagem["autor"]):
                st.markdown(mensagem["texto"])
                _mostrar_passos(mensagem.get("passos"))

        if not pergunta:
            return
        with st.chat_message("user"):
            st.markdown(pergunta)
        with st.chat_message("assistant"):
            try:
                with st.spinner("Consultando os dados..."):
                    resposta = perguntar(dados, pergunta, conversa["id"])
            except ErroLLM as erro:
                st.error(str(erro))
                return
            st.markdown(resposta.resposta)
            _mostrar_passos(resposta.passos)

    conversa["mensagens"] += [
        {"autor": "user", "texto": pergunta},
        {"autor": "assistant", "texto": resposta.resposta, "passos": resposta.passos},
    ]
