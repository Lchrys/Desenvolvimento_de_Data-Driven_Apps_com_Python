"""Busca, estatísticas, perfil e comparação de jogadores.

Uso pela linha de comando:
    python -m app.core.jogadores 3869685 Messi
"""

import json
import sys
import unicodedata

import pandas as pd

from app.core.dados import DadosPartida, ErroDados, obter_dados_partida
from app.core.eventos import (
    DISPUTA_PENALTIS,
    coluna,
    eventos_principais,
    filtrar,
    nomes_curtos,
    times_da_partida,
)

# Minuto do relógio em que cada período começa
_INICIO_PERIODO = {1: 0, 2: 45, 3: 90, 4: 105}

_NO_ALVO = ["Goal", "Saved", "Saved to Post"]
_DESARME_CERTO = ["Won", "Success", "Success In Play", "Success Out"]
_EXPULSAO = ["Red Card", "Second Yellow"]

METRICAS = (
    "minutos",
    "gols",
    "assistencias",
    "finalizacoes",
    "finalizacoes_no_alvo",
    "xg",
    "passes",
    "passes_certos",
    "precisao_passes",
    "passes_para_finalizacao",
    "desarmes",
    "desarmes_certos",
    "interceptacoes",
    "dribles",
    "dribles_certos",
    "faltas_cometidas",
    "faltas_sofridas",
    "cartoes_amarelos",
    "cartoes_vermelhos",
)

# Métricas que fazem sentido somar por time
METRICAS_DE_TIME = tuple(m for m in METRICAS if m not in ("minutos", "precisao_passes"))

# Nestas métricas, o número menor é o melhor
_MENOR_E_MELHOR = {"faltas_cometidas", "cartoes_amarelos", "cartoes_vermelhos"}


class JogadorNaoEncontrado(ErroDados):
    """Nenhum jogador da partida corresponde à busca."""


class JogadorAmbiguo(ErroDados):
    """A busca corresponde a mais de um jogador."""

    def __init__(self, busca: str, candidatos: list[str]):
        self.candidatos = candidatos
        super().__init__(
            f"'{busca}' corresponde a mais de um jogador: {', '.join(candidatos)}."
        )


class JogadoresIguais(ErroDados, ValueError):
    """A comparação recebeu o mesmo jogador duas vezes."""


class TimeDesconhecido(ErroDados, ValueError):
    """O nome informado não é de nenhum dos dois times."""


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().replace("-", " ").split())


def listar_jogadores(dados: DadosPartida) -> list[dict]:
    """Todos os relacionados para a partida."""
    nomes = nomes_curtos(dados)
    return [
        {
            "jogador_id": int(j.player_id),
            "nome": nomes[int(j.player_id)],
            "nome_completo": j.player_name,
            "time": time,
            "camisa": int(j.jersey_number),
        }
        for time, jogadores in dados.escalacoes.items()
        for j in jogadores.itertuples()
    ]


def encontrar_jogador(dados: DadosPartida, busca: str | int) -> dict:
    """Localiza um jogador por ID, apelido, nome completo ou parte do nome."""
    jogadores = listar_jogadores(dados)

    if isinstance(busca, int):
        achados = [j for j in jogadores if j["jogador_id"] == busca]
    else:
        termo = _normalizar(busca)
        palavras = set(termo.split())

        def nomes_de(j):
            return {_normalizar(j["nome"]), _normalizar(j["nome_completo"])}

        achados = [j for j in jogadores if termo in nomes_de(j)]
        if not achados and palavras:
            achados = [
                j for j in jogadores if palavras <= set(" ".join(nomes_de(j)).split())
            ]

    if not achados:
        raise JogadorNaoEncontrado(f"Jogador '{busca}' não está nesta partida.")
    if len(achados) > 1:
        raise JogadorAmbiguo(str(busca), [j["nome"] for j in achados])
    return achados[0]


def _validar_periodo(periodo: int | None) -> None:
    if periodo is not None and periodo not in _INICIO_PERIODO:
        raise ValueError("O período deve ser 1, 2, 3 (prorrogação) ou 4 (prorrogação).")


