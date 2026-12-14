"""Testes da interface com a partida inventada e modelos simulados."""

from pathlib import Path

import pytest
from langchain_core.language_models.fake import FakeListLLM
from langchain_core.messages import AIMessage
from streamlit.testing.v1 import AppTest

from app.agent import agente
from app.core import catalogo, dados
from app.llm import cliente
from test_agente import _chamada, _roteiro

SCRIPT = str(Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py")


@pytest.fixture(autouse=True)
def catalogo_simulado(monkeypatch):
    monkeypatch.setattr(
        catalogo, "listar_competicoes", lambda: {"Copa": {"2022": (1, 2), "2018": (1, 1)}}
    )
    monkeypatch.setattr(catalogo, "listar_partidas", lambda *_: {42: "Azul 1 x 0 Verde"})


@pytest.fixture
def tela(monkeypatch, partida):
    monkeypatch.setattr(dados, "obter_dados_partida", lambda _: partida)
    monkeypatch.setattr(cliente, "criar_llm", lambda *_: FakeListLLM(responses=["Texto."]))
    app = AppTest.from_file(SCRIPT, default_timeout=60)
    app.run()
    assert not app.exception
    return app


def _por_rotulo(elementos, rotulo):
    return next(e for e in elementos if e.label == rotulo)


def test_placar_e_abas(tela):
    assert _por_rotulo(tela.metric, "Azul (mandante)").value == "1"
    assert _por_rotulo(tela.metric, "Verde (visitante)").value == "0"
    assert [t.label for t in tela.tabs] == [
        "Visão geral", "Eventos", "Jogadores", "Comparação", "Resumo e narração", "Agente",
    ]


def test_filtro_de_eventos(tela):
    tela.multiselect(key="filtro_tipos").select("cartao_vermelho").run()
    assert not tela.exception
    assert any(c.value == "1 evento(s)" for c in tela.caption)


def test_perfil_e_ranking(tela):
    tela.selectbox(key="perfil_jogador").select(3).run()
    tela.selectbox(key="ranking_metrica").select("minutos").run()
    assert not tela.exception
    assert any("Caio Souza" in m.value and "saiu do banco" in m.value for m in tela.markdown)


def test_comparar_o_mesmo_jogador_avisa(tela):
    escolhido = tela.selectbox(key="comparar_a").value
    tela.selectbox(key="comparar_b").select(escolhido).run()
    assert not tela.exception
    assert tela.warning[0].value == "Escolha dois jogadores diferentes."


def test_resumo_e_narracao(tela):
    _por_rotulo(tela.button, "Gerar resumo").click().run()
    _por_rotulo(tela.button, "Gerar narração").click().run()
    assert not tela.exception
    assert sum(m.value == "Texto." for m in tela.markdown) == 2


def test_erro_do_modelo_vira_mensagem(tela, monkeypatch):
    def falhar(*_):
        raise cliente.LLMLimiteExcedido("Limite atingido.")

    monkeypatch.setattr(cliente, "criar_llm", falhar)
    _por_rotulo(tela.button, "Gerar resumo").click().run()
    assert not tela.exception
    assert tela.error[0].value == "Limite atingido."


def test_chat_com_o_agente(tela, monkeypatch):
    llm = _roteiro(_chamada("resumo_partida"), AIMessage(content="O Azul venceu."))
    monkeypatch.setattr(agente, "criar_llm", lambda **_: llm)

    tela.chat_input[0].set_value("Quem ganhou?").run()
    assert not tela.exception
    assert any(m.value == "O Azul venceu." for m in tela.markdown)
    assert any("Pensamento:** preciso dos dados" in m.value for m in tela.markdown)


def test_partida_inexistente(monkeypatch):
    def falhar(_):
        raise dados.PartidaNaoEncontrada("Partida não encontrada.")

    monkeypatch.setattr(dados, "obter_dados_partida", falhar)
    app = AppTest.from_file(SCRIPT, default_timeout=60)
    app.run()
    assert not app.exception
    assert app.error[0].value == "Partida não encontrada."


def test_analise_do_jogador(tela):
    _por_rotulo(tela.button, "Gerar análise do jogador").click().run()
    assert not tela.exception
    assert any(m.value == "Texto." for m in tela.markdown)


def test_listas_preenchem_o_id(tela):
    tela.selectbox(key="competicao").select("Copa").run()
    tela.selectbox(key="partida_Copa_2022").select(42).run()
    assert not tela.exception
    assert tela.number_input[0].value == 42


def test_sem_lista_o_id_continua_disponivel(monkeypatch, partida):
    def falhar():
        raise dados.FonteDadosIndisponivel("Sem lista.")

    monkeypatch.setattr(catalogo, "listar_competicoes", falhar)
    monkeypatch.setattr(dados, "obter_dados_partida", lambda _: partida)
    app = AppTest.from_file(SCRIPT, default_timeout=60)
    app.run()
    assert not app.exception
    assert any(c.value == "Sem lista." for c in app.caption)
    assert app.number_input[0].value == 3869685
