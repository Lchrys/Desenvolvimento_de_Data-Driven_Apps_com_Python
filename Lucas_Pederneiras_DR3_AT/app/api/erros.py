"""Converte as exceções do núcleo e do LLM em respostas HTTP."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.models.saidas import Erro
from app.core import dados, jogadores
from app.llm import cliente

STATUS = {
    dados.IdPartidaInvalido: 422,
    dados.PartidaNaoEncontrada: 404,
    dados.FonteDadosIndisponivel: 503,
    jogadores.JogadorNaoEncontrado: 404,
    jogadores.JogadorAmbiguo: 409,
    jogadores.JogadoresIguais: 422,
    cliente.LLMNaoConfigurado: 503,
    cliente.LLMLimiteExcedido: 429,
    cliente.LLMIndisponivel: 503,
    cliente.LLMRespostaInvalida: 502,
}

_DESCRICOES = {
    404: "Partida ou jogador não encontrado",
    409: "Nome de jogador ambíguo",
    429: "Limite de uso do modelo atingido",
    502: "O modelo devolveu uma resposta inválida",
    503: "Fonte de dados ou modelo indisponível",
}


def documentar(*codigos: int) -> dict:
    """Entradas de erro para a documentação de uma rota."""
    return {c: {"model": Erro, "description": _DESCRICOES[c]} for c in codigos}


def _responder(_: Request, erro: Exception) -> JSONResponse:
    corpo = Erro(detail=str(erro), candidatos=getattr(erro, "candidatos", None))
    return JSONResponse(
        status_code=STATUS[type(erro)], content=corpo.model_dump(exclude_none=True)
    )


def registrar(app: FastAPI) -> None:
    for excecao in STATUS:
        app.add_exception_handler(excecao, _responder)
