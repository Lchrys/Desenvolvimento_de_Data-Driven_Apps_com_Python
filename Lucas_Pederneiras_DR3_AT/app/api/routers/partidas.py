"""Rotas sobre a partida: sumarização, narração e eventos."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.erros import documentar
from app.api.models import entradas, saidas
from app.api.services import partidas as servico

router = APIRouter(tags=["Partida"])


@router.post(
    "/match_summary",
    response_model=saidas.Resumo,
    summary="Resumo da partida",
    responses=documentar("/match_summary", 404, 429, 502, 503),
)
def match_summary(pedido: entradas.ResumoEntrada):
    """Transforma os eventos principais em um texto descritivo, usando o LLM."""
    return servico.resumo(pedido)


@router.post(
    "/narrative",
    response_model=saidas.Narracao,
    summary="Narração personalizada",
    responses=documentar("/narrative", 404, 429, 502, 503),
)
def narrative(pedido: entradas.NarracaoEntrada):
    """Narra a partida no estilo formal, humorístico ou técnico."""
    return servico.narracao(pedido)


@router.get(
    "/match_events",
    response_model=saidas.Eventos,
    summary="Eventos principais",
    responses=documentar("/match_events", 404, 409, 503),
)
def match_events(
    match_id: Annotated[int, Query(gt=0, examples=[3869685])],
    tipo: Annotated[
        list[entradas.TipoEvento] | None, Query(description="Pode ser repetido")
    ] = None,
    time: Annotated[str | None, Query(examples=["Argentina"])] = None,
    periodo: Annotated[int | None, Query(ge=1, le=5, description="5: disputa de pênaltis")] = None,
    jogador: Annotated[str | None, Query(description=entradas.DESCRICAO_JOGADOR)] = None,
):
    """Gols, cartões, substituições e placar, com filtros opcionais."""
    return servico.eventos(match_id, tipo, time, periodo, jogador)


@router.get(
    "/team_stats",
    response_model=saidas.EstatisticasTimes,
    summary="Números dos times",
    responses=documentar("/team_stats", 404, 503),
)
def team_stats(
    match_id: Annotated[int, Query(gt=0, examples=[3869685])],
    periodo: Annotated[int | None, Query(ge=1, le=4, description=entradas.DESCRICAO_PERIODO)] = None,
):
    """Totais de cada time, no jogo todo ou em um período."""
    return servico.estatisticas_times(match_id, periodo)
