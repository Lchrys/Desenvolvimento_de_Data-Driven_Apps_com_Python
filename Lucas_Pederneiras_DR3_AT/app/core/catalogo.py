"""Lista de competições, temporadas e partidas, para achar o ID de um jogo."""

from functools import lru_cache

import pandas as pd
import requests
from statsbombpy import sb

# Importar "dados" também silencia o aviso de acesso sem credencial
from app.core.dados import FonteDadosIndisponivel


def _buscar(funcao, **argumentos) -> pd.DataFrame:
    try:
        return funcao(**argumentos)
    except requests.RequestException as erro:
        raise FonteDadosIndisponivel(
            "Não foi possível obter a lista de partidas. Informe o ID diretamente."
        ) from erro


@lru_cache(maxsize=1)
def _competicoes() -> pd.DataFrame:
    return _buscar(sb.competitions)


@lru_cache(maxsize=32)
def _partidas(competition_id: int, season_id: int) -> pd.DataFrame:
    return _buscar(sb.matches, competition_id=competition_id, season_id=season_id)


def listar_competicoes() -> dict[str, dict[str, tuple[int, int]]]:
    """Competição -> temporada (mais recente primeiro) -> (competition_id, season_id)."""
    tabela = _competicoes().sort_values(
        ["competition_name", "season_name"], ascending=[True, False]
    )
    competicoes: dict[str, dict[str, tuple[int, int]]] = {}
    for linha in tabela.itertuples():
        temporadas = competicoes.setdefault(linha.competition_name, {})
        temporadas[linha.season_name] = (int(linha.competition_id), int(linha.season_id))
    return competicoes


def listar_partidas(competition_id: int, season_id: int) -> dict[int, str]:
    """ID da partida -> descrição, em ordem de data."""
    tabela = _partidas(competition_id, season_id).sort_values("match_date")
    partidas = {}
    for jogo in tabela.itertuples():
        ano, mes, dia = str(jogo.match_date).split("-")
        partidas[int(jogo.match_id)] = (
            f"{dia}/{mes}/{ano} · {jogo.home_team} {jogo.home_score} x "
            f"{jogo.away_score} {jogo.away_team}"
        )
    return partidas
