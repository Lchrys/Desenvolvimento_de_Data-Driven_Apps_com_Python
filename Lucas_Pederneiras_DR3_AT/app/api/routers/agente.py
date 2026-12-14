"""Rota do agente ReAct."""

from fastapi import APIRouter

from app.api.erros import documentar
from app.api.models import entradas, saidas
from app.api.services import partidas as servico

router = APIRouter(tags=["Agente"])


@router.post(
    "/agent",
    response_model=saidas.RespostaAgente,
    summary="Pergunta ao agente ReAct",
    responses=documentar("/agent", 404, 429, 502, 503),
)
def agent(pedido: entradas.AgenteEntrada):
    """Responde perguntas sobre a partida, mostrando os passos do raciocínio."""
    return servico.agente(pedido)
