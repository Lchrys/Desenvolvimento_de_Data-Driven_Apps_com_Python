"""Modelos de entrada da API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.jogadores import METRICAS

Estilo = Literal["formal", "humoristico", "tecnico"]
TipoEvento = Literal[
    "gol", "gol_contra", "penalti_perdido", "cartao_amarelo", "cartao_vermelho",
    "substituicao",
]

Metrica = Literal[METRICAS]

DESCRICAO_JOGADOR = "Nome, apelido, parte do nome ou ID do jogador"
DESCRICAO_PERIODO = "1 e 2: tempos normais; 3 e 4: prorrogação. Omita para o jogo todo."


class _Entrada(BaseModel):
    # Campo desconhecido é erro: evita que um nome digitado errado seja ignorado
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    match_id: int = Field(gt=0, description="ID da partida na StatsBomb", examples=[3869685])


class ResumoEntrada(_Entrada):
    pass


class NarracaoEntrada(_Entrada):
    estilo: Estilo = Field(description="Estilo da narração", examples=["humoristico"])


class PerfilEntrada(_Entrada):
    jogador: str | int = Field(description=DESCRICAO_JOGADOR, examples=["Messi"])
    periodo: int | None = Field(default=None, ge=1, le=4, description=DESCRICAO_PERIODO)
    incluir_analise: bool = Field(
        default=False,
        description="Gera também uma análise em texto com o LLM",
        examples=[True],
    )


class ComparacaoEntrada(_Entrada):
    jogador_a: str | int = Field(description=DESCRICAO_JOGADOR, examples=["Messi"])
    jogador_b: str | int = Field(description=DESCRICAO_JOGADOR, examples=["Mbappé"])
    periodo: int | None = Field(default=None, ge=1, le=4, description=DESCRICAO_PERIODO)


class AgenteEntrada(_Entrada):
    pergunta: str = Field(
        min_length=3, max_length=500, examples=["Quem deu mais passes na partida?"]
    )
    conversa_id: str | None = Field(
        default=None,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Repita o valor devolvido para fazer perguntas de continuação",
    )
