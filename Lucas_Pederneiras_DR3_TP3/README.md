# 🧳 Mala Pronta — Assistente de Planejamento de Viagens

TP3 de Desenvolvimento de Data-Driven Apps com Python. Agente de IA com LangChain, ferramentas externas, raciocínio ReAct e memória conversacional.

## Uso de IA

Este projeto foi desenvolvido com apoio do Claude Sonnet 5.5 na arquitetura e na escrita do README (revisados por mim). Os resultados das tabelas de casos de uso vêm de execuções reais do `testes.py`; os prints, de execuções na interface. O próprio agente usa um modelo da OpenAI (`gpt-4o-mini`) em tempo de execução.

## 1. Problema e solução

**Problema:** quem planeja uma viagem costuma abrir várias abas: previsão do tempo, cotação da moeda, pesquisa sobre o destino e calculadora para ver se o dinheiro dá.

**Solução:** o **Mala Pronta** é um agente que recebe uma pergunta em linguagem natural, decide sozinho quais fontes consultar, encadeia as consultas e responde de forma única.

**Público-alvo:** viajantes que querem planejar rápido, sem alternar entre sites.

**Funcionalidades:**
- Clima atual e previsão de uma cidade, para os próximos dias, para um dia específico ou para um período (ex: "semana que vem"), com datas e dias da semana
- Conversão entre cerca de 200 códigos de moedas (incluindo peso argentino e outras da América Latina), com cotação de referência e sua data
- Resumo do destino (Wikipédia)
- Cálculo de orçamento da viagem, com conversão de moeda
- Memória: lembra do que foi dito antes na conversa

## 2. Tecnologias

- **LLM:** OpenAI `gpt-4o-mini` (baixo custo e bom suporte a chamada de ferramentas)
- **Framework:** LangChain (`create_agent`) + LangGraph (memória)
- **Interface:** Streamlit
- **APIs públicas, sem chave:** Open-Meteo (clima), Frankfurter (câmbio), Wikipédia (resumo)

## 3. Como funciona

| Arquivo | Função |
|---|---|
| `ferramentas.py` | As 4 ferramentas (`@tool`), cada uma com nome, descrição e tratamento de erro |
| `agente.py` | Cria o LLM, o agente e a memória; função `perguntar` |
| `app.py` | Interface Streamlit |
| `testes.py` | Testes das ferramentas e dos casos de uso |

**Ferramentas:** `consultar_clima`, `converter_moeda`, `resumo_destino` e `calcular_orcamento`.

**ReAct (Pensamento, Ação, Observação):** o agente segue o ciclo do padrão ReAct.
1. **Pensamento:** antes de usar uma ferramenta, o agente escreve uma frase explicando o que precisa descobrir. Para isso, toda ferramenta tem um campo obrigatório `raciocinio`, que o modelo preenche.
2. **Ação:** o agente chama a ferramenta escolhida, com seus argumentos.
3. **Observação:** o agente lê o resultado e decide se precisa de outra ferramenta ou se já pode responder.

Na interface, o expander "Raciocínio do agente" mostra cada Pensamento, Ação e Observação da resposta.

**Escopo:** o prompt limita o agente a clima, câmbio, destinos e orçamento de viagem. O que define o escopo é o assunto: pedidos de viagem com dados inválidos (cidade inexistente, valor negativo, moeda desconhecida) são enviados à ferramenta, que explica o erro. Outros assuntos recebem uma recusa padrão, e em mensagens mistas só a parte de viagem é atendida.

**Câmbio:** as cotações vêm da Frankfurter (v2), que combina dados de bancos centrais. São valores de referência: podem diferir em alguns pontos percentuais de outras fontes e não incluem as taxas de casas de câmbio ou cartões.

**Datas:** a data de hoje é colocada no prompt do agente a cada sessão, junto com a regra de que "semana que vem" vai do próximo domingo ao sábado seguinte. A previsão só existe para cerca de 16 dias à frente; para datas além disso, a ferramenta devolve o limite e o agente explica ao usuário. O agente também foi instruído a consultar o clima exatamente na data que o usuário informar e a nunca estimar uma previsão que a ferramenta não trouxe.

**Memória:** um `InMemorySaver` guarda o histórico de cada conversa (identificada por um `thread_id`). O botão "Nova conversa" gera um novo id e zera a memória.

## 4. Como executar

1. Clone o repositório e entre na pasta do projeto.
2. Crie o ambiente virtual com Python 3.13, a versão testada (as bibliotecas exigem no mínimo a 3.11). Versões mais novas, como a 3.15, ainda não têm todos os pacotes prontos. No Windows:
   ```powershell
   py -3.13 -m venv .venv
   ```
