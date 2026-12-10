"""Partida inventada, usada nos testes que não acessam a internet."""

import pandas as pd
import pytest

from app.core.dados import DadosPartida


def _evento(index, type, minute=0, second=0, period=1, team="Azul", player_id=None, **extras):
    return {
        "id": f"e{index}", "index": index, "type": type, "period": period,
        "minute": minute, "second": second, "team": team, "player_id": player_id,
        "player": f"Jogador {player_id}", **extras,
    }


def _escalacao(ids):
    return {"lineup": [{"player": {"id": i}} for i in ids]}


@pytest.fixture
def partida():
    linhas = [
        _evento(1, "Starting XI", team="Azul", tactics=_escalacao([1, 2])),
        _evento(2, "Starting XI", team="Verde", tactics=_escalacao([4, 5])),
        _evento(3, "Own Goal Against", minute=9, team="Verde", player_id=4),
        _evento(4, "Foul Committed", minute=30, team="Verde", player_id=5,
                foul_committed_card="Red Card"),
        _evento(5, "Substitution", minute=45, period=2, player_id=2,
                substitution_replacement_id=3),
        _evento(6, "Half End", minute=45),
        _evento(7, "Half End", minute=90, period=2),
    ]
    elencos = {
        time: pd.DataFrame(
            [
                {"player_id": i, "player_name": nome, "player_nickname": None, "jersey_number": i}
                for i, nome in lista
            ]
        )
        for time, lista in {
            "Azul": [(1, "João Silva"), (2, "Pedro Silva"), (3, "Caio Souza")],
            "Verde": [(4, "André Lima"), (5, "Bruno Reis"), (6, "Reserva Santos")],
        }.items()
    }
    return DadosPartida(1, pd.DataFrame(linhas), elencos)
