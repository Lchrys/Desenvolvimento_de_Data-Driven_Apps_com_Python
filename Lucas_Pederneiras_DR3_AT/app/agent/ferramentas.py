"""Ferramentas do agente, ligadas aos dados de uma partida.

Todas as contas são feitas aqui, em pandas; o modelo só escolhe a ferramenta e
redige a resposta. O campo "raciocinio" é o Pensamento do ciclo ReAct.
"""

import json
from typing import Annotated, Literal

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import AfterValidator, BaseModel, Field

from app.core import jogadores as nucleo
from app.core.dados import DadosPartida, ErroDados
from app.core.eventos import (
    TIPOS,
    coluna,
    eventos_principais,
    filtrar,
    nomes_curtos,
    times_da_partida,
)
from app.llm.fatos import fatos_da_partida

Metrica = Literal[nucleo.METRICAS]
TipoConsulta = Literal[TIPOS]


def _periodo_ate(maximo: int):
    """Aceita número ou texto: o modelo às vezes envia "1" ou "null"."""

    def converter(valor):
        if valor is None or str(valor).strip().lower() in ("", "null", "none", "todos", "jogo todo"):
            return None
        numero = int(valor)
        if not 1 <= numero <= maximo:
            raise ValueError(f"O período vai de 1 a {maximo}.")
        return numero

    return Annotated[int | str | None, AfterValidator(converter)]


class _Entrada(BaseModel):
    raciocinio: str = Field(
        description="Uma frase explicando o que você precisa descobrir e por quê"
    )


class _ComPeriodo(_Entrada):
    periodo: _periodo_ate(4) = Field(
        default=None,
        description="1: primeiro tempo; 2: segundo; 3 e 4: prorrogação; omita para o jogo todo",
    )


class EntradaResumo(_Entrada):
    pass


class EntradaEventos(_Entrada):
    tipo: TipoConsulta | None = Field(default=None, description="Omita para todos os tipos")
    time: str | None = None
    jogador: str | None = None
    periodo: _periodo_ate(5) = Field(
        default=None, description="5 só tem os cartões da disputa de pênaltis"
    )


class EntradaDisputa(_Entrada):
    pass


class EntradaRanking(_ComPeriodo):
    metrica: Metrica
    time: str | None = Field(default=None, description="Restringe a um dos times")
    quantidade: int = Field(default=5, ge=1, le=11)


class EntradaTimes(_ComPeriodo):
    pass


class EntradaPerfil(_ComPeriodo):
    jogador: str


class EntradaComparacao(_ComPeriodo):
    jogador_a: str
    jogador_b: str


def _json(conteudo) -> str:
    return json.dumps(conteudo, ensure_ascii=False, separators=(",", ":"))


