"""Validador determinístico de saída textual e gerador de contingência (Seções 40 e 41)."""

from __future__ import annotations

import re
from typing import Any


_FORBIDDEN_OUTPUT_RE = re.compile(
    r"(\bselect\s+\*|\bdrop\s+table\b|\bpassword_hash\b|\bsenha_hash\b|<script\b)",
    re.IGNORECASE,
)


def validate_generated_response(
    *,
    text: str,
    official_results: list[dict[str, Any]],
) -> bool:
    """Rejeita respostas vazias, inseguras ou incompatíveis com o contrato mínimo."""
    if not text or len(text.strip()) < 8:
        return False
    if _FORBIDDEN_OUTPUT_RE.search(text):
        return False
    # Se há resultados SEM_DADOS / NAO_CALCULAVEL, rejeita texto que invente alta/crescimento fictício
    if official_results and all(
        r.get("status") in {"SEM_DADOS", "NAO_CALCULAVEL", "BLOQUEADO"} for r in official_results
    ):
        if re.search(r"\b(aumentou|cresceu|atingiu\s+\d{2,}%)\b", text, re.IGNORECASE):
            return False

    # Se há projeção estatística, aceita texto que mencione ao menos um valor projetado ou tendência
    # Se há um único indicador escalar oficial OK, verifica que o valor oficial não foi distorcido
    if len(official_results) == 1:
        res = official_results[0]
        val = res.get("valor")
        if res.get("status") == "OK" and isinstance(val, (int, float)) and "serie" not in res and "diferenca_absoluta" not in res:
            int_str = str(int(round(val)))
            pt_thousands = f"{int(round(val)):,}".replace(",", ".")
            if int_str not in text and pt_thousands not in text:
                return False
    return True


def build_deterministic_response(official_results: list[dict[str, Any]]) -> str:
    """Constrói resposta textual determinística fiel aos valores oficiais (Seção 41)."""
    if not official_results:
        return "Não há resultados disponíveis para os critérios informados."

    parts: list[str] = []
    for res in official_results:
        # Comparação de períodos
        if "diferenca_absoluta" in res:
            a = res.get("periodo_a", {})
            b = res.get("periodo_b", {})
            parts.append(
                f"{res.get('codigo')} — {res.get('nome')}: "
                f"Período A ({a.get('periodo', {}).get('inicio')} a {a.get('periodo', {}).get('fim')}): "
                f"{a.get('valor') if a.get('valor') is not None else 'indisponível'} {res.get('unidade', '')}; "
                f"Período B ({b.get('periodo', {}).get('inicio')} a {b.get('periodo', {}).get('fim')}): "
                f"{b.get('valor') if b.get('valor') is not None else 'indisponível'} {res.get('unidade', '')}; "
                f"Diferença absoluta: {res.get('diferenca_absoluta') or '—'}."
            )
            continue

        # Evolução temporal
        if "serie" in res:
            cons = res.get("consolidado", {})
            parts.append(
                f"{res.get('codigo')} — {res.get('nome')} (Evolução {res.get('granularidade')}): "
                f"resultado consolidado no período é {cons.get('valor') if cons.get('valor') is not None else 'indisponível'} "
                f"{cons.get('unidade', '')} com {len(res.get('serie', []))} ponto(s)."
            )
            continue

        # Projeção estatística
        if res.get("status") == "PROJECAO":
            proj_txt = ", ".join(
                f"{p.get('mes_futuro')}: {p.get('valor_projetado')} {res.get('unidade', '')}".strip()
                for p in res.get("projecoes", [])
            )
            parts.append(
                f"{res.get('codigo')} — {res.get('nome')} (Projeção — Tendência {res.get('tendencia')}): "
                f"{proj_txt}. ({res.get('aviso_metodologico')})"
            )
            continue

        # Definição de indicador
        if res.get("status") == "DEFINICAO":
            parts.append(
                f"{res.get('codigo')} — {res.get('nome')}: {res.get('formula_descricao')} "
                f"(Unidade: {res.get('unidade')}; Gráfico: {res.get('grafico')})."
            )
            continue

        # Indicador padrão
        status = res.get("status")
        per = res.get("periodo", {})
        per_txt = f"{per.get('inicio', '')} a {per.get('fim', '')}"
        if status in {"SEM_DADOS", "NAO_CALCULAVEL", "BLOQUEADO"}:
            parts.append(
                f"{res.get('codigo')} — {res.get('nome')} ({per_txt}): {res.get('motivo_status') or status}."
            )
        else:
            val = res.get("valor")
            val_txt = f"{val} {res.get('unidade', '')}".strip() if val is not None else "distribuído por categorias"
            parts.append(f"{res.get('codigo')} — {res.get('nome')} ({per_txt}): {val_txt}.")

    return " ".join(parts)