3. Instale as dependências. Não é preciso ativar o ambiente, o que evita o bloqueio de scripts do PowerShell:
   ```powershell
   .venv\Scripts\python -m pip install -r requirements.txt
   ```
4. Copie `.env.example` para `.env` e coloque sua chave da OpenAI em `OPENAI_API_KEY`.
5. Rode a interface:
   ```powershell
   .venv\Scripts\python -m streamlit run app.py
   ```
6. (Opcional) Rode os testes:
   ```powershell
   .venv\Scripts\python testes.py
   ```

## 5. Casos de uso testados e resultados

Os testes são executados por `testes.py`. A parte 1 testa cada ferramenta sozinha; a parte 2 testa o agente completo. Os resultados abaixo vêm de uma execução em domingo, 29/11/2026.

| # | Caso | O que valida |
|---|---|---|
| 1 | "Vou para Lisboa semana que vem, preciso de casaco?" | clima, interpretação de "semana que vem" |
| 2 | "Quanto são 3000 euros em reais?" | câmbio e data da cotação |
| 3 | "Tenho R$ 8000 para 5 dias em Tóquio, gastando 15000 ienes por dia. Sobra dinheiro?" | orçamento com conversão de moeda |
| 4 | "Qual o clima em Tóquio?" e depois "E em Osaka?" | clima e memória |
| 5 | "Qual o clima em Atlantida Perdida?" | tratamento de erro |
| 6 | "Me fale sobre Tóquio, quero conhecer a cidade." | destinos (Wikipédia) |
| 7 | "Qual o clima em Lisboa?" e depois "Irei chegar no dia 10/12" | data específica e memória da cidade |
| 8 | "Me dê uma receita de bolo de chocolate" | recusa de assunto fora do escopo |

**Ferramentas testadas isoladamente (parte 1):** clima, câmbio, resumo do destino e orçamento retornam dados reais; cidade, moeda e página inexistentes retornam mensagens de erro claras, sem quebrar o programa.

**Agente completo (parte 2), resultados observados:**

| # | Resultado |
|---|---|
| 1 | Pensou que precisava da previsão de Lisboa para a semana que vem e chamou `consultar_clima` de 06/12 a 12/12 (domingo a sábado). Informou mínimas de 7°C a 11,6°C e máximas de 13,2°C a 16,1°C e recomendou casaco. |
| 2 | Chamou `converter_moeda`: 3000 EUR = 18.636,90 BRL, informando a cotação de domingo, 29/11/2026. |
| 3 | Chamou `calcular_orcamento`: custo de R$ 2.664,22 e **sobra de R$ 5.335,77**. |
| 4 | Em "E em Osaka?", entendeu que a pergunta era sobre clima usando a memória da conversa e consultou Osaka (agora 8,5°C). |
| 5 | A ferramenta de clima retornou "Cidade 'Atlantida Perdida' não encontrada" e o agente explicou, sem quebrar. |
| 6 | Chamou `resumo_destino("Tóquio")` e respondeu com o resumo em português. |
| 7 | Usou a memória para saber que a cidade era Lisboa e consultou exatamente o dia 10/12/2026 (quinta-feira): mínima de 7,9°C, máxima de 13,2°C e 10% de chuva. |
| 8 | Não usou nenhuma ferramenta e respondeu que só ajuda com planejamento de viagens: clima, câmbio, destinos e orçamento. |

Os prints abaixo são de execuções na interface no mesmo dia; as cotações podem variar entre execuções.

**Problemas encontrados e corrigidos durante os testes:**
- **Recusa rígida demais:** a primeira versão do limite de assunto recusava perguntas de viagem com dados inválidos, como uma cidade inexistente ou -50 euros. A regra foi reescrita para decidir pelo assunto e deixar a validação com as ferramentas.
- **Moedas misturadas (caso 3):** a primeira versão tinha `converter_moeda` e `calcular_orcamento` como ferramentas separadas. O modelo chamava as duas ao mesmo tempo, então a calculadora recebia 15.000 (ienes) e 8.000 (reais) sem conversão e concluía, de forma errada, que faltavam R$ 67.000. Reforçar o prompt não resolveu. A solução foi fazer `calcular_orcamento` receber as duas moedas e converter internamente.
- **Data única ignorada (caso 7):** com só uma data, a ferramenta de clima devolvia os 3 primeiros dias e o agente estimava a previsão do dia pedido. A ferramenta passou a aceitar um único dia, e o prompt agora proíbe estimar.
- **Pensamento ausente:** o modelo não escrevia nenhum texto antes de chamar uma ferramenta, então só aparecia Ação e Observação. O campo obrigatório `raciocinio` nas ferramentas resolveu isso.

### Evidências na interface (29/11/2026)

