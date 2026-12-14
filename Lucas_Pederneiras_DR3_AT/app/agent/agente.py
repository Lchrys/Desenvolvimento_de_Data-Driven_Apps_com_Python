"""Agente ReAct: Pensamento, Ação e Observação sobre os dados da partida.

Uso pela linha de comando:
    python -m app.agent.agente 3869685 "Quem deu mais passes na partida?"
"""

import sys
import uuid
from dataclasses import dataclass

import openai
from langchain.agents import create_agent
from langchain.agents.middleware import before_model, wrap_model_call
from langchain.messages import RemoveMessage
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph.message import REMOVE_ALL_MESSAGES

from app.agent.ferramentas import criar_ferramentas
from app.core.dados import DadosPartida, ErroDados, obter_dados_partida
from app.core.eventos import times_da_partida
from app.llm.cliente import ErroLLM, LLMRespostaInvalida, criar_llm, traduzir_erro

PERGUNTAS_NA_MEMORIA = 3
LIMITE_DE_PASSOS = 14
TENTATIVAS_DO_MODELO = 3

PROMPT_SISTEMA = """Você é um analista de futebol que responde perguntas sobre uma \
única partida: {casa} (mandante) x {fora} (visitante). Nos dados, os times se chamam \
exatamente "{casa}" e "{fora}".

Como trabalhar (ReAct):
1. Pense no que precisa descobrir e escreva isso no campo "raciocinio".
2. Aja chamando a ferramenta adequada.
3. Observe o resultado. Se faltar informação, chame outra ferramenta; senão, responda.

Regras:
- Todo número, nome ou lance da resposta deve vir de uma ferramenta. Nunca use memória \
própria sobre a partida e nunca faça estimativas.
- "Primeiro tempo" é periodo=1 e "segundo tempo" é periodo=2. A prorrogação são os \
períodos 3 e 4.
- Se houver empate na liderança, cite todos os empatados.
- Campos terminados em "tentados" são tentativas; os terminados em "certos" são os \
bem-sucedidos. Nunca diga que um jogador completou o número de tentativas.
- Quando pedirem para comparar jogadores, use comparar_jogadores e comente as métricas mais relevantes, não apenas uma. Se um deles ainda não for conhecido, descubra antes.
- Se uma ferramenta disser que o nome é ambíguo e a conversa não deixar claro quem é, \
pergunte ao usuário.
- Se a pergunta não for sobre esta partida, diga que só responde sobre ela.
- Se os dados não permitirem responder, diga isso.
- Responda em português do Brasil, de forma direta, em poucas frases, traduzindo os \
nomes dos países."""

# Memória das conversas, compartilhada enquanto o processo estiver no ar
_memoria = InMemorySaver()


@dataclass
class Passo:
    pensamento: str
    ferramenta: str
    argumentos: dict
    observacao: str


@dataclass
class Resposta:
    resposta: str
    passos: list[Passo]
    conversa_id: str


@before_model
def janela_de_memoria(state, runtime):
    """Mantém apenas as últimas perguntas, para o contexto não crescer sem limite."""
    mensagens = state["messages"]
    perguntas = [i for i, m in enumerate(mensagens) if m.type == "human"]
    if len(perguntas) > PERGUNTAS_NA_MEMORIA:
        recentes = mensagens[perguntas[-PERGUNTAS_NA_MEMORIA] :]
        return {"messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES), *recentes]}
    return None


@wrap_model_call
def repetir_se_falhar(pedido, executar):
    """Repete a chamada quando o modelo erra os argumentos ou não escreve nada."""
    for tentativa in range(1, TENTATIVAS_DO_MODELO + 1):
        ultima = tentativa == TENTATIVAS_DO_MODELO
        try:
            resposta = executar(pedido)
        except openai.BadRequestError:
            if ultima:
                raise
            continue
        mensagem = resposta.result[-1]
        if ultima or mensagem.tool_calls or str(mensagem.content).strip():
            return resposta


def criar_agente(dados: DadosPartida, llm: BaseChatModel | None = None, memoria=None):
    casa, fora = times_da_partida(dados)
    return create_agent(
        model=llm or criar_llm(temperatura=0, esforco="medium"),
        tools=criar_ferramentas(dados),
        system_prompt=PROMPT_SISTEMA.format(casa=casa, fora=fora),
        middleware=[janela_de_memoria, repetir_se_falhar],
        checkpointer=memoria if memoria is not None else _memoria,
    )


def _passos(mensagens: list) -> list[Passo]:
    """Trilha de Pensamento, Ação e Observação da última pergunta."""
    inicio = max(i for i, m in enumerate(mensagens) if m.type == "human")
    observacoes = {m.tool_call_id: m.content for m in mensagens[inicio:] if m.type == "tool"}
    passos = []
    for mensagem in mensagens[inicio:]:
        for chamada in getattr(mensagem, "tool_calls", []):
            argumentos = dict(chamada["args"])
            passos.append(
                Passo(
                    pensamento=argumentos.pop("raciocinio", ""),
                    ferramenta=chamada["name"],
                    argumentos=argumentos,
                    observacao=str(observacoes.get(chamada["id"], "")),
                )
            )
    return passos


def perguntar(
    dados: DadosPartida,
    pergunta: str,
    conversa_id: str | None = None,
    llm: BaseChatModel | None = None,
) -> Resposta:
    """Responde uma pergunta; o mesmo conversa_id mantém o contexto."""
    conversa_id = conversa_id or uuid.uuid4().hex
    agente = criar_agente(dados, llm)
    # A partida faz parte da chave: uma conversa não mistura dados de jogos diferentes
    thread = f"{dados.match_id}:{conversa_id}"
    config = {"configurable": {"thread_id": thread}, "recursion_limit": LIMITE_DE_PASSOS * 2}

    try:
        resultado = agente.invoke(
            {"messages": [{"role": "user", "content": pergunta}]}, config=config
        )
    except GraphRecursionError as erro:
        _memoria.delete_thread(thread)  # evita retomar uma chamada pela metade
        raise LLMRespostaInvalida(
            "O agente não chegou a uma resposta. Tente uma pergunta mais específica."
        ) from erro
    except openai.OpenAIError as erro:
        _memoria.delete_thread(thread)
        raise traduzir_erro(erro) from erro

    mensagens = resultado["messages"]
    texto = mensagens[-1].content
    if not isinstance(texto, str) or not texto.strip():
        raise LLMRespostaInvalida("O agente não retornou texto. Tente novamente.")
    return Resposta(texto.strip(), _passos(mensagens), conversa_id)


def _principal(argumentos: list[str]) -> int:
    if len(argumentos) != 2:
        print('Uso: python -m app.agent.agente <match_id> "<pergunta>"')
        return 2
    try:
        resultado = perguntar(obter_dados_partida(int(argumentos[0])), argumentos[1])
    except (ErroDados, ErroLLM, ValueError) as erro:
        print(erro)
        return 1

    for passo in resultado.passos:
        print(f"Pensamento: {passo.pensamento}")
        print(f"Ação: {passo.ferramenta}({passo.argumentos})")
        print(f"Observação: {passo.observacao[:300]}\n")
    print(f"Resposta: {resultado.resposta}")
    return 0


if __name__ == "__main__":
    sys.exit(_principal(sys.argv[1:]))
