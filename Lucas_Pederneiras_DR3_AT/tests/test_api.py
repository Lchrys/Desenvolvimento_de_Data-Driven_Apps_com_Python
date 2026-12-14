"""Testes dos endpoints com a partida inventada e um modelo simulado."""

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake import FakeListLLM

from app.api.erros import EXEMPLOS
from app.api.main import app
from app.api.models import saidas
from app.api.services import partidas as servico
from app.core import dados
from app.llm import cliente

api = TestClient(app)


@pytest.fixture(autouse=True)
def sem_rede_nem_chave(monkeypatch, partida):
    monkeypatch.setattr(servico, "obter_dados_partida", lambda _: partida)
    monkeypatch.setattr(cliente, "criar_llm", lambda *_: FakeListLLM(responses=["Texto."]))


def test_match_summary():
    resposta = api.post("/match_summary", json={"match_id": 1})
    assert resposta.status_code == 200
    assert resposta.json()["resumo"] == "Texto."
    assert resposta.json()["placar"]["gols"] == {"Azul": 1, "Verde": 0}


@pytest.mark.parametrize("estilo", ["formal", "humoristico", "tecnico"])
def test_narrative(estilo):
    resposta = api.post("/narrative", json={"match_id": 1, "estilo": estilo})
    assert resposta.status_code == 200
    assert resposta.json()["narracao"].startswith("Texto.")


def test_player_profile():
    resposta = api.post("/player_profile", json={"match_id": 1, "jogador": "joao"})
    assert resposta.status_code == 200
    assert resposta.json()["nome"] == "João Silva"
    assert resposta.json()["estatisticas"]["minutos"] == 90


def test_compare_players():
    corpo = {"match_id": 1, "jogador_a": "João Silva", "jogador_b": 5}
    resposta = api.post("/compare_players", json=corpo)
    assert resposta.status_code == 200
    assert resposta.json()["jogador_b"]["nome"] == "Bruno Reis"
    assert len(resposta.json()["comparacao"]) == 19


def test_match_events_com_filtro():
    resposta = api.get("/match_events", params={"match_id": 1, "tipo": ["cartao_vermelho"]})
    assert resposta.status_code == 200
    assert [e["jogador"] for e in resposta.json()["eventos"]] == ["Bruno Reis"]


def test_match_players():
    assert api.get("/match_players", params={"match_id": 1}).json()["total"] == 6


@pytest.mark.parametrize(
    "rota, corpo",
    [
        ("/match_summary", {}),
        ("/match_summary", {"match_id": 0}),
        ("/match_summary", {"match_id": "abc"}),
        ("/match_summary", {"match_id": 1, "extra": 1}),
        ("/narrative", {"match_id": 1, "estilo": "poetico"}),
        ("/player_profile", {"match_id": 1, "jogador": "João", "periodo": 5}),
        ("/compare_players", {"match_id": 1, "jogador_a": 1, "jogador_b": "João Silva"}),
    ],
)
def test_entradas_invalidas(rota, corpo):
    assert api.post(rota, json=corpo).status_code == 422


def test_jogador_ambiguo_lista_as_opcoes():
    resposta = api.post("/player_profile", json={"match_id": 1, "jogador": "Silva"})
    assert resposta.status_code == 409
    assert resposta.json()["candidatos"] == ["João Silva", "Pedro Silva"]


def test_jogador_inexistente():
    resposta = api.post("/player_profile", json={"match_id": 1, "jogador": "Zico"})
    assert resposta.status_code == 404


@pytest.mark.parametrize(
    "erro, status",
    [(dados.PartidaNaoEncontrada("x"), 404), (dados.FonteDadosIndisponivel("x"), 503)],
)
def test_erros_dos_dados(monkeypatch, erro, status):
    def falhar(_):
        raise erro

    monkeypatch.setattr(servico, "obter_dados_partida", falhar)
    assert api.post("/match_summary", json={"match_id": 9}).status_code == status


@pytest.mark.parametrize(
    "erro, status",
    [
        (cliente.LLMNaoConfigurado("x"), 503),
        (cliente.LLMLimiteExcedido("x"), 429),
        (cliente.LLMRespostaInvalida("x"), 502),
    ],
)
def test_erros_do_modelo(monkeypatch, erro, status):
    def falhar(*_):
        raise erro

    monkeypatch.setattr(cliente, "criar_llm", falhar)
    resposta = api.post("/match_summary", json={"match_id": 1})
    assert resposta.status_code == status
    assert resposta.json() == {"detail": "x"}


def test_documentacao():
    esquema = api.get("/openapi.json").json()
    assert {
        "/match_summary", "/player_profile", "/narrative", "/match_events",
        "/match_players", "/compare_players", "/agent", "/team_stats",
        "/player_ranking",
    } == set(esquema["paths"])


def test_player_profile_com_analise():
    corpo = {"match_id": 1, "jogador": "joao", "incluir_analise": True}
    resposta = api.post("/player_profile", json=corpo)
    assert resposta.status_code == 200
    assert resposta.json()["analise"] == "Texto."


def test_player_profile_sem_analise_nao_precisa_de_modelo(monkeypatch):
    def falhar(*_):
        raise cliente.LLMNaoConfigurado("sem chave")

    monkeypatch.setattr(cliente, "criar_llm", falhar)
    resposta = api.post("/player_profile", json={"match_id": 1, "jogador": "joao"})
    assert resposta.status_code == 200
    assert resposta.json()["analise"] is None


def test_team_stats():
    resposta = api.get("/team_stats", params={"match_id": 1})
    assert resposta.status_code == 200
    assert list(resposta.json()["times"]) == ["Azul", "Verde"]


def test_player_ranking():
    parametros = {"match_id": 1, "metrica": "minutos", "time": "azul"}
    resposta = api.get("/player_ranking", params=parametros)
    assert resposta.status_code == 200
    assert resposta.json()["time"] == "Azul"
    assert resposta.json()["lideres"][0]["nome"] == "João Silva"


@pytest.mark.parametrize(
    "parametros",
    [{"metrica": "chutes"}, {"metrica": "gols", "time": "Roxo"}, {"metrica": "gols", "periodo": 5}],
)
def test_player_ranking_invalido(parametros):
    assert api.get("/player_ranking", params={"match_id": 1, **parametros}).status_code == 422


def test_exemplos_do_swagger_seguem_os_modelos():
    modelos = {
        "/match_summary": saidas.Resumo, "/narrative": saidas.Narracao,
        "/match_events": saidas.Eventos, "/match_players": saidas.Jogadores,
        "/player_profile": saidas.Perfil, "/compare_players": saidas.Comparacao,
        "/agent": saidas.RespostaAgente, "/team_stats": saidas.EstatisticasTimes,
        "/player_ranking": saidas.Ranking,
    }
    rotas = api.get("/openapi.json").json()["paths"]
    assert set(modelos) == set(rotas)
    for rota, modelo in modelos.items():
        modelo.model_validate(EXEMPLOS[rota])
        [operacao] = rotas[rota].values()
        assert operacao["responses"]["200"]["content"]["application/json"]["example"]