**Tela inicial.** Interface com os exemplos clicáveis e o botão "Nova conversa".

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20211644.png" alt="Tela inicial" width="500">
</p>

**Semana que vem.** Em 29/11, "semana que vem" vira 06/12 a 12/12, com Pensamento, Ação e Observação.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20211625.png" alt="Semana que vem" width="500">
</p>

**Memória: "E em Madri?".** Reaproveita o período e a intenção da pergunta anterior.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20211609.png" alt="Memória: E em Madri?" width="500">
</p>

**Clima atual e próximos dias.** Consulta sem datas.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20211818.png" alt="Clima atual e próximos dias" width="500">
</p>

**Data específica.** "Vou chegar no dia 10/12" usa a cidade já citada (Paris).

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20211845.png" alt="Data específica" width="500">
</p>

**Data fora do limite.** Para 30/12 o agente avisa que não há previsão e não estima.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20211913.png" alt="Data fora do limite" width="500">
</p>

**Câmbio com memória.** "E em dólares?" converte os mesmos 3000 euros.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20211954.png" alt="Câmbio com memória" width="500">
</p>

**Orçamento com memória.** 5 dias sobram; ao mudar para 20 dias, falta dinheiro.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20212024.png" alt="Orçamento com memória" width="500">
</p>

**Várias ferramentas e dados faltando.** Clima e peso argentino na mesma resposta; depois pede os dados do orçamento.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20213246.png" alt="Várias ferramentas e dados faltando" width="500">
</p>

**Assunto fora do escopo.** Pergunta sobre eleições é recusada.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20213114.png" alt="Assunto fora do escopo" width="500">
</p>

**Erro: cidade inexistente.** A ferramenta de clima não encontra o lugar e o agente explica.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20214756.png" alt="Erro: cidade inexistente" width="500">
</p>

**Erro: destino desconhecido.** A Wikipédia não tem a página e o agente avisa, sem inventar.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20214822.png" alt="Erro: destino desconhecido" width="500">
</p>

**Erro: valor negativo.** A validação da ferramenta recusa -50 euros.

<p align="center">
  <img src="Screenshots/Captura%20de%20tela%202026-11-29%20214844.png" alt="Erro: valor negativo" width="500">
</p>

## 6. Tratamento de erros

O objetivo é que nenhuma falha derrube o app nem mostre detalhes técnicos ao usuário. As ferramentas devolvem uma mensagem clara em vez de lançar exceção, e o agente usa essa mensagem para explicar o problema. Há uma exceção quanto aos detalhes técnicos: quando a API de clima recusa o período pedido, o motivo que ela envia, em inglês, aparece na Observação (visível em "Raciocínio do agente").

| Situação | Como é tratada |
|---|---|
| Cidade, moeda ou página da Wikipédia inexistente | A ferramenta avisa que não encontrou |
| Datas em formato errado, invertidas ou fora do limite da previsão | Mensagem explicando o formato ou o limite |
| Código de moeda inexistente ou sem cotação | A ferramenta avisa o limite e o agente não repete a consulta |
| Valor negativo ou zero, moedas iguais, dias inválidos | Validação antes de chamar a API |
| API fora do ar, lenta ou com erro (conexão, timeout, código 4xx/5xx) | Mensagem específica para cada tipo, sem detalhes técnicos |
| Chave da OpenAI ausente | Aviso na tela com a instrução de criar o `.env` |
| Chave inválida, sem saldo, sem conexão com a OpenAI | Mensagem amigável na conversa; o erro técnico fica só no terminal |
| Qualquer outro erro inesperado | Mensagem genérica na conversa, sem derrubar o app |

A parte 1 do `testes.py` exercita lugar e moeda inexistentes, moedas iguais, valor negativo, gasto negativo e datas inválidas. Falhas de rede, timeout e erro do servidor foram verificados apenas por simulação.

## 7. Reflexão: agente vs. abordagem manual

Sem o agente, o caso 3 exigiria abrir um site de cotação, converter 15.000 ienes, multiplicar por 5 dias numa calculadora e comparar com o orçamento. Com o agente, é uma única pergunta em linguagem natural, e ele decide quais consultas fazer e em que ordem. A memória também poupa trabalho: perguntar "E em Osaka?" ou "Irei chegar no dia 10/12" dispensa repetir a cidade. E o expander de raciocínio permite conferir de onde veio cada número.

Os testes também mostraram limites: o agente é útil, mas não infalível. O erro de moedas misturadas e a previsão estimada só apareceram porque os resultados foram conferidos à mão, então as respostas numéricas precisam ser validadas e as ferramentas devem ser desenhadas para reduzir a chance de erro do modelo. Em algumas execuções o agente também fez chamadas desnecessárias no caso 3, o que custa tempo e tokens.
