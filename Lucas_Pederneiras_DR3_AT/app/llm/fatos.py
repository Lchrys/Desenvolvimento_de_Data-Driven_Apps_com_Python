"""Transforma os dados da partida em fatos compactos para o prompt.

Tudo o que é conta ou conclusão (placar, vencedor, totais) é calculado aqui, para
o modelo apenas redigir.
"""

from app.core.dados import DadosPartida
from app.core.eventos import eventos_principais, placar
from app.core.jogadores import perfil_jogador, tabela_estatisticas

_PERIODOS = {
    1: "1º tempo",
    2: "2º tempo",
    3: "1º tempo da prorrogação",
    4: "2º tempo da prorrogação",
    5: "disputa de pênaltis",
}


def _resultado(info: dict) -> str:
    casa, fora = info["times"]
    gols = info["gols"]
    if gols[casa] != gols[fora]:
        vencedor = max(info["times"], key=gols.get)
        return f"{vencedor} venceu no tempo de jogo"
    penaltis = info["penaltis"]
    if penaltis:
        vencedor = max(info["times"], key=penaltis.get)
        return (
            f"empate em {gols[casa]} a {gols[fora]}; {vencedor} venceu a disputa de "
            f"pênaltis por {max(penaltis.values())} a {min(penaltis.values())}"
        )
    return "empate"


def _momento(evento) -> dict:
    # Na disputa de pênaltis o relógio não tem significado
    momento = {"periodo": _PERIODOS[evento.periodo]}
    if evento.periodo != 5:
        momento["minuto"] = evento.minuto
    return momento


def _efeito(antes_autor: int, antes_outro: int) -> str:
    """O que o gol fez com o placar, do ponto de vista de quem marcou."""
    if antes_autor == antes_outro:
        return "abriu o placar" if antes_autor == 0 else "passou à frente"
    if antes_autor > antes_outro:
        return "ampliou a vantagem"
    return "empatou" if antes_autor + 1 == antes_outro else "diminuiu a desvantagem"


def _gols(lances: list, times: list[str]) -> list[dict]:
    casa, fora = times
    parcial = {casa: 0, fora: 0}
    gols = []
    for evento in lances:
        if evento.tipo not in ("gol", "gol_contra"):
            continue
        outro = fora if evento.time == casa else casa
        efeito = _efeito(parcial[evento.time], parcial[outro])
        parcial[evento.time] += 1

        if evento.tipo == "gol_contra":
            como = "gol contra"
        elif evento.detalhe == "pênalti":
            como = "cobrança de pênalti"
        else:
            como = "bola em jogo (não foi pênalti)"

        gol = {
            "ordem": len(gols) + 1,
            **_momento(evento),
            "autor": evento.jogador,
            "gol_para": evento.time,
            "como": como,
            "efeito": efeito,
            "placar_depois": f"{casa} {parcial[casa]} x {parcial[fora]} {fora}",
        }
        if evento.assistente:
            gol["assistente"] = evento.assistente
        gols.append(gol)
    return gols


def _comparar_times(totais: dict, times: list[str]) -> dict:
    casa, fora = times
    comparacao = {}
    for metrica, valor in totais[casa].items():
        outro = totais[fora][metrica]
        if valor == outro:
            maior = "iguais"
        else:
            maior = casa if valor > outro else fora
        comparacao[metrica] = {casa: valor, fora: outro, "maior": maior}
    return comparacao


