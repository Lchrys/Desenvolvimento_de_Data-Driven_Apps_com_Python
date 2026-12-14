"""Converte as exceções do núcleo e do LLM em respostas HTTP."""

import json
from pathlib import Path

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
    jogadores.TimeDesconhecido: 422,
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


# Respostas reais da final de 2022, com as listas longas encurtadas
EXEMPLOS = json.loads((Path(__file__).parent / "exemplos.json").read_text(encoding="utf-8"))


def documentar(rota: str, *codigos: int) -> dict:
    """Exemplo de resposta e erros possíveis de uma rota, para o Swagger."""
    sucesso = {"content": {"application/json": {"example": EXEMPLOS[rota]}}}
    erros = {c: {"model": Erro, "description": _DESCRICOES[c]} for c in codigos}
    return {200: sucesso, **erros}


def _responder(_: Request, erro: Exception) -> JSONResponse:
    corpo = Erro(detail=str(erro), candidatos=getattr(erro, "candidatos", None))
    return JSONResponse(
        status_code=STATUS[type(erro)], content=corpo.model_dump(exclude_none=True)
    )


def registrar(app: FastAPI) -> None:
    for excecao in STATUS:
        app.add_exception_handler(excecao, _responder)
