"""Contratos tipados e máquina de estados do Assistente GAFIA."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


ALLOWED_INTENTS = frozenset(
    {
        "CONSULTAR_INDICADOR",
        "CONSULTAR_INDICADORES_SETORIAIS",
        "CONSULTAR_INDICADORES_CRUZADOS",
        "COMPARAR_PERIODOS",
        "CONSULTAR_EVOLUCAO",
        "EXPLICAR_INDICADOR",
        "CONSULTAR_RESUMO",
        "FAZER_PREVISAO",
        "PERGUNTA_GERAL",
        "ESCLARECER_PERGUNTA",
        "FORA_DO_ESCOPO",
        "SAUDACAO",
    }
)


class AssistantState:
    RECEBIDA = "RECEBIDA"
    VALIDANDO_USUARIO = "VALIDANDO_USUARIO"
    CLASSIFICANDO_INTENCAO = "CLASSIFICANDO_INTENCAO"
    VALIDANDO_PARAMETROS = "VALIDANDO_PARAMETROS"
    AGUARDANDO_ESCLARECIMENTO = "AGUARDANDO_ESCLARECIMENTO"
    EXECUTANDO_FERRAMENTA = "EXECUTANDO_FERRAMENTA"
    PREPARANDO_CONTEXTO = "PREPARANDO_CONTEXTO"
    GERANDO_RESPOSTA = "GERANDO_RESPOSTA"
    VALIDANDO_RESPOSTA = "VALIDANDO_RESPOSTA"
    REGISTRANDO_AUDITORIA = "REGISTRANDO_AUDITORIA"
    CONCLUIDA = "CONCLUIDA"
    SEM_DADOS = "SEM_DADOS"
    FORA_DO_ESCOPO = "FORA_DO_ESCOPO"
    BLOQUEADA = "BLOQUEADA"
    ERRO = "ERRO"
    TIMEOUT = "TIMEOUT"
    CONTINGENCIA = "CONTINGENCIA"


@dataclass(frozen=True)
class IntentClassification:
    intencao: str
    funcao: str | None = None
    parametros: dict[str, Any] = field(default_factory=dict)
    necessita_esclarecimento: bool = False
    pergunta_esclarecimento: str | None = None
    opcoes_esclarecimento: list[str] = field(default_factory=list)
    raw_model_output: str = ""
    prompt_tokens: int | None = None
    eval_tokens: int | None = None


@dataclass(frozen=True)
class GeneratedResponse:
    texto: str
    modo_resposta: str  # "IA" ou "DETERMINISTICO"
    prompt_tokens: int | None = None
    eval_tokens: int | None = None
