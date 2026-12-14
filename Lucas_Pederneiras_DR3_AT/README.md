# ⚽ Análise de partidas de futebol

AT de Desenvolvimento de Data-Driven Apps com Python.

## 1. Descrição e objetivo

Aplicação que transforma os eventos de uma partida de futebol em informação fácil de consumir, a partir dos [dados abertos da StatsBomb](https://github.com/statsbomb/open-data).

**Funcionalidades:**

- **Escolha da partida:** por ID ou pelas listas de competição, temporada e jogo.
- **Perfil de jogador:** passes, finalizações, desarmes, minutos jogados e outras estatísticas, com uma análise da atuação escrita pelo LLM.
- **Sumarização:** os eventos principais viram um texto descritivo.
- **Narração personalizada:** estilos formal, humorístico e técnico.
- **Comparação** entre dois jogadores e **filtros** de eventos.
- **Números dos times** e **ranking de jogadores** por estatística.
- **Agente ReAct** que responde perguntas em linguagem natural.

O projeto tem duas versões **independentes**, com as mesmas funcionalidades e o mesmo núcleo de código:

| Versão | Para quê |
|---|---|
| API (FastAPI + LLM) | Consumir os recursos por HTTP, com entradas e saídas validadas |
| Interface (Streamlit + LangChain) | Explorar os dados visualmente e conversar com o agente |

```mermaid
flowchart LR
    API[API FastAPI] --> N
    UI[Interface Streamlit] --> N
    subgraph N[Núcleo]
        AG[Agente ReAct] --> CORE[Dados e estatísticas]
        LLM[Resumo e narração] --> CORE
    end
    CORE --> SB[(StatsBomb)]
    AG --> GROQ[LLM na Groq]
    LLM --> GROQ
```

**Tecnologias:** Python 3.13, statsbombpy, pandas, FastAPI, Pydantic, LangChain, LangGraph, Streamlit, Plotly e o modelo `openai/gpt-oss-120b` pela API da Groq.

## 2. Como configurar

É preciso ter Python 3.13, a versão testada, e o Git. No PowerShell, clone o repositório:

```powershell
git clone https://github.com/Lchrys/Desenvolvimento_de_Data-Driven_Apps_com_Python.git
```

Entre na pasta do projeto. **Todos os comandos deste README são executados dentro dela:**

```powershell
cd Desenvolvimento_de_Data-Driven_Apps_com_Python\Lucas_Pederneiras_DR3_AT
```

Crie o ambiente virtual e instale as dependências:

```powershell
py -3.13 -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

Para o resumo, a narração, a análise do jogador e o agente, crie o arquivo `.env`:

```powershell
Copy-Item .env.example .env
```

Depois, preencha `GROQ_API_KEY` com uma chave criada no [console da Groq](https://console.groq.com/keys). O `.env` não vai para o Git. Eventos, perfis e comparações funcionam sem chave.

## 3. Como executar

Interface (em geral abre em <http://localhost:8501>):

```powershell
.venv\Scripts\python -m streamlit run app/ui/streamlit_app.py
```

API (documentação interativa em <http://127.0.0.1:8000/docs>):

```powershell
.venv\Scripts\python -m uvicorn app.api.main:app --reload
```

### Como achar o ID de uma partida

Na interface, escolha **competição, temporada e partida** na barra lateral: o ID é preenchido sozinho, e o botão **Carregar partida** abre o jogo.

Os exemplos usam a **3869685** (Argentina x França, final de 2022). Para listar os jogos daquela Copa pelo terminal:

```powershell
.venv\Scripts\python -c "from statsbombpy import sb; print(sb.matches(competition_id=43, season_id=106)[['match_id','home_team','away_team']].to_string(index=False))"
```

Outras competições e temporadas aparecem em `sb.competitions()`.

## 4. Interface

Na barra lateral, a partida é escolhida pelas listas **competição, temporada e partida** ou digitando o ID; o botão **Carregar partida** abre o jogo. O menu no canto superior direito permite alternar entre os temas claro, escuro e o do sistema.

| Aba | Conteúdo |
|---|---|
| Visão geral | Lances principais e gráficos comparando os times |
| Eventos | Filtros por tipo, time, período e jogador |
| Jogadores | Perfil com análise, ranking em gráfico e tabela ordenável |
| Comparação | Dois jogadores lado a lado, em gráficos e tabela |
| Resumo e narração | Textos gerados pelo LLM nos três estilos |
| Agente | Chat com o agente ReAct, mostrando o raciocínio |

Nas tabelas de eventos e no filtro por tipo, cada lance tem um emoji. É uma escolha de apresentação, para reconhecer o lance de relance; o nome aparece ao lado, e a API e o agente não os usam.

| Emoji | Lance |
|---|---|
| ⚽ | Gol e gol contra |
| ❌ | Pênalti perdido |
| 🟨 | Cartão amarelo |
| 🟥 | Cartão vermelho |
| 🔁 | Substituição |

<p align="center"><img src="docs/prints/visao_geral.jpg" alt="Visão geral da partida" width="700"></p>
<p align="center"><img src="docs/prints/numeros_dos_times.jpg" alt="Gráficos comparando os times" width="700"></p>
<p align="center"><img src="docs/prints/eventos.jpg" alt="Filtro de eventos mostrando apenas os gols" width="700"></p>
<p align="center"><img src="docs/prints/jogadores.jpg" alt="Perfil e ranking de jogadores" width="700"></p>
<p align="center"><img src="docs/prints/comparacao.jpg" alt="Comparação entre dois jogadores" width="700"></p>
<p align="center"><img src="docs/prints/narracao.jpg" alt="Narração no estilo formal" width="700"></p>
<p align="center"><img src="docs/prints/agente.jpg" alt="Agente com o raciocínio aberto" width="700"></p>

## 5. API

| Método | Rota | Função |
|---|---|---|
| POST | `/match_summary` | Resumo da partida |
| POST | `/player_profile` | Perfil de um jogador, com análise opcional |
| POST | `/narrative` | Narração no estilo escolhido |
| POST | `/compare_players` | Comparação entre dois jogadores |
| GET | `/match_events` | Eventos principais, com filtros |
| GET | `/match_players` | Jogadores relacionados |
| GET | `/team_stats` | Números dos dois times |
| GET | `/player_ranking` | Ranking de jogadores em uma estatística |
| POST | `/agent` | Pergunta ao agente ReAct |

Exemplos de chamadas, respostas e códigos de erro estão em [docs/api.md](docs/api.md).

<p align="center"><img src="docs/prints/api_swagger.jpg" alt="Documentação Swagger da API" width="700"></p>

## 6. Exemplos de entrada e saída

Perfil, resumo, narração e agente também rodam pela linha de comando. Os textos do LLM variam a cada execução.

### Perfil de jogador

```powershell
.venv\Scripts\python -m app.core.jogadores 3869685 Messi
```

Trecho da saída:

```json
{
  "nome": "Lionel Messi",
  "time": "Argentina",
  "titular": true,
  "estatisticas": {
    "minutos": 141,
    "gols": 2,
    "finalizacoes": 5,
    "passes": 60,
    "desarmes": 2
  }
}
```

O nome aceita apelido, nome completo ou parte dele, com ou sem acento. Se servir para mais de um jogador, a resposta lista as opções:

```text
'Martinez' corresponde a mais de um jogador: Emiliano Martínez, Lautaro Martínez, Lisandro Martínez.
```

Na interface, o botão "Gerar análise do jogador" acrescenta um texto sobre a atuação; na API, use `"incluir_analise": true`. Trecho gerado para o mesmo jogador:

> Foi decisivo no ataque, marcando dois gols – um de pênalti aos 23 minutos e outro na prorrogação aos 108 minutos – superando a expectativa de gols (xG 1,46). Tentou cinco finalizações, quatro delas a gol, mostrando boa precisão diante do arco.

### Comparação de jogadores

Entrada, com a API no ar:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/compare_players -Method Post -ContentType "application/json" -Body '{"match_id": 3869685, "jogador_a": "Messi", "jogador_b": "Mbappe"}'
```

Saída (trecho):

```json
{
  "comparacao": [
    {"metrica": "gols", "valor_a": 2, "valor_b": 3, "melhor": "Kylian Mbappé"},
    {"metrica": "passes", "valor_a": 60, "valor_b": 27, "melhor": "Lionel Messi"}
  ]
}
```

### Sumarização

```powershell
.venv\Scripts\python -m app.llm.textos 3869685
```

> O confronto terminou em 3 a 3, com a Argentina levando a vitória na disputa de pênaltis por 4 a 2. Lionel Messi abriu o placar de pênalti aos 23 minutos. Aos 36, Ángel Di María ampliou a vantagem para a Argentina, com assistência de Alexis MacAllister. Kylian Mbappé reduziu a diferença de pênalti aos 80 minutos e, um minuto depois, empatou em jogada de bola em jogo, com assistência de Marcus Thuram. Na prorrogação, Messi voltou a marcar aos 108 minutos, passando a Argentina à frente. Mbappé completou o placar de 3 a 3 aos 118 minutos, cobrando pênalti. O duelo teve cinco cartões amarelos para a Argentina e três para a França.

### Narração

O último argumento escolhe o estilo: `formal`, `humoristico` ou `tecnico`.

```powershell
.venv\Scripts\python -m app.llm.textos 3869685 formal
```

> Na partida entre Argentina e França, o confronto terminou empatado em 3 a 3, com a Argentina triunfando na disputa de pênaltis por 4 a 2. O primeiro gol surgiu aos 23 minutos do primeiro tempo, quando Lionel Messi converteu uma cobrança de pênalti, abrindo o placar para a Argentina (1 x 0). Ainda no primeiro tempo, aos 36 minutos, Ángel Di María ampliou a vantagem ao marcar em jogo, com assistência de Alexis MacAllister, levando o placar a 2 x 0. No segundo tempo, Kylian Mbappé reduziu a diferença aos 80 minutos, ao transformar uma cobrança de pênalti, resultando em 2 x 1. Um minuto depois, aos 81, o próprio Mbappé empatou a partida ao marcar em jogo, com assistência de Marcus Thuram, fazendo 2 x 2. Na prorrogação, aos 108 minutos, Lionel Messi voltou a balançar as redes, marcando em jogo e colocando a Argentina à frente (3 x 2). Por fim, aos 118 minutos, Kylian Mbappé novamente converteu uma cobrança de pênalti, igualando o placar em 3 x 3. O duelo contou com cinco cartões amarelos para a Argentina e três para a França, sem expulsões. Assim, apesar do empate no tempo regulamentar e na prorrogação, a Argentina assegurou a vitória na sequência de pênaltis.

```powershell
.venv\Scripts\python -m app.llm.textos 3869685 tecnico
```

Trecho da análise técnica, que termina com uma ficha de números, cartões e substituições:

> **Lances decisivos**
>
> 1. Aos 23 minutos do 1º tempo, Lionel Messi converteu uma cobrança de pênalti para a Argentina, abrindo o placar (Argentina 1 x 0 França).
> 2. Aos 36 minutos do 1º tempo, Ángel Di María ampliou a vantagem com bola em jogo; a assistência veio de Alexis MacAllister, resultando em 2 a 0 (Argentina 2 x 0 França).
> 3. Aos 80 minutos do 2º tempo, Kylian Mbappé diminuiu a desvantagem ao marcar de pênalti (Argentina 2 x 1 França).

```powershell
.venv\Scripts\python -m app.llm.textos 3869685 humoristico
```

Trecho no estilo humorístico:

> Que partida, hein! O placar terminou 3 a 3, mas a Argentina levou a melhor nos pênaltis, vencendo por 4 a 2. Começou o show aos 23 minutos, quando Messi converteu a cobrança de pênalti e abriu o placar para a Albiceleste.

### Agente

```powershell
.venv\Scripts\python -m app.agent.agente 3869685 "Qual jogador teve mais finalizações no primeiro tempo?"
```

Saída resumida:

```text
Pensamento: Preciso saber qual jogador fez mais finalizações no primeiro tempo.
Ação: ranking_jogadores({'metrica': 'finalizacoes', 'periodo': 1})
Observação: {"lideres":[{"nome":"Ángel Di María","valor":2},{"nome":"Alexis MacAllister","valor":2}], ...}

Resposta: No primeiro tempo, os jogadores com mais finalizações foram Ángel Di María e Alexis MacAllister, ambos com 2 finalizações cada.
```

## 7. Uso do LLM

**Engenharia de prompt** ([app/llm/prompts.py](app/llm/prompts.py)):

- Papel definido (jornalista no resumo, narrador na narração).
- Fatos enviados como JSON compacto, não os eventos brutos.
- Conclusões calculadas em código (efeito de cada gol no placar, vencedor, quem teve mais em cada estatística), para o modelo apenas redigir.
- Regras contra invenção, limite de tamanho e formato de saída.
- Um exemplo de entrada e saída (*few-shot*) no resumo.
- Instruções e temperatura próprias para cada estilo.

Listas longas (cartões e substituições) não passam pelo modelo, que errava ao copiá-las: na narração técnica, elas são anexadas em uma ficha gerada em código.

**Tratamento de erros** ([app/llm/cliente.py](app/llm/cliente.py)): chave ausente ou recusada, modelo inexistente, limite de uso, tempo esgotado, falha de conexão e resposta vazia ou cortada geram mensagens claras.

**Limitação:** o texto é gerado por IA e pode conter imprecisões, principalmente no estilo humorístico. Os números exatos são os do perfil e da ficha.

## 8. Agente ReAct

O agente ([app/agent](app/agent)) trabalha em ciclos de **Pensamento** (campo `raciocinio` de cada ferramenta), **Ação** (chamada da ferramenta) e **Observação** (resultado), até ter dados suficientes para responder.

| Ferramenta | Serve para |
|---|---|
| `resumo_partida` | Placar, vencedor, gols, expulsões e cartões |
| `consultar_eventos` | Gols, pênaltis perdidos, cartões e substituições, com filtros |
| `disputa_de_penaltis` | Cobranças da disputa, convertidas ou não |
| `ranking_jogadores` | "Quem fez mais" em qualquer métrica, por período e time |
| `estatisticas_times` | Totais das duas equipes |
| `perfil_jogador` | Estatísticas de um jogador |
| `comparar_jogadores` | Comparação entre dois jogadores |

- **Contas em código:** o modelo não conta eventos; ele escolhe a ferramenta e redige.
- **Memória:** as últimas 3 perguntas da conversa, o que permite continuações como "e no segundo tempo?". Ela se perde ao encerrar o programa.
- **Robustez:** erros das ferramentas voltam como Observação para o agente corrigir; chamadas inválidas ou respostas vazias do modelo são repetidas até 3 vezes; há limite de passos.

**Limitação:** a escolha das ferramentas e a redação são do modelo e podem falhar. A trilha de passos permite conferir de onde veio cada número. No plano gratuito da Groq, perguntas seguidas podem demorar mais por causa do limite de uso.

## 9. Como os números são calculados

- **Disputa de pênaltis:** fica fora do placar e das estatísticas; apenas os cartões dados nela são contados.
- **Minutos jogados:** tempo em campo com acréscimos, por isso quem jogou a final inteira aparece com 141 minutos, e não 120.
- **Minuto do evento:** o da transmissão (um lance em 22:24 é o minuto 23).
- **Desarmes:** duelos do tipo *Tackle*; `desarmes_certos` são os vencidos.
- **Passe certo:** passe sem resultado negativo registrado.

## 10. Estrutura

| Pasta | Conteúdo |
|---|---|
| `app/core` | Acesso aos dados e regras de negócio |
| `app/llm` | Prompts, sumarização e narração |
| `app/agent` | Agente ReAct e ferramentas |
| `app/api` | API FastAPI (rotas, serviços e modelos) |
| `app/ui` | Interface Streamlit |
| `docs` | Documentação da API e prints |

O placar calculado foi comparado com o oficial em 60 partidas de várias competições, sem divergências.
