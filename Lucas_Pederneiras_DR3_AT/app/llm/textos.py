"""Sumarização e narração de partidas com o LLM.

Uso pela linha de comando:
    python -m app.llm.textos 3869685
    python -m app.llm.textos 3869685 humoristico
"""

import json
import sys

from langchain_core.language_models import BaseLanguageModel

from app.core.dados import DadosPartida, ErroDados, obter_dados_partida
from app.llm.cliente import ErroLLM, gerar_texto
from app.llm.fatos import fatos_da_partida, fatos_do_jogador, ficha_tecnica
from app.llm.prompts import ESTILOS, PROMPT_JOGADOR, PROMPT_NARRACAO, PROMPT_RESUMO


def _em_json(fatos: dict) -> str:
    return json.dumps(fatos, ensure_ascii=False, separators=(",", ":"))


def resumir_partida(dados: DadosPartida, llm: BaseLanguageModel | None = None) -> str:
    """Resumo descritivo dos eventos principais."""
    fatos = fatos_da_partida(dados)
    return gerar_texto(PROMPT_RESUMO, {"fatos": _em_json(fatos)}, llm, temperatura=0.2)


def narrar_partida(
    dados: DadosPartida, estilo: str, llm: BaseLanguageModel | None = None
) -> str:
    """Narração no estilo escolhido: formal, humoristico ou tecnico.

    A técnica termina com a ficha da partida, gerada em código.
    """
    if estilo not in ESTILOS:
        raise ValueError(f"Estilo inválido. Use um destes: {', '.join(ESTILOS)}.")

    # Só a análise técnica recebe estatísticas
    fatos = fatos_da_partida(dados, detalhado=estilo == "tecnico")
    variaveis = {"instrucao_estilo": ESTILOS[estilo]["instrucao"], "fatos": _em_json(fatos)}
    texto = gerar_texto(PROMPT_NARRACAO, variaveis, llm, ESTILOS[estilo]["temperatura"])
    if estilo == "tecnico":
        return f"{texto}\n\n{ficha_tecnica(dados)}"
    return texto


def analisar_jogador(
    dados: DadosPartida,
    busca: str | int,
    periodo: int | None = None,
    llm: BaseLanguageModel | None = None,
) -> str:
    """Análise em texto da atuação de um jogador."""
    fatos = fatos_do_jogador(dados, busca, periodo)
    # Sem tempo em campo não há o que analisar, e o modelo não é chamado
    if not fatos["estatisticas"]["minutos"]:
        return f"{fatos['jogador']} não entrou em campo no trecho analisado."
    return gerar_texto(PROMPT_JOGADOR, {"fatos": _em_json(fatos)}, llm, temperatura=0.2)


def _principal(argumentos: list[str]) -> int:
    if len(argumentos) not in (1, 2):
        print(f"Uso: python -m app.llm.textos <match_id> [{'|'.join(ESTILOS)}]")
        return 2
    try:
        dados = obter_dados_partida(int(argumentos[0]))
        if len(argumentos) == 1:
            print(resumir_partida(dados))
        else:
            print(narrar_partida(dados, argumentos[1]))
    except (ErroDados, ErroLLM, ValueError) as erro:
        print(erro)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_principal(sys.argv[1:]))
