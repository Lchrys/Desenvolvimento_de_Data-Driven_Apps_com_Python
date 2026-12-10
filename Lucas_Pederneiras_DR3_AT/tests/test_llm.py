"""Testes da integração com o LLM usando modelos simulados (sem chave)."""

import httpx
import openai
import pytest
from langchain_core.language_models.fake import FakeListLLM
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from app.core.dados import obter_dados_partida
from app.llm import cliente, textos
from app.llm.fatos import fatos_da_partida, fatos_do_jogador
from app.llm.prompts import ESTILOS, PROMPT_NARRACAO, PROMPT_RESUMO

VARIAVEIS = {"fatos": "{}"}


def _erro_api(classe, status):
    pedido = httpx.Request("POST", "https://exemplo.test")
    return classe("falha", response=httpx.Response(status, request=pedido), body=None)


def _modelo_que_falha(erro):
    def falhar(_):
        raise erro

    return RunnableLambda(falhar)


def test_prompts_montam_com_as_variaveis_esperadas():
    assert PROMPT_RESUMO.input_variables == ["fatos"]
    assert sorted(PROMPT_NARRACAO.input_variables) == ["fatos", "instrucao_estilo"]
    assert len({e["instrucao"] for e in ESTILOS.values()}) == 3


def test_devolve_o_texto_do_modelo():
    llm = FakeListLLM(responses=["  Texto gerado.  "])
    assert cliente.gerar_texto(PROMPT_RESUMO, VARIAVEIS, llm) == "Texto gerado."


@pytest.mark.parametrize(
    "resposta",
    [
        AIMessage(content=""),
        AIMessage(content="Cortado no mei", response_metadata={"finish_reason": "length"}),
    ],
)
def test_resposta_vazia_ou_cortada(resposta):
    llm = RunnableLambda(lambda _: resposta)
    with pytest.raises(cliente.LLMRespostaInvalida):
        cliente.gerar_texto(PROMPT_RESUMO, VARIAVEIS, llm)


@pytest.mark.parametrize(
    "erro, esperado",
    [
        (_erro_api(openai.AuthenticationError, 401), cliente.LLMNaoConfigurado),
        (_erro_api(openai.NotFoundError, 404), cliente.LLMNaoConfigurado),
        (_erro_api(openai.RateLimitError, 429), cliente.LLMLimiteExcedido),
        (_erro_api(openai.InternalServerError, 500), cliente.LLMIndisponivel),
        (openai.APITimeoutError(httpx.Request("POST", "https://exemplo.test")),
         cliente.LLMIndisponivel),
    ],
)
def test_erros_da_api(erro, esperado):
    with pytest.raises(esperado):
        cliente.gerar_texto(PROMPT_RESUMO, VARIAVEIS, _modelo_que_falha(erro))


def test_sem_chave(monkeypatch):
    monkeypatch.setattr(cliente.config, "chave_groq", lambda: "")
    with pytest.raises(cliente.LLMNaoConfigurado):
        cliente.criar_llm()


def test_estilo_invalido():
    with pytest.raises(ValueError):
        textos.narrar_partida(None, "poetico")


@pytest.mark.rede
def test_fatos_da_final():
    dados = obter_dados_partida(3869685)
    simples = fatos_da_partida(dados)
    assert simples["placar_final"] == "Argentina 3 x 3 France"
    assert "Argentina venceu a disputa de pênaltis por 4 a 2" in simples["resultado"]
    assert "substituicoes" not in simples

    assert [g["efeito"] for g in simples["gols"]] == [
        "abriu o placar", "ampliou a vantagem", "diminuiu a desvantagem",
        "empatou", "passou à frente", "empatou",
    ]
    assert [g["como"] == "cobrança de pênalti" for g in simples["gols"]] == [
        True, False, True, False, False, True,
    ]

    detalhado = fatos_da_partida(dados, detalhado=True)
    assert detalhado["estatisticas_dos_times"]["interceptacoes"]["maior"] == "France"


@pytest.mark.rede
def test_narracao_tecnica_anexa_a_ficha():
    dados = obter_dados_partida(3869685)
    texto = textos.narrar_partida(dados, "tecnico", FakeListLLM(responses=["Análise."]))
    assert texto.startswith("Análise.")
    assert "91' Argentina: sai Nahuel Molina, entra Gonzalo Montiel" in texto
    assert "| interceptacoes | 13 | 15 |" in texto


def test_analise_do_jogador(partida):
    llm = FakeListLLM(responses=["Boa atuação."])
    assert textos.analisar_jogador(partida, "João Silva", llm=llm) == "Boa atuação."


def test_analise_de_quem_nao_jogou_nao_chama_o_modelo(partida):
    texto = textos.analisar_jogador(partida, "Reserva Santos", llm=None)
    assert "não entrou em campo" in texto


def test_fatos_do_jogador_registram_substituicao(partida):
    assert fatos_do_jogador(partida, "Caio Souza")["lances"][0]["acao"] == "entrou em campo"
    assert fatos_do_jogador(partida, "Pedro Silva")["lances"][0]["acao"] == "saiu substituído"
