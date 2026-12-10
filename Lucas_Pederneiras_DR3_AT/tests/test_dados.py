import pandas as pd
import pytest
import requests

from app.core import dados

PARTIDA_EXEMPLO = 3869685  # Argentina x França, final da Copa de 2022


@pytest.fixture(autouse=True)
def cache_limpo():
    dados.limpar_cache()
    yield
    dados.limpar_cache()


def _falhar_com(erro):
    def falhar(**_):
        raise erro

    return falhar


def _erro_http(status):
    resposta = requests.Response()
    resposta.status_code = status
    return requests.HTTPError(response=resposta)


@pytest.mark.parametrize("match_id", [0, -1, "3869685", 1.5, True, None])
def test_id_invalido(match_id):
    with pytest.raises(dados.IdPartidaInvalido):
        dados.obter_dados_partida(match_id)


@pytest.mark.parametrize(
    "erro, esperado",
    [
        (_erro_http(404), dados.PartidaNaoEncontrada),
        (_erro_http(500), dados.FonteDadosIndisponivel),
        (requests.ConnectionError(), dados.FonteDadosIndisponivel),
    ],
)
def test_erros_da_fonte(monkeypatch, erro, esperado):
    monkeypatch.setattr(dados.sb, "events", _falhar_com(erro))
    with pytest.raises(esperado):
        dados.obter_dados_partida(123)


def test_ordena_eventos_e_protege_o_cache(monkeypatch):
    chamadas = []

    def eventos(**_):
        chamadas.append(1)
        return pd.DataFrame({"index": [2, 1], "type": ["Pass", "Starting XI"]})

    monkeypatch.setattr(dados.sb, "events", eventos)
    monkeypatch.setattr(dados.sb, "lineups", lambda **_: {"A": pd.DataFrame({"x": [1]})})

    primeira = dados.obter_dados_partida(123)
    assert list(primeira.eventos["index"]) == [1, 2]

    primeira.eventos.loc[0, "type"] = "alterado"
    segunda = dados.obter_dados_partida(123)
    assert segunda.eventos.loc[0, "type"] == "Starting XI"
    assert len(chamadas) == 1


@pytest.mark.rede
def test_partida_real():
    partida = dados.obter_dados_partida(PARTIDA_EXEMPLO)
    assert set(partida.escalacoes) == {"Argentina", "France"}
    assert partida.eventos["index"].is_monotonic_increasing
    assert {"Pass", "Shot", "Substitution"} <= set(partida.eventos["type"])


@pytest.mark.rede
def test_partida_inexistente():
    with pytest.raises(dados.PartidaNaoEncontrada):
        dados.obter_dados_partida(1)
