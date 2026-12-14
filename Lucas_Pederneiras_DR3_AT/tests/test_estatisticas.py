"""Testes de eventos e jogadores.

Os primeiros usam uma partida inventada, que cobre casos ausentes na partida de
exemplo (gol contra, expulsão). Os marcados com "rede" conferem a final de 2022.
"""

import pytest

from app.core import eventos, jogadores
from app.core.dados import obter_dados_partida


def test_gol_contra_conta_para_o_adversario(partida):
    assert eventos.placar(partida) == {
        "times": ["Azul", "Verde"], "gols": {"Azul": 1, "Verde": 0}, "penaltis": None,
    }


def test_filtro_por_tipo(partida):
    principais = eventos.eventos_principais(partida)
    vermelhos = eventos.filtrar(principais, tipos=["cartao_vermelho"])
    assert [(e.jogador, e.minuto) for e in vermelhos] == [("Bruno Reis", 31)]


def test_minutos_com_substituicao_e_expulsao(partida):
    assert jogadores.minutos_jogados(partida) == {1: 90, 2: 45, 3: 45, 4: 90, 5: 30}
    assert jogadores.minutos_jogados(partida, periodo=2) == {1: 45, 2: 0, 3: 45, 4: 45, 5: 0}


@pytest.mark.parametrize("busca", ["joao silva", "JOÃO", 1])
def test_busca_ignora_acentos_e_aceita_id(partida, busca):
    assert jogadores.encontrar_jogador(partida, busca)["jogador_id"] == 1


def test_busca_ambigua_e_inexistente(partida):
    with pytest.raises(jogadores.JogadorAmbiguo) as erro:
        jogadores.encontrar_jogador(partida, "Silva")
    assert len(erro.value.candidatos) == 2
    with pytest.raises(jogadores.JogadorNaoEncontrado):
        jogadores.encontrar_jogador(partida, "Zico")


def test_reserva_nao_utilizado_fica_zerado(partida):
    perfil = jogadores.perfil_jogador(partida, "Reserva Santos")
    assert not perfil["entrou_em_campo"]
    assert set(perfil["estatisticas"].values()) == {0}


def test_comparacao_considera_que_menos_cartoes_e_melhor(partida):
    resultado = jogadores.comparar_jogadores(partida, "João Silva", "Bruno Reis")
    melhor = {c["metrica"]: c["melhor"] for c in resultado["comparacao"]}
    assert melhor["minutos"] == "João Silva"
    assert melhor["cartoes_vermelhos"] == "João Silva"
    assert melhor["passes"] is None


def test_comparar_o_mesmo_jogador_e_periodo_invalido(partida):
    with pytest.raises(ValueError):
        jogadores.comparar_jogadores(partida, 1, "João Silva")
    with pytest.raises(ValueError):
        jogadores.tabela_estatisticas(partida, periodo=5)


@pytest.fixture(scope="module")
def final():
    return obter_dados_partida(3869685)


@pytest.mark.rede
def test_final_placar_e_eventos(final):
    resultado = eventos.placar(final)
    assert resultado["gols"] == {"Argentina": 3, "France": 3}
    assert resultado["penaltis"] == {"Argentina": 4, "France": 2}

    principais = eventos.eventos_principais(final)
    gols = [(e.jogador, e.minuto) for e in eventos.filtrar(principais, tipos=["gol"])]
    assert gols == [
        ("Lionel Messi", 23), ("Ángel Di María", 36), ("Kylian Mbappé", 80),
        ("Kylian Mbappé", 81), ("Lionel Messi", 108), ("Kylian Mbappé", 118),
    ]
    assert len(eventos.filtrar(principais, tipos=["cartao_amarelo"])) == 8
    assert len(eventos.filtrar(principais, tipos=["substituicao"])) == 13


@pytest.mark.rede
def test_final_estatisticas(final):
    perfil = jogadores.perfil_jogador(final, "Messi")
    brutos = final.eventos[
        (final.eventos["player_id"] == perfil["jogador_id"]) & (final.eventos["period"] < 5)
    ]
    estatisticas = perfil["estatisticas"]
    assert estatisticas["gols"] == 2
    assert estatisticas["passes"] == (brutos["type"] == "Pass").sum()
    assert estatisticas["finalizacoes"] == (brutos["type"] == "Shot").sum()
    assert estatisticas["minutos"] == 141  # 120 minutos mais os acréscimos
    assert jogadores.perfil_jogador(final, "Mbappe")["estatisticas"]["gols"] == 3


def test_filtro_de_gol_inclui_gol_contra(partida):
    principais = eventos.eventos_principais(partida)
    assert [e.tipo for e in eventos.filtrar(principais, tipos=["gol"])] == ["gol_contra"]
    assert len(eventos.filtrar(principais, tipos=["gol_contra"])) == 1


def test_totais_e_ranking_dos_times(partida):
    totais = jogadores.totais_dos_times(partida)
    assert list(totais) == ["Azul", "Verde"]
    assert totais["Verde"]["cartoes_vermelhos"] == 1
    assert (totais["Azul"]["gols"], totais["Verde"]["gols"]) == (1, 0)

    ranking = jogadores.ranking_jogadores(partida, "minutos", quantidade=1)
    assert {r["nome"] for r in ranking["lideres"]} == {"João Silva", "André Lima"}
    assert len(ranking["ranking"]) == 1
    assert jogadores.ranking_jogadores(partida, "passes")["lideres"] == []
    with pytest.raises(jogadores.TimeDesconhecido):
        jogadores.ranking_jogadores(partida, "minutos", time="Roxo")