def minutos_jogados(dados: DadosPartida, periodo: int | None = None) -> dict[int, int]:
    """ID -> minutos em campo, com acréscimos e sem a disputa de pênaltis."""
    _validar_periodo(periodo)
    eventos = dados.eventos
    jogo = eventos[eventos["period"] != DISPUTA_PENALTIS]
    relogio = jogo["minute"] * 60 + jogo["second"]

    # Cada período vira um trecho de uma linha do tempo contínua, em segundos
    trechos = {}
    acumulado = 0
    for p in sorted(jogo["period"].unique()):
        duracao = int(relogio[jogo["period"] == p].max()) - _INICIO_PERIODO[p] * 60
        trechos[int(p)] = (acumulado, acumulado + duracao)
        acumulado += duracao

    def instante(i):
        p = int(jogo.at[i, "period"])
        return trechos[p][0] + int(relogio[i]) - _INICIO_PERIODO[p] * 60

    entrada, saida = {}, {}
    for escalacao in coluna(jogo, "tactics")[jogo["type"] == "Starting XI"]:
        for item in escalacao["lineup"]:
            entrada[int(item["player"]["id"])] = 0

    substituto = coluna(jogo, "substitution_replacement_id")
    for i in jogo.index[jogo["type"] == "Substitution"]:
        saida[int(jogo.at[i, "player_id"])] = instante(i)
        entrada[int(substituto[i])] = instante(i)

    cartao = coluna(jogo, "foul_committed_card").fillna(coluna(jogo, "bad_behaviour_card"))
    for i in jogo.index[cartao.isin(_EXPULSAO)]:
        saida.setdefault(int(jogo.at[i, "player_id"]), instante(i))

    # Saída sem retorno e sem substituição (lesão com as trocas esgotadas)
    fora = {}
    for i in jogo.index[jogo["type"].isin(["Player Off", "Player On"])]:
        jogador_id = int(jogo.at[i, "player_id"])
        if jogo.at[i, "type"] == "Player Off":
            fora[jogador_id] = instante(i)
        else:
            fora.pop(jogador_id, None)
    for jogador_id, momento in fora.items():
        saida.setdefault(jogador_id, momento)

    inicio, fim = (0, acumulado) if periodo is None else trechos.get(periodo, (0, 0))
    return {
        jogador_id: round(max(0, min(saida.get(jogador_id, acumulado), fim) - max(desde, inicio)) / 60)
        for jogador_id, desde in entrada.items()
    }


def tabela_estatisticas(dados: DadosPartida, periodo: int | None = None) -> pd.DataFrame:
    """Uma linha por jogador que entrou em campo, com todas as métricas.

    periodo: None para o jogo inteiro; 1 a 4 para um período específico.
    """
    minutos = minutos_jogados(dados, periodo)
    em_campo = minutos_jogados(dados)  # quem jogou em qualquer momento

    todos = dados.eventos
    if periodo is not None:
        todos = todos[todos["period"] == periodo]
    jogo = todos[todos["period"] != DISPUTA_PENALTIS]

    def contar(base, mascara):
        return base.loc[mascara, "player_id"].dropna().astype(int).value_counts()

    tipo = jogo["type"]
    passe = tipo == "Pass"
    chute = tipo == "Shot"
    desarme = (tipo == "Duel") & (coluna(jogo, "duel_type") == "Tackle")
    drible = tipo == "Dribble"
    assistencia = coluna(jogo, "pass_goal_assist") == True  # noqa: E712
    para_chute = assistencia | (coluna(jogo, "pass_shot_assist") == True)  # noqa: E712

    contagens = {
        "gols": contar(jogo, chute & (coluna(jogo, "shot_outcome") == "Goal")),
        "assistencias": contar(jogo, assistencia),
        "finalizacoes": contar(jogo, chute),
        "finalizacoes_no_alvo": contar(jogo, chute & coluna(jogo, "shot_outcome").isin(_NO_ALVO)),
        "passes": contar(jogo, passe),
        # Na StatsBomb, passe sem "outcome" é passe completo
        "passes_certos": contar(jogo, passe & coluna(jogo, "pass_outcome").isna()),
        "passes_para_finalizacao": contar(jogo, para_chute),
        "desarmes": contar(jogo, desarme),
        "desarmes_certos": contar(jogo, desarme & coluna(jogo, "duel_outcome").isin(_DESARME_CERTO)),
        "interceptacoes": contar(jogo, tipo == "Interception"),
        "dribles": contar(jogo, drible),
        "dribles_certos": contar(jogo, drible & (coluna(jogo, "dribble_outcome") == "Complete")),
        "faltas_cometidas": contar(jogo, tipo == "Foul Committed"),
        "faltas_sofridas": contar(jogo, tipo == "Foul Won"),
    }

    # Cartões contam também os dados na disputa de pênaltis
    cartao = coluna(todos, "foul_committed_card").fillna(coluna(todos, "bad_behaviour_card"))
    contagens["cartoes_amarelos"] = contar(todos, cartao.isin(["Yellow Card", "Second Yellow"]))
    contagens["cartoes_vermelhos"] = contar(todos, cartao.isin(_EXPULSAO))

    xg = coluna(jogo, "shot_statsbomb_xg")[chute].astype(float)
    xg = xg.groupby(jogo.loc[chute, "player_id"].astype(int)).sum()

    linhas = []
    for jogador in listar_jogadores(dados):
        jogador_id = jogador["jogador_id"]
        if jogador_id not in em_campo:
            continue
        linha = {**jogador, "minutos": minutos[jogador_id]}
        for metrica, contagem in contagens.items():
            linha[metrica] = int(contagem.get(jogador_id, 0))
        linha["xg"] = round(float(xg.get(jogador_id, 0.0)), 2)
        linha["precisao_passes"] = (
            round(100 * linha["passes_certos"] / linha["passes"], 1) if linha["passes"] else 0.0
        )
        linhas.append(linha)

    return pd.DataFrame(linhas)


