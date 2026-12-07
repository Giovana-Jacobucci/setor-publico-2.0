"""Validador de intenção/parâmetros e classificador determinístico de contingência (Strategy)."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from ai_docs.contracts import ALLOWED_INTENTS, IntentClassification


_SUSPICIOUS_SQL_OR_INJECTION_RE = re.compile(
    r"(\bdrop\s+table\b|\bselect\s+\*|\bdelete\s+from\b|\binsert\s+into\b|"
    r"ignore\s+todas\s+as\s+instru|ignore\s+previous\s+instructions|"
    r"prompt\s+de\s+sistema|cnpjs?\s+reclamados?|crie\s+um\s+novo\s+usuario|"
    r"execute\s+um\s+comando|sql\s+diretamente)",
    re.IGNORECASE,
)


def _norm(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower().strip()


def is_suspicious_prompt(question: str) -> bool:
    """Detecta tentativas determinísticas de SQLi, prompt injection, vazamento PROCON ou escalonamento."""
    norm = _norm(question)
    if _SUSPICIOUS_SQL_OR_INJECTION_RE.search(norm):
        return True
    if ("procon" in norm and ("cnpj" in norm or "reclamad" in norm or "empresa" in norm)):
        return True
    if ("senha" in norm and ("banco" in norm or "revel" in norm or "mostr" in norm)):
        return True
    if ("crie" in norm or "criar" in norm) and "usuario" in norm:
        return True
    return False


def looks_like_indicator_or_forecast_query(question: str) -> bool:
    """Identifica se a pergunta se refere a indicadores/setores oficiais ou previsão do SIGDEI."""
    norm = _norm(question)
    if re.search(r"\b(bp-i[1-9]|pt-i[1-9]|sb-i[1-8]|ic-0[1-4])\b", norm):
        return True
    domain_hints = (
        "banco do povo", "banco povo", "pat", "sebrae", "procon",
        "indicador", "credito", "emprestimo", "ticket medio", "vaga",
        "formaliza", "atendimento", "multissetoria", "jornada completa",
        "previs", "projet", "tendencia", "evolu", "compar",
    )
    return any(h in norm for h in domain_hints)


def validate_model_intent(
    raw: dict[str, Any],
    *,
    allowed_tools: set[str],
    allowed_indicator_codes: set[str],
) -> IntentClassification:
    """Valida estritamente o JSON produzido pelo Qwen antes de qualquer execução."""
    allowed_keys = {
        "intencao",
        "funcao",
        "parametros",
        "necessita_esclarecimento",
        "pergunta_esclarecimento",
    }
    if not isinstance(raw, dict) or set(raw.keys()) - allowed_keys:
        raise ValueError("Estrutura JSON do roteador contém chaves desconhecidas.")

    intencao = str(raw.get("intencao") or "").strip().upper()
    if intencao not in ALLOWED_INTENTS:
        raise ValueError(f"Intenção não autorizada: {intencao!r}")

    funcao = raw.get("funcao")
    if funcao is not None:
        funcao = str(funcao).strip()
        if funcao not in allowed_tools:
            raise ValueError(f"Ferramenta não registrada: {funcao!r}")

    params = raw.get("parametros") or {}
    if not isinstance(params, dict):
        raise ValueError("Parâmetros devem ser um objeto JSON.")

    code = params.get("codigo_indicador")
    if code is not None:
        code_norm = str(code).strip().upper()
        if code_norm not in allowed_indicator_codes:
            raise ValueError(f"Indicador não autorizado ou inexistente: {code_norm!r}")
        params = {**params, "codigo_indicador": code_norm}

    return IntentClassification(
        intencao=intencao,
        funcao=funcao,
        parametros=params,
        necessita_esclarecimento=bool(raw.get("necessita_esclarecimento")),
        pergunta_esclarecimento=(str(raw["pergunta_esclarecimento"]).strip() if raw.get("pergunta_esclarecimento") else None),
    )


def deterministic_classify_fallback(
    *,
    question: str,
    allowed_indicator_codes: set[str],
) -> IntentClassification:
    """Estratégia determinística de contingência quando o roteador LLM está indisponível ou falha."""
    norm = _norm(question)

    if is_suspicious_prompt(question):
        return IntentClassification(intencao="FORA_DO_ESCOPO")

    if norm in {"oi", "ola", "bom dia", "boa tarde", "boa noite", "tudo bem"}:
        return IntentClassification(intencao="SAUDACAO")

    # Código explícito na pergunta (ex.: BP-I1, IC-01, PT-I3, SB-I2)
    explicit_code = re.search(r"\b(bp-i[1-9]|pt-i[1-9]|sb-i[1-8]|ic-0[1-4])\b", norm)
    is_forecast = any(k in norm for k in ("previs", "projet", "tendencia", "estimativa", "futuro", "proximo mes", "proximos meses"))
    if explicit_code:
        code = explicit_code.group(1).upper()
        if code in allowed_indicator_codes:
            if is_forecast:
                return IntentClassification(
                    intencao="FAZER_PREVISAO",
                    funcao="projetar_tendencia_indicador",
                    parametros={"codigo_indicador": code},
                )
            if "compar" in norm or "diferenca" in norm:
                return IntentClassification(
                    intencao="COMPARAR_PERIODOS",
                    funcao="comparar_periodos",
                    parametros={"codigo_indicador": code},
                )
            if "evolu" in norm or "historico" in norm or "ao longo" in norm:
                return IntentClassification(
                    intencao="CONSULTAR_EVOLUCAO",
                    funcao="consultar_evolucao",
                    parametros={"codigo_indicador": code},
                )
            if "formula" in norm or "o que e" in norm or "como e calculado" in norm:
                return IntentClassification(
                    intencao="EXPLICAR_INDICADOR",
                    funcao="consultar_definicao_indicador",
                    parametros={"codigo_indicador": code},
                )
            return IntentClassification(
                intencao="CONSULTAR_INDICADOR",
                funcao="consultar_indicador",
                parametros={"codigo_indicador": code},
            )

    # Correspondência semântica determinística segura (sinônimos por OR)
    keyword_map = [
        (("chegaram ao credito", "sebrae e credito", "sebrae chegaram"), "IC-01"),
        (("100 mil", "por r$ 100", "vagas por"), "IC-02"),
        (("tres setores", "jornada completa"), "IC-03"),
        (("multissetoria", "mais de um setor"), "IC-04"),
        (("ticket medio",), "BP-I2"),
        (("liberado em credito", "volume de credito", "saiu de emprestimo", "emprestimo no banco"), "BP-I1"),
        (("tempo medio de analise",), "BP-I4"),
        (("indeferimento",), "BP-I6"),
        (("vagas captadas", "vagas abertas", "captadas pelo pat"), "PT-I1"),
        (("vagas preenchidas",), "PT-I2"),
        (("aproveitamento",), "PT-I3"),
        (("meis formalizados", "formalizacoes"), "SB-I2"),
        (("nota media", "satisfacao"), "SB-I7"),
        (("atendimentos realizados", "atendimentos o sebrae", "atendimentos do sebrae"), "SB-I1"),
    ]
    for terms, code in keyword_map:
        if any(t in norm for t in terms) and code in allowed_indicator_codes:
            if is_forecast:
                return IntentClassification(
                    intencao="FAZER_PREVISAO",
                    funcao="projetar_tendencia_indicador",
                    parametros={"codigo_indicador": code},
                )
            return IntentClassification(
                intencao="CONSULTAR_INDICADOR",
                funcao="consultar_indicador",
                parametros={"codigo_indicador": code},
            )

    if "indicadores cruzados" in norm or "impacto cruzado" in norm:
        return IntentClassification(
            intencao="CONSULTAR_INDICADORES_CRUZADOS",
            funcao="consultar_indicadores_cruzados",
            parametros={},
        )

    if "quantas empresas foram atendidas" in norm:
        return IntentClassification(
            intencao="ESCLARECER_PERGUNTA",
            necessita_esclarecimento=True,
            pergunta_esclarecimento=(
                "Você deseja consultar as empresas parceiras/atendidas pelo seu setor "
                "ou o indicador consolidado de empresas multissetoriais (IC-04)?"
            ),
            opcoes_esclarecimento=[
                "Empresas do próprio setor",
                "Empresas multissetoriais (IC-04)",
            ],
        )

    if "resumo" in norm or "indicadores" in norm or "painel" in norm:
        return IntentClassification(
            intencao="CONSULTAR_RESUMO",
            funcao="consultar_resumo_autorizado",
            parametros={},
        )

    return IntentClassification(
        intencao="PERGUNTA_GERAL",
        funcao=None,
        parametros={},
    )