def criar_ferramentas(dados: DadosPartida) -> list[BaseTool]:
    times = times_da_partida(dados)

    def validar_time(time):
        if time is None:
            return None
        for nome in times:
            if nome.lower() == time.lower():
                return nome
        raise ValueError(f"Time desconhecido. Use um destes: {', '.join(times)}.")

    def resumo_partida(raciocinio: str) -> str:
        fatos = fatos_da_partida(dados)
        return _json(fatos)

    def disputa_de_penaltis(raciocinio: str) -> str:
        eventos = dados.eventos
        cobrancas = eventos[(eventos["period"] == 5) & (eventos["type"] == "Shot")]
        nomes = nomes_curtos(dados)
        resultado = coluna(cobrancas, "shot_outcome")
        if cobrancas.empty:
            return "Esta partida não teve disputa de pênaltis."
        return _json(
            [
                {
                    "ordem": ordem,
                    "jogador": nomes[int(eventos.at[i, "player_id"])],
                    "time": eventos.at[i, "team"],
                    "convertido": bool(resultado[i] == "Goal"),
                }
                for ordem, i in enumerate(cobrancas.index, start=1)
            ]
        )

    def consultar_eventos(raciocinio, tipo=None, time=None, jogador=None, periodo=None) -> str:
        jogador_id = (
            nucleo.encontrar_jogador(dados, jogador)["jogador_id"] if jogador else None
        )
        lista = filtrar(
            eventos_principais(dados),
            [tipo] if tipo else None,
            validar_time(time),
            periodo,
            jogador_id,
        )
        itens = []
        for e in lista:
            item = {"tipo": e.tipo, "periodo": e.periodo, "time": e.time}
            if e.periodo != 5:
                item["minuto"] = e.minuto
            if e.tipo == "substituicao":
                item.update(saiu=e.jogador, entrou=e.substituto)
            else:
                item["jogador"] = e.jogador
            if e.assistente:
                item["assistente"] = e.assistente
            if e.detalhe:
                item["detalhe"] = e.detalhe
            itens.append(item)
        saida = {"total": len(itens), "eventos": itens}
        if tipo == "penalti_perdido":
            saida["aviso"] = (
                "Só pênaltis durante o jogo. Para a disputa, use disputa_de_penaltis."
            )
        return _json(saida)

    def ranking_jogadores(raciocinio, metrica, periodo=None, time=None, quantidade=5) -> str:
        tabela = nucleo.tabela_estatisticas(dados, periodo)
        if time:
            tabela = tabela[tabela["time"] == validar_time(time)]
        tabela = tabela.sort_values(metrica, ascending=False)
        maximo = tabela[metrica].max()
        if not maximo > 0:
            return _json({"metrica": metrica, "aviso": "Nenhum jogador registrou essa ação."})

        def item(linha):
            return {"nome": linha["nome"], "time": linha["time"], "valor": linha[metrica]}

        registros = tabela.to_dict("records")
        return _json(
            {
                "metrica": metrica,
                "periodo": periodo or "jogo todo",
                # Todos os empatados na primeira posição
                "lideres": [item(r) for r in registros if r[metrica] == maximo],
                "ranking": [item(r) for r in registros[:quantidade]],
            }
        )

    def estatisticas_times(raciocinio, periodo=None) -> str:
        tabela = nucleo.tabela_estatisticas(dados, periodo)
        metricas = [m for m in nucleo.METRICAS if m not in ("minutos", "precisao_passes")]
        somas = tabela.groupby("time")[metricas].sum()
        return _json(
            {
                time: {
                    m: round(float(somas.at[time, m]), 2) if m == "xg" else int(somas.at[time, m])
                    for m in metricas
                }
                for time in times
            }
        )

    def perfil_jogador(raciocinio, jogador, periodo=None) -> str:
        return _json(nucleo.perfil_jogador(dados, jogador, periodo))

    def comparar_jogadores(raciocinio, jogador_a, jogador_b, periodo=None) -> str:
        resultado = nucleo.comparar_jogadores(dados, jogador_a, jogador_b, periodo)
        a, b = resultado["jogador_a"], resultado["jogador_b"]
        return _json(
            {
                "jogador_a": {"nome": a["nome"], "time": a["time"]},
                "jogador_b": {"nome": b["nome"], "time": b["time"]},
                "comparacao": resultado["comparacao"],
            }
        )

    def ferramenta(funcao, esquema, descricao):
        def executar(**argumentos):
            # O erro volta como Observação, para o agente corrigir e tentar de novo
            try:
                return funcao(**argumentos)
            except (ErroDados, ValueError) as erro:
                return f"Erro: {erro}"

        return StructuredTool.from_function(
            func=executar, name=funcao.__name__, description=descricao, args_schema=esquema
        )

    return [
        ferramenta(
            resumo_partida, EntradaResumo,
            "Placar final, vencedor, todos os gols, expulsões e total de cartões.",
        ),
        ferramenta(
            consultar_eventos, EntradaEventos,
            "Consulta eventos específicos do tempo de jogo: gols, pênaltis perdidos, "
            "cartões e substituições. Não traz as cobranças da disputa de pênaltis.",
        ),
        ferramenta(
            disputa_de_penaltis, EntradaDisputa,
            "Cobranças da disputa de pênaltis após o jogo: quem bateu, quem converteu e "
            "quem perdeu.",
        ),
        ferramenta(
            ranking_jogadores, EntradaRanking,
            "Ordena os jogadores por uma métrica. Use para perguntas do tipo 'quem fez mais'.",
        ),
        ferramenta(
            estatisticas_times, EntradaTimes,
            "Totais de cada time. Use para comparar as duas equipes.",
        ),
        ferramenta(
            perfil_jogador, EntradaPerfil, "Todas as estatísticas de um jogador."
        ),
        ferramenta(
            comparar_jogadores, EntradaComparacao,
            "Compara dois jogadores em todas as métricas de uma vez. Obrigatória em perguntas "
            "como 'compare X e Y' ou 'como X se compara com Y'.",
        ),
    ]
