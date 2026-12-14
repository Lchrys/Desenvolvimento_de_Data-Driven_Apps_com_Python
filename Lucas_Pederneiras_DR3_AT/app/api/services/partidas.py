"""Liga as rotas ao núcleo: busca os dados e monta os modelos de saída."""

from app.agent.agente import perguntar
from app.api.models import entradas, saidas
from app.core.dados import obter_dados_partida
from app.core.eventos import eventos_principais, filtrar, placar
from app.core.jogadores import (
    comparar_jogadores,
    encontrar_jogador,
    listar_jogadores,
    perfil_jogador,
    ranking_jogadores,
    totais_dos_times,
)
from app.llm.textos import analisar_jogador, narrar_partida, resumir_partida


def resumo(pedido: entradas.ResumoEntrada) -> saidas.Resumo:
    dados = obter_dados_partida(pedido.match_id)
    return saidas.Resumo(
        match_id=pedido.match_id, placar=placar(dados), resumo=resumir_partida(dados)
    )


def narracao(pedido: entradas.NarracaoEntrada) -> saidas.Narracao:
    dados = obter_dados_partida(pedido.match_id)
    return saidas.Narracao(
        match_id=pedido.match_id,
        estilo=pedido.estilo,
        narracao=narrar_partida(dados, pedido.estilo),
    )


def eventos(
    match_id: int,
    tipos: list[str] | None,
    time: str | None,
    periodo: int | None,
    jogador: str | None,
) -> saidas.Eventos:
    dados = obter_dados_partida(match_id)
    jogador_id = encontrar_jogador(dados, jogador)["jogador_id"] if jogador else None
    lista = filtrar(eventos_principais(dados), tipos, time, periodo, jogador_id)
    return saidas.Eventos(
        match_id=match_id,
        placar=placar(dados),
        total=len(lista),
        eventos=[saidas.Evento.model_validate(e) for e in lista],
    )


def jogadores(match_id: int) -> saidas.Jogadores:
    lista = listar_jogadores(obter_dados_partida(match_id))
    return saidas.Jogadores(match_id=match_id, total=len(lista), jogadores=lista)


def perfil(pedido: entradas.PerfilEntrada) -> saidas.Perfil:
    dados = obter_dados_partida(pedido.match_id)
    resultado = perfil_jogador(dados, pedido.jogador, pedido.periodo)
    if pedido.incluir_analise:
        resultado["analise"] = analisar_jogador(dados, resultado["jogador_id"], pedido.periodo)
    return saidas.Perfil(**resultado)


def comparacao(pedido: entradas.ComparacaoEntrada) -> saidas.Comparacao:
    dados = obter_dados_partida(pedido.match_id)
    resultado = comparar_jogadores(dados, pedido.jogador_a, pedido.jogador_b, pedido.periodo)
    return saidas.Comparacao(match_id=pedido.match_id, **resultado)


def agente(pedido: entradas.AgenteEntrada) -> saidas.RespostaAgente:
    dados = obter_dados_partida(pedido.match_id)
    resultado = perguntar(dados, pedido.pergunta, pedido.conversa_id)
    return saidas.RespostaAgente(
        match_id=pedido.match_id,
        conversa_id=resultado.conversa_id,
        resposta=resultado.resposta,
        passos=[saidas.Passo.model_validate(p) for p in resultado.passos],
    )


def estatisticas_times(match_id: int, periodo: int | None) -> saidas.EstatisticasTimes:
    dados = obter_dados_partida(match_id)
    return saidas.EstatisticasTimes(
        match_id=match_id, periodo=periodo, times=totais_dos_times(dados, periodo)
    )


def ranking(
    match_id: int, metrica: str, periodo: int | None, time: str | None, quantidade: int
) -> saidas.Ranking:
    dados = obter_dados_partida(match_id)
    resultado = ranking_jogadores(dados, metrica, periodo, time, quantidade)
    return saidas.Ranking(match_id=match_id, **resultado)
