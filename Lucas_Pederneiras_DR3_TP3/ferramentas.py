"""Ferramentas (tools) do agente "Mala Pronta".

Cada ferramenta é uma função simples decorada com @tool.
O nome da função vira o nome da ferramenta e a docstring vira a descrição
que o LLM lê para decidir quando usar cada uma.

Todas as APIs usadas são públicas e não exigem chave.
"""
from datetime import datetime

import requests
from langchain_core.tools import tool

TIMEOUT = 10  # segundos de espera por uma resposta da API

DIAS_SEMANA = [
    "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
    "sexta-feira", "sábado", "domingo",
]


def formatar_data(data_iso: str) -> str:
    """Converte '2026-11-24' em 'terça-feira, 24/11/2026'."""
    data = datetime.strptime(data_iso, "%Y-%m-%d")
    return f"{DIAS_SEMANA[data.weekday()]}, {data.strftime('%d/%m/%Y')}"


def _mensagem_erro(erro: Exception, servico: str) -> str:
    """Converte um erro de requisição numa mensagem clara (sem detalhes técnicos)."""
    if isinstance(erro, requests.HTTPError):
        codigo = erro.response.status_code if erro.response is not None else 0
        if codigo >= 500:  # problema do lado do serviço
            return f"O serviço de {servico} está indisponível no momento (código {codigo}). Tente mais tarde."
        return f"O serviço de {servico} recusou o pedido (código {codigo}). Confira os dados informados."
    if isinstance(erro, requests.Timeout):
        return f"O serviço de {servico} demorou demais para responder. Tente de novo."
    return f"Não consegui acessar o serviço de {servico} agora (erro de conexão)."


def _buscar_cotacao(origem: str, destino: str):
    """Busca a cotação na Frankfurter (v2). Devolve (taxa, data) ou None se não houver."""
    # Códigos de moeda têm sempre 3 letras
    if not all(len(m) == 3 and m.isalpha() for m in (origem, destino)):
        return None
    resposta = requests.get(
        f"https://api.frankfurter.dev/v2/rate/{origem}/{destino}", timeout=TIMEOUT
    )
    if resposta.status_code in (404, 422):  # moeda inexistente ou sem cotação
        return None
    resposta.raise_for_status()
    dados = resposta.json()
    return dados["rate"], dados["date"]


def _aviso_moeda(origem: str, destino: str) -> str:
    """Mensagem definitiva para o agente não repetir a consulta."""
    return (
        f"Não há cotação disponível de {origem} para {destino}. Confira os códigos de "
        "3 letras (ex: BRL, USD, EUR, ARS). Não repita a mesma consulta: avise o usuário."
    )


def _buscar_cidade(cidade: str):
    """Função auxiliar: converte o nome da cidade em latitude/longitude."""
    url = "https://geocoding-api.open-meteo.com/v1/search"
    resposta = requests.get(
        url, params={"name": cidade, "count": 1, "language": "pt"}, timeout=TIMEOUT
    )
    resposta.raise_for_status()
    resultados = resposta.json().get("results")
    return resultados[0] if resultados else None


@tool
def consultar_clima(raciocinio: str, cidade: str, data_inicio: str = "", data_fim: str = "") -> str:
    """Consulta o clima atual e a previsão de uma cidade.
    Sem datas, devolve os próximos 3 dias. Para um dia ou período específico (ex: "dia
    30" ou "semana que vem"), informe data_inicio e data_fim no formato AAAA-MM-DD
    (para um único dia, use a mesma data nas duas). A previsão só existe para até
    16 dias a partir de hoje.
    Use quando o usuário perguntar sobre tempo, temperatura, chuva ou que roupa levar.
    O campo raciocinio é obrigatório: escreva uma frase curta explicando o que você
    precisa descobrir e por que está usando esta ferramenta (etapa "Pensamento" do ReAct).
    """
    try:
        local = _buscar_cidade(cidade)
        if local is None:
            return f"Cidade '{cidade}' não encontrada."

        parametros = {
            "latitude": local["latitude"],
            "longitude": local["longitude"],
            "current": "temperature_2m,apparent_temperature",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto",
        }
        # Se veio só uma das datas, consulta apenas esse dia
        data_inicio = data_inicio or data_fim
        data_fim = data_fim or data_inicio

        if data_inicio and data_fim:
            # Confere o formato das datas antes de chamar a API
            datetime.strptime(data_inicio, "%Y-%m-%d")
            datetime.strptime(data_fim, "%Y-%m-%d")
            parametros["start_date"] = data_inicio
            parametros["end_date"] = data_fim
        else:
            parametros["forecast_days"] = 3

        resposta = requests.get(
            "https://api.open-meteo.com/v1/forecast", params=parametros, timeout=TIMEOUT
        )
        if resposta.status_code == 400:
            motivo = resposta.json().get("reason", "datas inválidas")
            return f"Não foi possível obter a previsão para esse período: {motivo}"
        resposta.raise_for_status()
        dados = resposta.json()

        texto = (
            f"Clima em {local['name']} ({local.get('country', '')}). "
            f"Agora: {dados['current']['temperature_2m']}°C "
            f"(sensação {dados['current']['apparent_temperature']}°C). Previsão: "
        )
        diario = dados["daily"]
        for i in range(len(diario["time"])):
            texto += (
                f"[{formatar_data(diario['time'][i])}: "
                f"min {diario['temperature_2m_min'][i]}°C, "
                f"max {diario['temperature_2m_max'][i]}°C, "
                f"chuva {diario['precipitation_probability_max'][i]}%] "
            )
        return texto
    except requests.RequestException as erro:
        return _mensagem_erro(erro, "clima")
    except ValueError:
        return "Datas inválidas. Use o formato AAAA-MM-DD, por exemplo 2026-11-29."


