# Documentação da API

## Como executar

Dentro da pasta do projeto:

```powershell
.venv\Scripts\python -m uvicorn app.api.main:app --reload
```

A documentação interativa (Swagger), com exemplos preenchidos, fica em <http://127.0.0.1:8000/docs>. Os comandos abaixo são para outro terminal PowerShell, com o servidor rodando.

## Endpoints

| Método | Rota | Função | Usa LLM |
|---|---|---|---|
| POST | `/match_summary` | Resumo da partida | Sim |
| POST | `/narrative` | Narração formal, humorística ou técnica | Sim |
| POST | `/player_profile` | Perfil de um jogador | Opcional |
| POST | `/compare_players` | Comparação entre dois jogadores | Não |
| GET | `/match_events` | Eventos principais, com filtros | Não |
| GET | `/match_players` | Jogadores relacionados | Não |
| POST | `/agent` | Pergunta ao agente ReAct | Sim |

`jogador` aceita apelido, nome completo, parte do nome (com ou sem acento) ou o ID. `periodo` vai de 1 a 4 (3 e 4 são a prorrogação) e pode ser omitido.

## Exemplos

### Resumo da partida

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/match_summary -Method Post -ContentType "application/json" -Body '{"match_id": 3869685}'
```

Resposta (o texto varia a cada chamada):

```json
{
  "match_id": 3869685,
  "placar": {
    "times": ["Argentina", "France"],
    "gols": {"Argentina": 3, "France": 3},
    "penaltis": {"Argentina": 4, "France": 2}
  },
  "resumo": "O duelo terminou em 3 a 3, com a Argentina levando a vitória na disputa de pênaltis por 4 a 2. Lionel Messi abriu o placar de pênalti aos 23 minutos..."
}
```

### Narração

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/narrative -Method Post -ContentType "application/json" -Body '{"match_id": 3869685, "estilo": "tecnico"}'
```

Resposta: `match_id`, `estilo` e `narracao` (texto em Markdown).

### Perfil de jogador

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/player_profile -Method Post -ContentType "application/json" -Body '{"match_id": 3869685, "jogador": "Messi"}'
```

```json
{
  "jogador_id": 5503,
  "nome": "Lionel Messi",
  "nome_completo": "Lionel Andrés Messi Cuccittini",
  "time": "Argentina",
  "camisa": 10,
  "titular": true,
  "entrou_em_campo": true,
  "periodo": null,
  "estatisticas": {
    "minutos": 141, "gols": 2, "assistencias": 0,
    "finalizacoes": 5, "finalizacoes_no_alvo": 4, "xg": 1.46,
    "passes": 60, "passes_certos": 49, "precisao_passes": 81.7,
    "passes_para_finalizacao": 2, "desarmes": 2, "desarmes_certos": 1,
    "interceptacoes": 0, "dribles": 3, "dribles_certos": 0,
    "faltas_cometidas": 2, "faltas_sofridas": 2,
    "cartoes_amarelos": 0, "cartoes_vermelhos": 0
  }
}
```

Para receber também a análise em texto, envie `incluir_analise`. Só nesse caso o LLM é chamado, e a resposta preenche o campo `analise` (nos demais, ele vem nulo).

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/player_profile -Method Post -ContentType "application/json" -Body '{"match_id": 3869685, "jogador": "Messi", "incluir_analise": true}'
```

### Comparação

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/compare_players -Method Post -ContentType "application/json" -Body '{"match_id": 3869685, "jogador_a": "Messi", "jogador_b": "Mbappe"}'
```

Resposta: os dois perfis e, para cada métrica, quem foi melhor. Trecho de `comparacao`:

```json
[
  {"metrica": "gols", "valor_a": 2, "valor_b": 3, "melhor": "Kylian Mbappé"},
  {"metrica": "passes", "valor_a": 60, "valor_b": 27, "melhor": "Lionel Messi"}
]
```

### Eventos com filtros

Filtros opcionais: `tipo` (pode ser repetido), `time` (nome em inglês, como nos dados), `periodo` (1 a 5) e `jogador`.

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/match_events?match_id=3869685&tipo=gol&time=France"
```

Tipos: `gol`, `gol_contra`, `penalti_perdido`, `cartao_amarelo`, `cartao_vermelho`, `substituicao`.

### Agente

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/agent -Method Post -ContentType "application/json" -Body '{"match_id": 3869685, "pergunta": "Quem deu mais passes na partida?"}'
```

```json
{
  "match_id": 3869685,
  "conversa_id": "…",
  "resposta": "Enzo Fernandez (Argentina) foi o jogador que mais deu passes, com 94 passes.",
  "passos": [
    {
      "pensamento": "Preciso identificar o jogador que deu mais passes.",
      "ferramenta": "ranking_jogadores",
      "argumentos": {"metrica": "passes", "quantidade": 1},
      "observacao": "{...}"
    }
  ]
}
```

Para uma pergunta de continuação, envie o mesmo `conversa_id`. Use apenas letras, números, `-` e `_`.

## Validação e erros

As entradas e saídas são validadas com Pydantic ([entradas](../app/api/models/entradas.py) e [saídas](../app/api/models/saidas.py)). Campos desconhecidos no corpo são recusados.

| Status | Quando |
|---|---|
| 404 | Partida ou jogador não encontrado |
| 409 | O nome serve para mais de um jogador (a resposta traz `candidatos`) |
| 422 | Entrada inválida, como estilo inexistente ou o mesmo jogador na comparação |
| 429 | Limite de uso do modelo |
| 502 | O modelo devolveu resposta vazia ou incompleta |
| 503 | Chave ausente ou recusada, ou serviço indisponível |

Exemplo de nome ambíguo:

```json
{
  "detail": "'Martinez' corresponde a mais de um jogador: Emiliano Martínez, Lautaro Martínez, Lisandro Martínez.",
  "candidatos": ["Emiliano Martínez", "Lautaro Martínez", "Lisandro Martínez"]
}
```

## Organização

| Parte | Função |
|---|---|
| `app/api/main.py` | Cria a aplicação |
| `app/api/routers/` | Rotas e documentação |
| `app/api/services/` | Liga as rotas ao núcleo |
| `app/api/models/` | Modelos Pydantic |
| `app/api/erros.py` | Exceções convertidas em status HTTP |
