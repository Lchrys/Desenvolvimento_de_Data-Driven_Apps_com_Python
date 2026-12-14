"""Modelos de saída da API."""

from pydantic import BaseModel, ConfigDict, Field

from app.api.models.entradas import Estilo, TipoEvento


class Placar(BaseModel):
    times: list[str] = Field(description="Mandante e visitante, nesta ordem")
    gols: dict[str, int]
    penaltis: dict[str, int] | None = Field(description="Disputa de pênaltis, se houve")


class Resumo(BaseModel):
    match_id: int
    placar: Placar
    resumo: str


class Narracao(BaseModel):
    match_id: int
    estilo: Estilo
    narracao: str = Field(description="Texto em Markdown")


class Evento(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tipo: TipoEvento
    periodo: int
    minuto: int
    time: str
    jogador: str
    jogador_id: int
    detalhe: str | None
    assistente: str | None
    substituto: str | None


class Eventos(BaseModel):
    match_id: int
    placar: Placar
    total: int
    eventos: list[Evento]


class Jogador(BaseModel):
    jogador_id: int
    nome: str
    nome_completo: str
    time: str
    camisa: int


class Jogadores(BaseModel):
    match_id: int
    total: int
    jogadores: list[Jogador]


class Estatisticas(BaseModel):
    minutos: int = Field(ge=0, description="Tempo em campo, com acréscimos")
    gols: int = Field(ge=0)
    assistencias: int = Field(ge=0)
    finalizacoes: int = Field(ge=0)
    finalizacoes_no_alvo: int = Field(ge=0)
    xg: float = Field(ge=0, description="Expectativa de gols")
    passes: int = Field(ge=0)
    passes_certos: int = Field(ge=0)
    precisao_passes: float = Field(ge=0, le=100, description="Percentual")
    passes_para_finalizacao: int = Field(ge=0)
    desarmes: int = Field(ge=0)
    desarmes_certos: int = Field(ge=0)
    interceptacoes: int = Field(ge=0)
    dribles: int = Field(ge=0)
    dribles_certos: int = Field(ge=0)
    faltas_cometidas: int = Field(ge=0)
    faltas_sofridas: int = Field(ge=0)
    cartoes_amarelos: int = Field(ge=0)
    cartoes_vermelhos: int = Field(ge=0)


class Perfil(Jogador):
    titular: bool
    entrou_em_campo: bool
    periodo: int | None
    estatisticas: Estatisticas
    analise: str | None = Field(
        default=None, description="Texto do LLM, quando incluir_analise é verdadeiro"
    )


class ItemComparacao(BaseModel):
    metrica: str
    valor_a: int | float
    valor_b: int | float
    melhor: str | None = Field(description="Nome de quem foi melhor; nulo se empatou")


class Comparacao(BaseModel):
    match_id: int
    jogador_a: Perfil
    jogador_b: Perfil
    comparacao: list[ItemComparacao]


class Erro(BaseModel):
    detail: str
    candidatos: list[str] | None = Field(
        default=None, description="Opções, quando o nome do jogador é ambíguo"
    )


class Passo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    pensamento: str
    ferramenta: str
    argumentos: dict
    observacao: str


class RespostaAgente(BaseModel):
    match_id: int
    conversa_id: str
    resposta: str
    passos: list[Passo] = Field(description="Trilha ReAct desta pergunta")


class TotaisDoTime(BaseModel):
    gols: int = Field(ge=0, description="Como no placar, com os gols contra a favor")
    assistencias: int
    finalizacoes: int
    finalizacoes_no_alvo: int
    xg: float
    passes: int
    passes_certos: int
    passes_para_finalizacao: int
    desarmes: int
    desarmes_certos: int
    interceptacoes: int
    dribles: int
    dribles_certos: int
    faltas_cometidas: int
    faltas_sofridas: int
    cartoes_amarelos: int
    cartoes_vermelhos: int


class EstatisticasTimes(BaseModel):
    match_id: int
    periodo: int | None
    times: dict[str, TotaisDoTime] = Field(description="Mandante primeiro")


class ItemRanking(BaseModel):
    jogador_id: int
    nome: str
    time: str
    valor: int | float


class Ranking(BaseModel):
    match_id: int
    metrica: str
    periodo: int | None
    time: str | None
    lideres: list[ItemRanking] = Field(description="Todos os empatados na liderança")
    ranking: list[ItemRanking]
