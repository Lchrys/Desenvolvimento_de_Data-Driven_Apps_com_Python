"""Criação do modelo e execução com tratamento de erros."""

import openai
from langchain_core.language_models import BaseLanguageModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from langchain_openai import ChatOpenAI

from app.core import config


class ErroLLM(Exception):
    """Erro base da integração com o modelo. A mensagem pode ser exibida ao usuário."""


class LLMNaoConfigurado(ErroLLM):
    """Chave ausente, recusada ou modelo inexistente."""


class LLMLimiteExcedido(ErroLLM):
    """Limite de uso do plano atingido."""


class LLMIndisponivel(ErroLLM):
    """Falha de rede, tempo esgotado ou erro do provedor."""


class LLMRespostaInvalida(ErroLLM):
    """Resposta vazia ou cortada no meio."""


def criar_llm(temperatura: float = 0.2, esforco: str = "low") -> ChatOpenAI:
    chave = config.chave_groq()
    if not chave:
        raise LLMNaoConfigurado(
            "GROQ_API_KEY não definida. Copie .env.example para .env e preencha a chave."
        )
    return ChatOpenAI(
        model=config.modelo_groq(),
        api_key=chave,
        base_url=config.GROQ_BASE_URL,
        temperature=temperatura,
        # Nos textos as contas já vêm prontas, então basta pouco raciocínio
        reasoning_effort=esforco,
        max_tokens=4000,
        timeout=60,
        max_retries=2,
        use_responses_api=False,
    )


def _validar(resposta):
    """Recusa respostas vazias ou interrompidas pelo limite de tokens."""
    texto = resposta if isinstance(resposta, str) else resposta.content
    metadados = getattr(resposta, "response_metadata", {})
    if metadados.get("finish_reason") == "length":
        raise LLMRespostaInvalida("A resposta do modelo veio incompleta. Tente novamente.")
    if not isinstance(texto, str) or not texto.strip():
        raise LLMRespostaInvalida("O modelo não retornou texto. Tente novamente.")
    return texto.strip()


def traduzir_erro(erro: openai.OpenAIError) -> ErroLLM:
    """Converte erros da API em mensagens claras."""
    if isinstance(erro, (openai.AuthenticationError, openai.PermissionDeniedError)):
        return LLMNaoConfigurado("A chave da Groq foi recusada. Confira GROQ_API_KEY no .env.")
    if isinstance(erro, openai.NotFoundError):
        return LLMNaoConfigurado("Modelo não encontrado. Confira GROQ_MODEL no .env.")
    if isinstance(erro, openai.RateLimitError):
        return LLMLimiteExcedido("Limite de uso da Groq atingido. Aguarde um minuto.")
    if isinstance(erro, openai.APITimeoutError):
        return LLMIndisponivel("O modelo demorou demais para responder.")
    if isinstance(erro, openai.APIConnectionError):
        return LLMIndisponivel("Não foi possível conectar à Groq. Verifique a internet.")
    return LLMIndisponivel("A Groq respondeu com erro. Tente novamente em instantes.")


def gerar_texto(
    prompt: ChatPromptTemplate,
    variaveis: dict,
    llm: BaseLanguageModel | None = None,
    temperatura: float = 0.2,
) -> str:
    """Executa prompt | llm e devolve o texto validado.

    llm: permite injetar um modelo simulado nos testes.
    """
    modelo = llm or criar_llm(temperatura)
    chain = prompt | modelo | RunnableLambda(_validar) | StrOutputParser()
    try:
        return chain.invoke(variaveis)
    except openai.OpenAIError as erro:
        raise traduzir_erro(erro) from erro