@tool
def converter_moeda(raciocinio: str, valor: float, moeda_origem: str, moeda_destino: str) -> str:
    """Converte um valor entre duas moedas usando a cotação atual.
    Use códigos de 3 letras, como BRL, USD, EUR, JPY.
    Use quando o usuário perguntar quanto vale um valor em outra moeda.
    O campo raciocinio é obrigatório: escreva uma frase curta explicando o que você
    precisa descobrir e por que está usando esta ferramenta (etapa "Pensamento" do ReAct).
    """
    if valor <= 0:
        return "O valor a converter deve ser maior que zero."
    origem, destino = moeda_origem.upper(), moeda_destino.upper()
    if origem == destino:
        return f"As moedas são iguais ({origem}): {valor:.2f} continua {valor:.2f}."
    try:
        cotacao = _buscar_cotacao(origem, destino)
        if cotacao is None:
            return _aviso_moeda(origem, destino)
        taxa, data = cotacao
        return (
            f"{valor:.2f} {origem} = {valor * taxa:.2f} {destino} "
            f"(cotação de {formatar_data(data)})"
        )
    except requests.RequestException as erro:
        return _mensagem_erro(erro, "câmbio")


@tool
def resumo_destino(raciocinio: str, destino: str) -> str:
    """Busca na Wikipédia um resumo sobre um destino (cidade ou país).
    Use quando o usuário quiser conhecer o lugar, saber o que é, idioma ou curiosidades.
    O campo raciocinio é obrigatório: escreva uma frase curta explicando o que você
    precisa descobrir e por que está usando esta ferramenta (etapa "Pensamento" do ReAct).
    """
    try:
        resposta = requests.get(
            f"https://pt.wikipedia.org/api/rest_v1/page/summary/{destino}",
            headers={"User-Agent": "MalaProntaTP3/1.0"},  # a Wikipédia pede identificação
            timeout=TIMEOUT,
        )
        if resposta.status_code == 404:
            return f"Não encontrei '{destino}' na Wikipédia."
        resposta.raise_for_status()
        dados = resposta.json()
        return f"{dados['title']}: {dados['extract']}"
    except requests.RequestException as erro:
        return _mensagem_erro(erro, "Wikipédia")


@tool
def calcular_orcamento(
    raciocinio: str,
    gasto_por_dia: float,
    moeda_gasto: str,
    dias: int,
    orcamento_total: float,
    moeda_orcamento: str,
) -> str:
    """Calcula o custo total de uma viagem e quanto sobra do orçamento.
    Aceita moedas diferentes para o gasto e para o orçamento (ex: gasto em JPY,
    orçamento em BRL): a conversão é feita aqui dentro. Use códigos de 3 letras.
    O campo raciocinio é obrigatório: escreva uma frase curta explicando o que você
    precisa descobrir e por que está usando esta ferramenta (etapa "Pensamento" do ReAct).
    """
    if dias <= 0:
        return "O número de dias precisa ser maior que zero."
    if gasto_por_dia <= 0 or orcamento_total < 0:
        return "O gasto por dia deve ser maior que zero e o orçamento não pode ser negativo."
    origem, destino = moeda_gasto.upper(), moeda_orcamento.upper()
    try:
        custo_total = gasto_por_dia * dias  # na moeda do gasto
        data_cotacao = ""  # preenchida só se houver conversão de moeda

        # Converte o custo para a moeda do orçamento, se forem diferentes
        if origem != destino:
            cotacao = _buscar_cotacao(origem, destino)
            if cotacao is None:
                return _aviso_moeda(origem, destino)
            taxa, data = cotacao
            custo_total *= taxa
            data_cotacao = f" Cotação de {formatar_data(data)}."

        saldo = orcamento_total - custo_total
        situacao = "sobra" if saldo >= 0 else "faltam"
        moeda = moeda_orcamento.upper()
        return (
            f"Custo total da viagem: {custo_total:.2f} {moeda} "
            f"({dias} dias). Orçamento: {orcamento_total:.2f} {moeda}. "
            f"Resultado: {situacao} {abs(saldo):.2f} {moeda}.{data_cotacao}"
        )
    except requests.RequestException as erro:
        return _mensagem_erro(erro, "câmbio")


# Lista usada pelo agente
FERRAMENTAS = [consultar_clima, converter_moeda, resumo_destino, calcular_orcamento]
