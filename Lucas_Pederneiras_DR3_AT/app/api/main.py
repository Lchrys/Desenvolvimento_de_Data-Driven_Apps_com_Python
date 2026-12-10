"""Aplicação FastAPI.

Execução:
    python -m uvicorn app.api.main:app --reload
Documentação interativa em http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app.api import erros
from app.api.routers import agente, jogadores, partidas

app = FastAPI(
    title="Análise de partidas de futebol",
    description=(
        "Sumarização, narração e perfis de jogadores a partir dos dados abertos da "
        "StatsBomb. Exemplo de partida: **3869685** (Argentina x França, 2022)."
    ),
    version="1.0.0",
)
erros.registrar(app)
app.include_router(partidas.router)
app.include_router(jogadores.router)
app.include_router(agente.router)


@app.middleware("http")
async def declarar_utf8(pedido, proximo):
    """Sem o charset, o PowerShell do Windows mostra os acentos quebrados."""
    resposta = await proximo(pedido)
    if resposta.headers.get("content-type") == "application/json":
        resposta.headers["content-type"] = "application/json; charset=utf-8"
    return resposta


@app.get("/", include_in_schema=False)
def raiz():
    return RedirectResponse("/docs")
