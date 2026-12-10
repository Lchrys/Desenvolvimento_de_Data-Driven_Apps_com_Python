"""Testes das ferramentas e do ciclo ReAct com um modelo roteirizado (sem chave)."""

import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from app.agent import agente
from app.agent.ferramentas import criar_ferramentas
from app.api.main import app
from app.api.services import partidas as servico
from app.core.dados import obter_dados_partida


class ModeloRoteirizado(GenericFakeChatModel):
    """Devolve, em ordem, as mensagens recebidas; aceita bind_tools."""

    def bind_tools(self, tools, **kwargs):
        return self


def _roteiro(*mensagens):
    return ModeloRoteirizado(messages=iter(mensagens))


def _chamada(ferramenta, **argumentos):
    return AIMessage(
        content="",
        tool_calls=[
            {"name": ferramenta, "args": {"raciocinio": "preciso dos dados", **argumentos},
             "id": f"c-{ferramenta}"}
        ],
    )


def _usar(dados, nome, **argumentos):
    ferramentas = {f.name: f for f in criar_ferramentas(dados)}
    return ferramentas[nome].invoke({"raciocinio": "teste", **argumentos})


def test_ranking_cita_todos_os_empatados(partida):
    saida = json.loads(_usar(partida, "ranking_jogadores", metrica="minutos"))
    assert {l["nome"] for l in saida["lideres"]} == {"João Silva", "André Lima"}


def test_ranking_sem_registros(partida):
    saida = json.loads(_usar(partida, "ranking_jogadores", metrica="passes"))
    assert "aviso" in saida


def test_eventos_filtrados(partida):
    saida = json.loads(_usar(partida, "consultar_eventos", tipo="substituicao", time="azul"))
    assert saida["eventos"][0]["saiu"] == "Pedro Silva"
    assert saida["eventos"][0]["entrou"] == "Caio Souza"


@pytest.mark.parametrize(
    "nome, argumentos, trecho",
    [
        ("perfil_jogador", {"jogador": "Silva"}, "mais de um jogador"),
        ("perfil_jogador", {"jogador": "Zico"}, "não está nesta partida"),
        ("consultar_eventos", {"time": "Roxo"}, "Time desconhecido"),
    ],
)
def test_erro_vira_observacao(partida, nome, argumentos, trecho):
    saida = _usar(partida, nome, **argumentos)
    assert saida.startswith("Erro:") and trecho in saida


def test_ciclo_react_registra_os_passos(partida):
    llm = _roteiro(
        _chamada("ranking_jogadores", metrica="minutos"),
        AIMessage(content="João Silva e André Lima."),
    )
    resultado = agente.perguntar(partida, "Quem jogou mais?", llm=llm)

    assert resultado.resposta == "João Silva e André Lima."
    [passo] = resultado.passos
    assert passo.pensamento == "preciso dos dados"
    assert passo.ferramenta == "ranking_jogadores"
    assert passo.argumentos == {"metrica": "minutos"}
    assert "lideres" in passo.observacao


def test_memoria_guarda_so_as_ultimas_perguntas(partida):
    llm = _roteiro(*[AIMessage(content=f"resposta {i}") for i in range(5)])
    for i in range(5):
        agente.perguntar(partida, f"pergunta {i}", conversa_id="janela", llm=llm)

    estado = agente.criar_agente(partida, llm).get_state(
        {"configurable": {"thread_id": "1:janela"}}
    )
    perguntas = [m.content for m in estado.values["messages"] if m.type == "human"]
    assert perguntas == ["pergunta 2", "pergunta 3", "pergunta 4"]


def test_resposta_vazia_e_repetida(partida):
    llm = _roteiro(AIMessage(content=""), AIMessage(content="Agora sim."))
    assert agente.perguntar(partida, "Quem ganhou?", llm=llm).resposta == "Agora sim."


def test_resposta_sempre_vazia(partida):
    llm = _roteiro(*[AIMessage(content="") for _ in range(3)])
    with pytest.raises(agente.LLMRespostaInvalida):
        agente.perguntar(partida, "Quem ganhou?", llm=llm)


@pytest.mark.parametrize("periodo", [1, "1", "null", "", "jogo todo", None])
def test_periodo_aceita_numero_ou_texto(partida, periodo):
    saida = _usar(partida, "ranking_jogadores", metrica="minutos", periodo=periodo)
    assert json.loads(saida)["lideres"]


def test_laco_sem_fim_e_interrompido(partida):
    llm = _roteiro(*[_chamada("resumo_partida") for _ in range(40)])
    with pytest.raises(agente.LLMRespostaInvalida):
        agente.perguntar(partida, "Quem ganhou?", llm=llm)


def test_endpoint_agent(monkeypatch, partida):
    llm = _roteiro(_chamada("resumo_partida"), AIMessage(content="O Azul venceu."))
    monkeypatch.setattr(servico, "obter_dados_partida", lambda _: partida)
    monkeypatch.setattr(agente, "criar_llm", lambda **_: llm)

    resposta = TestClient(app).post("/agent", json={"match_id": 1, "pergunta": "Quem ganhou?"})
    assert resposta.status_code == 200
    assert resposta.json()["resposta"] == "O Azul venceu."
    assert resposta.json()["conversa_id"]
    assert resposta.json()["passos"][0]["ferramenta"] == "resumo_partida"


def test_sem_disputa_de_penaltis(partida):
    assert "não teve disputa" in _usar(partida, "disputa_de_penaltis")


@pytest.mark.rede
def test_disputa_de_penaltis_da_final():
    cobrancas = json.loads(_usar(obter_dados_partida(3869685), "disputa_de_penaltis"))
    perdidas = [c["jogador"] for c in cobrancas if not c["convertido"]]
    assert perdidas == ["Kingsley Coman", "Aurélien Tchouaméni"]


@pytest.mark.rede
def test_ferramentas_respondem_as_perguntas_do_enunciado():
    final = obter_dados_partida(3869685)
    passes = json.loads(_usar(final, "ranking_jogadores", metrica="passes"))
    assert passes["lideres"] == [{"nome": "Enzo Fernandez", "time": "Argentina", "valor": 94}]

    chutes = json.loads(_usar(final, "ranking_jogadores", metrica="finalizacoes", periodo=1))
    brutos = final.eventos[(final.eventos["type"] == "Shot") & (final.eventos["period"] == 1)]
    contagem = brutos["player_id"].value_counts()
    assert chutes["lideres"][0]["valor"] == contagem.max()
    assert len(chutes["lideres"]) == (contagem == contagem.max()).sum()
