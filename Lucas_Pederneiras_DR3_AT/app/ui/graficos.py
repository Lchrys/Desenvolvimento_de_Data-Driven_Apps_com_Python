"""Gráficos Plotly da interface.

A cor acompanha a entidade: cada time tem a sua em todos os gráficos, e a
comparação entre jogadores usa um par próprio.
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from app.ui.rotulos import METRICAS

CORES_TIMES = ("#257de0", "#f47230")  # mandante, visitante
CORES_JOGADORES = ("#00b894", "#6a4ce2")


def _formatar(valor) -> str:
    return f"{valor:g}".replace(".", ",")


def paineis(valores: dict[str, dict], metricas: list[str], cores: tuple[str, str]) -> go.Figure:
    """Um painel por métrica, cada um com sua própria escala.

    valores: nome da série (time ou jogador) -> {métrica: número}.
    """
    colunas = 4
    linhas = -(-len(metricas) // colunas)
    figura = make_subplots(
        rows=linhas,
        cols=colunas,
        subplot_titles=[METRICAS[m] for m in metricas],
        vertical_spacing=0.18 if linhas > 1 else 0.1,
    )
    for posicao, metrica in enumerate(metricas):
        linha, coluna = divmod(posicao, colunas)
        for (nome, dados), cor in zip(valores.items(), cores):
            figura.add_bar(
                x=[nome],
                y=[dados[metrica]],
                name=nome,
                legendgroup=nome,
                showlegend=posicao == 0,
                marker={"color": cor, "cornerradius": 4},
                text=[_formatar(dados[metrica])],
                textposition="outside",
                cliponaxis=False,
                hovertemplate=f"{nome}<br>{METRICAS[metrica]}: %{{text}}<extra></extra>",
                row=linha + 1,
                col=coluna + 1,
            )
    figura.update_xaxes(showticklabels=False)
    figura.update_yaxes(visible=False, rangemode="tozero")
    figura.update_layout(
        height=250 * linhas + 40,
        margin={"l": 10, "r": 10, "t": 80, "b": 10},
        legend={"orientation": "h", "y": 1.0, "yanchor": "top", "yref": "container"},
        bargap=0.25,
    )
    return figura


def ranking(tabela: pd.DataFrame, metrica: str, times: list[str], quantidade: int) -> go.Figure:
    """Barras horizontais com os líderes de uma métrica, coloridas por time."""
    lideres = tabela.sort_values(metrica, ascending=False).head(quantidade)
    figura = go.Figure()
    for time, cor in zip(times, CORES_TIMES):
        do_time = lideres[lideres["time"] == time]
        figura.add_bar(
            x=do_time[metrica],
            y=do_time["nome"],
            orientation="h",
            name=time,
            marker={"color": cor, "cornerradius": 4},
            text=[_formatar(v) for v in do_time[metrica]],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>" + METRICAS[metrica] + ": %{text}<extra></extra>",
        )
    figura.update_yaxes(categoryorder="array", categoryarray=list(lideres["nome"])[::-1])
    figura.update_xaxes(showgrid=False, showticklabels=False)
    figura.update_layout(
        height=34 * len(lideres) + 90,
        margin={"l": 10, "r": 40, "t": 40, "b": 10},
        legend={"orientation": "h", "y": 1.0, "yanchor": "bottom"},
        bargap=0.3,
    )
    return figura
