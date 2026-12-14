"""Eventos principais e placar de uma partida.

A disputa de pênaltis (período 5) não conta no placar do jogo.
"""

from dataclasses import dataclass

import pandas as pd

from app.core.dados import DadosPartida

DISPUTA_PENALTIS = 5

TIPOS = (
    "gol",
    "gol_contra",
    "penalti_perdido",
    "cartao_amarelo",
    "cartao_vermelho",
    "substituicao",
)

_CARTOES = {
    "Yellow Card": ("cartao_amarelo", None),
    "Second Yellow": ("cartao_vermelho", "segundo amarelo"),
    "Red Card": ("cartao_vermelho", None),
}


@dataclass
class EventoPrincipal:
    tipo: str
    periodo: int
    minuto: int  # minuto de jogo, como na transmissão (22:24 é o minuto 23)
    time: str  # em gol contra, é o time beneficiado
    jogador: str
    jogador_id: int
    detalhe: str | None = None
    assistente: str | None = None
    substituto: str | None = None


def coluna(eventos: pd.DataFrame, nome: str) -> pd.Series:
    """Coluna do DataFrame; vazia se a partida não tiver nenhum evento com o campo."""
    if nome in eventos:
        return eventos[nome]
    return pd.Series(None, index=eventos.index, dtype=object)


def times_da_partida(dados: DadosPartida) -> list[str]:
    """Nomes dos dois times, mandante primeiro."""
    eventos = dados.eventos
    return list(eventos.loc[eventos["type"] == "Starting XI", "team"])


def nomes_curtos(dados: DadosPartida) -> dict[int, str]:
    """ID do jogador -> apelido (ou nome completo, se não houver apelido)."""
    nomes = {}
    for jogadores in dados.escalacoes.values():
        for j in jogadores.itertuples():
            apelido = j.player_nickname
            nomes[int(j.player_id)] = apelido if isinstance(apelido, str) else j.player_name
    return nomes


def eventos_principais(dados: DadosPartida) -> list[EventoPrincipal]:
    """Gols, pênaltis perdidos, cartões e substituições, em ordem cronológica."""
    eventos = dados.eventos
    nomes = nomes_curtos(dados)
    times = times_da_partida(dados)

    tipo = eventos["type"]
    resultado_chute = coluna(eventos, "shot_outcome")
    tipo_chute = coluna(eventos, "shot_type")
    passe_chave = coluna(eventos, "shot_key_pass_id")
    cartao = coluna(eventos, "foul_committed_card").fillna(
        coluna(eventos, "bad_behaviour_card")
    )
    substituto = coluna(eventos, "substitution_replacement_id")
    motivo_saida = coluna(eventos, "substitution_outcome")

    # ID do passe -> autor, apenas para passes que terminaram em gol
    assistencias = eventos[coluna(eventos, "pass_goal_assist") == True]  # noqa: E712
    assistentes = dict(zip(assistencias["id"], assistencias["player_id"]))

    principais = []

    def adicionar(i, categoria, **extras):
        jogador_id = int(eventos.at[i, "player_id"])
        extras.setdefault("time", eventos.at[i, "team"])
        principais.append(
            EventoPrincipal(
                tipo=categoria,
                periodo=int(eventos.at[i, "period"]),
                minuto=int(eventos.at[i, "minute"]) + 1,
                jogador=nomes.get(jogador_id, eventos.at[i, "player"]),
                jogador_id=jogador_id,
                **extras,
            )
        )

    for i in eventos.index:
        no_jogo = eventos.at[i, "period"] != DISPUTA_PENALTIS

        if tipo[i] == "Shot" and no_jogo:
            penalti = tipo_chute[i] == "Penalty"
            if resultado_chute[i] == "Goal":
                autor = assistentes.get(passe_chave[i])
                adicionar(
                    i,
                    "gol",
                    detalhe="pênalti" if penalti else None,
                    assistente=nomes.get(int(autor)) if autor is not None else None,
                )
            elif penalti:
                adicionar(i, "penalti_perdido")

        elif tipo[i] == "Own Goal Against" and no_jogo:
            adversario = next(t for t in times if t != eventos.at[i, "team"])
            adicionar(i, "gol_contra", time=adversario)

        elif tipo[i] == "Substitution":
            adicionar(
                i,
                "substituicao",
                substituto=nomes.get(int(substituto[i])),
                detalhe="lesão" if motivo_saida[i] == "Injury" else None,
            )

        # Cartões valem mesmo na disputa de pênaltis
        if isinstance(cartao[i], str) and cartao[i] in _CARTOES:
            categoria, detalhe = _CARTOES[cartao[i]]
            adicionar(i, categoria, detalhe=detalhe)

    return principais


def filtrar(
    principais: list[EventoPrincipal],
    tipos: list[str] | None = None,
    time: str | None = None,
    periodo: int | None = None,
    jogador_id: int | None = None,
) -> list[EventoPrincipal]:
    """Filtra os eventos. Pedir "gol" também traz os gols contra."""
    if tipos and "gol" in tipos:
        tipos = [*tipos, "gol_contra"]
    return [
        e
        for e in principais
        if (not tipos or e.tipo in tipos)
        and (time is None or e.time == time)
        and (periodo is None or e.periodo == periodo)
        and (jogador_id is None or e.jogador_id == jogador_id)
    ]


def placar(dados: DadosPartida) -> dict:
    """Placar do jogo e, se houve, da disputa de pênaltis."""
    times = times_da_partida(dados)
    gols = {t: 0 for t in times}
    for evento in eventos_principais(dados):
        if evento.tipo in ("gol", "gol_contra"):
            gols[evento.time] += 1

    eventos = dados.eventos
    disputa = eventos[(eventos["period"] == DISPUTA_PENALTIS) & (eventos["type"] == "Shot")]
    penaltis = None
    if not disputa.empty:
        convertidos = disputa[coluna(disputa, "shot_outcome") == "Goal"]
        penaltis = {t: int((convertidos["team"] == t).sum()) for t in times}

    return {"times": times, "gols": gols, "penaltis": penaltis}
