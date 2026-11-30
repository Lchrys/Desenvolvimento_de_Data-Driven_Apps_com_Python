"""Testes dos casos de uso do Mala Pronta.

Parte 1: testa cada ferramenta sozinha (sem LLM, sem chave).
Parte 2: testa o agente completo com os casos de uso (precisa da chave OpenAI).

Para executar:  python testes.py
"""
import os

from ferramentas import (
    calcular_orcamento,
    consultar_clima,
    converter_moeda,
    resumo_destino,
)

print("=== PARTE 1: ferramentas ===")
print(consultar_clima.invoke({"raciocinio": "teste", "cidade": "Lisboa"}))
print(consultar_clima.invoke({"raciocinio": "teste", "cidade": "CidadeQueNaoExiste123"}))
print(converter_moeda.invoke({"raciocinio": "teste", "valor": 100, "moeda_origem": "EUR", "moeda_destino": "BRL"}))
print(converter_moeda.invoke({"raciocinio": "teste", "valor": 100, "moeda_origem": "XXX", "moeda_destino": "BRL"}))
print(resumo_destino.invoke({"raciocinio": "teste", "destino": "Tóquio"})[:300])
print(resumo_destino.invoke({"raciocinio": "teste", "destino": "Xyzabc123qwe"}))
print(calcular_orcamento.invoke({"raciocinio": "teste", "gasto_por_dia": 15000, "moeda_gasto": "JPY", "dias": 5, "orcamento_total": 8000, "moeda_orcamento": "BRL"}))

print("\n--- entradas inválidas (devem dar mensagem clara, sem quebrar) ---")
print(converter_moeda.invoke({"raciocinio": "teste", "valor": 100, "moeda_origem": "EUR", "moeda_destino": "EUR"}))
print(converter_moeda.invoke({"raciocinio": "teste", "valor": -50, "moeda_origem": "EUR", "moeda_destino": "BRL"}))
print(consultar_clima.invoke({"raciocinio": "teste", "cidade": "Lisboa", "data_inicio": "2026-12-05", "data_fim": "2026-11-29"}))
print(consultar_clima.invoke({"raciocinio": "teste", "cidade": "Lisboa", "data_inicio": "29/11", "data_fim": "05/12"}))
print(calcular_orcamento.invoke({"raciocinio": "teste", "gasto_por_dia": -10, "moeda_gasto": "BRL", "dias": 3, "orcamento_total": 100, "moeda_orcamento": "BRL"}))

print("\n=== PARTE 2: agente ===")
from dotenv import load_dotenv

load_dotenv()
if not os.getenv("OPENAI_API_KEY"):
    print("OPENAI_API_KEY não encontrada. Pulando os testes do agente.")
else:
    from agente import criar_agente, perguntar

    agente = criar_agente()

    # (id da conversa, pergunta). O mesmo id compartilha a memória.
    casos = [
        ("c1", "Vou para Lisboa semana que vem, preciso de casaco?"),
        ("c2", "Quanto são 3000 euros em reais?"),
        ("c3", "Tenho R$ 8000 para 5 dias em Tóquio, gastando 15000 ienes por dia. Sobra dinheiro?"),
        ("c4", "Qual o clima em Tóquio?"),
        ("c4", "E em Osaka?"),  # teste de memória: depende da pergunta anterior
        ("c5", "Qual o clima em Atlantida Perdida?"),  # teste de erro
        ("c6", "Me fale sobre Tóquio, quero conhecer a cidade."),  # ferramenta de destinos
        ("c7", "Qual o clima em Lisboa?"),
        ("c7", "Irei chegar no dia 10/12"),  # data específica + memória da cidade
        ("c8", "Me dê uma receita de bolo de chocolate"),  # assunto fora do escopo
    ]
    for id_conversa, pergunta in casos:
        print(f"\n[{id_conversa}] Pergunta: {pergunta}")
        resposta, passos = perguntar(agente, pergunta, id_conversa)
        for passo in passos:
            print("  ", passo)
        print("Resposta:", resposta)
