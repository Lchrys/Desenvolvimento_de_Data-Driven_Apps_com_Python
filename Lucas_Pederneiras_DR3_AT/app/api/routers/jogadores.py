"""Rotas sobre jogadores: lista, perfil e comparação."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.erros import documentar
from app.api.models import entradas, saidas
from app.api.services import partidas as servico

router = APIRouter(tags=["Jogadores"])


@router.get(
    "/match_players",
    response_model=saidas.Jogadores,
    summary="Jogadores relacionados",
    responses=documentar(404, 503),
)
def match_players(match_id: Annotated[int, Query(gt=0, examples=[3869685])]):
    """Lista quem foi relacionado, para saber os nomes aceitos."""
    return servico.jogadores(match_id)


@router.post(
    "/player_profile",
    response_model=saidas.Perfil,
    summary="Perfil do jogador",
    responses=documentar(404, 409, 429, 502, 503),
)
def player_profile(pedido: entradas.PerfilEntrada):
    """Estatísticas de um jogador na partida ou em um período, com análise opcional."""
    return servico.perfil(pedido)


@router.post(
    "/compare_players",
    response_model=saidas.Comparacao,
    summary="Comparação entre dois jogadores",
    responses=documentar(404, 409, 503),
)
def compare_players(pedido: entradas.ComparacaoEntrada):
    """Perfis lado a lado, indicando quem foi melhor em cada métrica."""
    return servico.comparacao(pedido)