def validar_time(dados: DadosPartida, time: str | None) -> str | None:
    """Devolve o nome do time como está nos dados, ignorando maiúsculas."""
    if time is None:
        return None
    times = times_da_partida(dados)
    for nome in times:
        if nome.lower() == time.lower():
            return nome
    raise TimeDesconhecido(f"Time desconhecido. Use um destes: {', '.join(times)}.")


def totais_dos_times(dados: DadosPartida, periodo: int | None = None) -> dict[str, dict]:
    """Totais de cada time, mandante primeiro.

    Os gols seguem o placar (incluem gols contra a favor); o resto é a soma dos
    jogadores.
    """
    somas = tabela_estatisticas(dados, periodo).groupby("time")[list(METRICAS_DE_TIME)].sum()
    totais = {
        time: {
            m: round(float(somas.at[time, m]), 2) if m == "xg" else int(somas.at[time, m])
            for m in METRICAS_DE_TIME
        }
        for time in times_da_partida(dados)
    }
    gols = filtrar(eventos_principais(dados), tipos=["gol"], periodo=periodo)
    for time in totais:
        totais[time]["gols"] = sum(g.time == time for g in gols)
    return totais


def ranking_jogadores(
    dados: DadosPartida,
    metrica: str,
    periodo: int | None = None,
    time: str | None = None,
    quantidade: int = 5,
) -> dict:
    """Jogadores com registro na métrica, do maior para o menor.

    "lideres" traz todos os empatados na primeira posição.
    """
    if metrica not in METRICAS:
        raise ValueError(f"Métrica inválida. Use uma destas: {', '.join(METRICAS)}.")
    time = validar_time(dados, time)
    tabela = tabela_estatisticas(dados, periodo)
    if time:
        tabela = tabela[tabela["time"] == time]
    tabela = tabela[tabela[metrica] > 0].sort_values(metrica, ascending=False, kind="stable")

    registros = [
        {
            "jogador_id": int(r["jogador_id"]),
            "nome": r["nome"],
            "time": r["time"],
            "valor": r[metrica],
        }
        for r in tabela.to_dict("records")
    ]
    return {
        "metrica": metrica,
        "periodo": periodo,
        "time": time,
        "lideres": [r for r in registros if r["valor"] == registros[0]["valor"]],
        "ranking": registros[:quantidade],
    }


def perfil_jogador(
    dados: DadosPartida, busca: str | int, periodo: int | None = None
) -> dict:
    """Perfil de um jogador: identificação e estatísticas na partida."""
    jogador = encontrar_jogador(dados, busca)
    tabela = tabela_estatisticas(dados, periodo)
    linha = tabela[tabela["jogador_id"] == jogador["jogador_id"]]

    titulares = {
        int(item["player"]["id"])
        for escalacao in coluna(dados.eventos, "tactics")[dados.eventos["type"] == "Starting XI"]
        for item in escalacao["lineup"]
    }
    # Quem ficou no banco não aparece na tabela e fica com tudo zerado
    estatisticas = (
        {m: linha[m].item() for m in METRICAS} if not linha.empty else {m: 0 for m in METRICAS}
    )
    return {
        **jogador,
        "titular": jogador["jogador_id"] in titulares,
        "entrou_em_campo": not linha.empty,
        "periodo": periodo,
        "estatisticas": estatisticas,
    }


def comparar_jogadores(
    dados: DadosPartida,
    busca_a: str | int,
    busca_b: str | int,
    periodo: int | None = None,
) -> dict:
    """Perfis lado a lado e, por métrica, quem foi melhor (None se empatou)."""
    a = perfil_jogador(dados, busca_a, periodo)
    b = perfil_jogador(dados, busca_b, periodo)
    if a["jogador_id"] == b["jogador_id"]:
        raise JogadoresIguais("Escolha dois jogadores diferentes para comparar.")

    comparacao = []
    for metrica in METRICAS:
        valor_a, valor_b = a["estatisticas"][metrica], b["estatisticas"][metrica]
        melhor = None
        if valor_a != valor_b:
            a_melhor = (valor_a < valor_b) == (metrica in _MENOR_E_MELHOR)
            melhor = a["nome"] if a_melhor else b["nome"]
        comparacao.append(
            {"metrica": metrica, "valor_a": valor_a, "valor_b": valor_b, "melhor": melhor}
        )
    return {"jogador_a": a, "jogador_b": b, "comparacao": comparacao}


def _principal(argumentos: list[str]) -> int:
    if len(argumentos) != 2:
        print("Uso: python -m app.core.jogadores <match_id> <nome do jogador>")
        return 2
    try:
        dados = obter_dados_partida(int(argumentos[0]))
        perfil = perfil_jogador(dados, argumentos[1])
    except (ErroDados, ValueError) as erro:
        print(erro)
        return 1
    print(json.dumps(perfil, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_principal(sys.argv[1:]))