def fatos_da_partida(dados: DadosPartida, detalhado: bool = False) -> dict:
    """Placar, gols, expulsões e cartões; com detalhado=True, as estatísticas.

    Listas longas (cartões e substituições) ficam fora do prompt: o modelo erra ao
    copiá-las, então elas são montadas em código por ficha_tecnica().
    """
    info = placar(dados)
    times = info["times"]
    casa, fora = times
    lances = eventos_principais(dados)

    def do_tipo(tipo):
        return [e for e in lances if e.tipo == tipo]

    def jogador_e_time(evento):
        return {**_momento(evento), "jogador": evento.jogador, "time": evento.time}

    gols = _gols(lances, times)
    fatos = {
        "mandante": casa,
        "visitante": fora,
        "placar_final": f"{casa} {info['gols'][casa]} x {info['gols'][fora]} {fora}",
        "resultado": _resultado(info),
        "total_de_gols": len(gols),
        "gols": gols,
        "penaltis_perdidos_no_jogo": [jogador_e_time(e) for e in do_tipo("penalti_perdido")],
        "expulsoes": [jogador_e_time(e) for e in do_tipo("cartao_vermelho")],
        "total_de_cartoes_amarelos": {
            t: sum(e.time == t for e in do_tipo("cartao_amarelo")) for t in times
        },
    }

    if detalhado:
        tabela = tabela_estatisticas(dados)
        metricas = {
            "finalizacoes": "finalizacoes",
            "finalizacoes_no_alvo": "finalizacoes_no_alvo",
            "xg": "xg",
            "passes": "passes_tentados",
            "passes_certos": "passes_certos",
            "desarmes": "desarmes_tentados",
            "interceptacoes": "interceptacoes",
            "faltas_cometidas": "faltas_cometidas",
        }
        somas = tabela.groupby("time")[list(metricas)].sum()
        totais = {
            t: {
                rotulo: round(float(somas.at[t, m]), 2) if m == "xg" else int(somas.at[t, m])
                for m, rotulo in metricas.items()
            }
            for t in times
        }
        fatos["estatisticas_dos_times"] = _comparar_times(totais, times)

        fatos["lideres_individuais"] = {}
        for metrica in ("passes", "finalizacoes", "desarmes"):
            maximo = tabela[metrica].max()
            lideres = tabela[tabela[metrica] == maximo]
            fatos["lideres_individuais"][metricas[metrica]] = {
                "jogadores": list(lideres["nome"]),
                "total": int(maximo),
            }

    return fatos


def ficha_tecnica(dados: DadosPartida) -> str:
    """Números, cartões e substituições em Markdown, sem passar pelo modelo."""
    fatos = fatos_da_partida(dados, detalhado=True)
    casa, fora = fatos["mandante"], fatos["visitante"]
    linhas = ["### Ficha da partida", "", f"| Estatística | {casa} | {fora} |", "|---|---|---|"]
    for metrica, valores in fatos["estatisticas_dos_times"].items():
        rotulo = metrica.replace("_", " ")
        linhas.append(f"| {rotulo} | {valores[casa]} | {valores[fora]} |")

    def quando(evento):
        return "disputa de pênaltis" if evento.periodo == 5 else f"{evento.minuto}'"

    lances = eventos_principais(dados)
    secoes = {
        "Cartões": [
            f"- {quando(e)} {e.jogador} ({e.time}): "
            f"{'amarelo' if e.tipo == 'cartao_amarelo' else 'vermelho'}"
            for e in lances
            if e.tipo in ("cartao_amarelo", "cartao_vermelho")
        ],
        "Substituições": [
            f"- {quando(e)} {e.time}: sai {e.jogador}, entra {e.substituto}"
            for e in lances
            if e.tipo == "substituicao"
        ],
    }
    for titulo, itens in secoes.items():
        if itens:
            linhas += ["", f"**{titulo}**", "", *itens]
    return "\n".join(linhas)


def fatos_do_jogador(dados: DadosPartida, busca: str | int, periodo: int | None = None) -> dict:
    """Estatísticas, lances e lideranças de um jogador, para a análise do perfil."""
    perfil = perfil_jogador(dados, busca, periodo)
    nome = perfil["nome"]

    lances = []
    for e in eventos_principais(dados):
        if periodo is not None and e.periodo != periodo:
            continue
        if e.jogador_id == perfil["jogador_id"]:
            acao = "saiu substituído" if e.tipo == "substituicao" else e.tipo
        elif e.substituto == nome:
            acao = "entrou em campo"
        elif e.assistente == nome:
            acao = f"deu assistência para o gol de {e.jogador}"
        else:
            continue
        lance = {**_momento(e), "acao": acao}
        if e.tipo == "gol" and e.jogador_id == perfil["jogador_id"] and e.detalhe:
            lance["detalhe"] = e.detalhe
        lances.append(lance)

    # Em quais estatísticas ninguém na partida fez mais que ele
    tabela = tabela_estatisticas(dados, periodo)
    lideranca = {}
    for metrica in (
        "gols", "assistencias", "finalizacoes", "passes", "passes_para_finalizacao",
        "desarmes", "interceptacoes", "dribles_certos",
    ):
        valor = perfil["estatisticas"][metrica]
        if valor > 0 and valor == tabela[metrica].max():
            empatado = (tabela[metrica] == valor).sum() > 1
            lideranca[metrica] = "líder empatado" if empatado else "líder isolado"

    return {
        "jogador": nome,
        "time": perfil["time"],
        "titular": perfil["titular"],
        "trecho_analisado": _PERIODOS[periodo] if periodo else "jogo todo",
        "estatisticas": perfil["estatisticas"],
        "lances": lances,
        "lideranca_na_partida": lideranca,
    }
