"""Configuração lida do arquivo .env ou das variáveis de ambiente."""

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[2]

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MODELO_PADRAO = "openai/gpt-oss-120b"


def chave_groq() -> str:
    load_dotenv(RAIZ / ".env")
    return os.getenv("GROQ_API_KEY", "").strip()


def modelo_groq() -> str:
    load_dotenv(RAIZ / ".env")
    return os.getenv("GROQ_MODEL", "").strip() or MODELO_PADRAO
