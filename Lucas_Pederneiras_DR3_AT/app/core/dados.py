"""Acesso aos dados abertos da StatsBomb.

Uso pela linha de comando:
    python -m app.core.dados 3869685
"""

import sys
import warnings
from dataclasses import dataclass
from functools import lru_cache

import pandas as pd
import requests
from statsbombpy import sb
from statsbombpy.api_client import NoAuthWarning

# Os dados abertos não pedem credencial; o aviso da biblioteca é esperado.
warnings.filterwarnings("ignore", category=NoAuthWarning)


class ErroDados(Exception):
    """Erro base do acesso aos dados."""


class IdPartidaInvalido(ErroDados):
    """O ID informado não é um número inteiro positivo."""


class PartidaNaoEncontrada(ErroDados):
    """Não há partida com o ID informado nos dados abertos."""


class FonteDadosIndisponivel(ErroDados):
    """Falha de rede ou da própria fonte de dados."""


@dataclass
class DadosPartida:
    """Dados brutos de uma partida.

    eventos: um evento por linha, em ordem cronológica.
    escalacoes: nome do time -> jogadores relacionados.
    """

    match_id: int
    eventos: pd.DataFrame
    escalacoes: dict[str, pd.DataFrame]


@lru_cache(maxsize=16)
def _baixar(match_id: int) -> DadosPartida:
    try:
        eventos = sb.events(match_id=match_id)
        escalacoes = sb.lineups(match_id=match_id)
    except requests.HTTPError as erro:
        if erro.response is not None and erro.response.status_code == 404:
            raise PartidaNaoEncontrada(
                f"Partida {match_id} não encontrada nos dados abertos da StatsBomb."
            ) from erro
        raise FonteDadosIndisponivel(
            "A fonte de dados respondeu com erro. Tente novamente em instantes."
        ) from erro
    except requests.RequestException as erro:
        raise FonteDadosIndisponivel(
            "Não foi possível acessar a fonte de dados. Verifique a conexão."
        ) from erro

    # A biblioteca agrupa os eventos por tipo; "index" é a ordem real da partida.
    eventos = eventos.sort_values("index").reset_index(drop=True)
    return DadosPartida(match_id, eventos, escalacoes)


def obter_dados_partida(match_id: int) -> DadosPartida:
    """Retorna os dados brutos da partida identificada por match_id."""
    if isinstance(match_id, bool) or not isinstance(match_id, int) or match_id <= 0:
        raise IdPartidaInvalido("O ID da partida deve ser um número inteiro positivo.")

    dados = _baixar(match_id)
    # Cópias: quem recebe pode alterar sem estragar o cache.
    return DadosPartida(
        dados.match_id,
        dados.eventos.copy(),
        {time: jogadores.copy() for time, jogadores in dados.escalacoes.items()},
    )


def limpar_cache() -> None:
    _baixar.cache_clear()


def _principal(argumentos: list[str]) -> int:
    if len(argumentos) != 1:
        print("Uso: python -m app.core.dados <match_id>")
        return 2
    try:
        dados = obter_dados_partida(int(argumentos[0]))
    except ValueError:
        print("O ID da partida deve ser um número inteiro positivo.")
        return 1
    except ErroDados as erro:
        print(erro)
        return 1

    # Os eventos "Starting XI" trazem o mandante primeiro; as escalações, não.
    times = dados.eventos.loc[dados.eventos["type"] == "Starting XI", "team"]
    print(f"Partida {dados.match_id}: {' x '.join(times)}")
    print(f"Eventos: {len(dados.eventos)}")
    colunas = ["period", "minute", "second", "type", "team", "player"]
    print(dados.eventos[colunas].head(10).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(_principal(sys.argv[1:]))
