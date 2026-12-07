"""Resolução determinística de períodos em português brasileiro (America/Sao_Paulo)."""

from __future__ import annotations

import calendar
from datetime import date, timedelta
import re
import unicodedata

from django.utils import timezone


_MONTHS_PT = {
    "janeiro": 1,
    "fevereiro": 2,
    "marco": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def _month_bounds(year: int, month: int, today: date) -> tuple[date, date]:
    start = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    end = min(date(year, month, last_day), today)
    return start, end


def resolve_period(
    *,
    question: str,
    explicit_period: dict[str, str] | None = None,
    relative_hint: str | None = None,
    previous_period: tuple[date, date] | None = None,
    today: date | None = None,
) -> tuple[date, date]:
    """Política explícita: 1) explícito/pergunta -> 2) relativo -> 3) conversa anterior -> 4) mês atual."""
    ref_today = today or timezone.localdate()

    # 1. Datas explícitas no payload ou formato DD/MM/AAAA na pergunta
    if explicit_period and explicit_period.get("inicio") and explicit_period.get("fim"):
        start = date.fromisoformat(str(explicit_period["inicio"]))
        end = min(date.fromisoformat(str(explicit_period["fim"])), ref_today)
        if start <= end:
            return start, end

    br_dates = re.findall(r"\b(\d{2})/(\d{2})/(\d{4})\b", question or "")
    if len(br_dates) >= 2:
        d1 = date(int(br_dates[0][2]), int(br_dates[0][1]), int(br_dates[0][0]))
        d2 = min(date(int(br_dates[1][2]), int(br_dates[1][1]), int(br_dates[1][0])), ref_today)
        if d1 <= d2:
            return d1, d2

    norm = _strip_accents(question)
    hint = (relative_hint or "").strip().upper()

    if "hoje" in norm or hint == "HOJE":
        return ref_today, ref_today
    if "ontem" in norm or hint == "ONTEM":
        y = ref_today - timedelta(days=1)
        return y, y
    if "mes passado" in norm or "mes anterior" in norm or hint == "MES_PASSADO":
        if ref_today.month == 1:
            return _month_bounds(ref_today.year - 1, 12, ref_today)
        return _month_bounds(ref_today.year, ref_today.month - 1, ref_today)
    if "este mes" in norm or "mes atual" in norm or "neste mes" in norm or hint == "MES_ATUAL":
        return date(ref_today.year, ref_today.month, 1), ref_today
    if "ano passado" in norm or hint == "ANO_PASSADO":
        return date(ref_today.year - 1, 1, 1), date(ref_today.year - 1, 12, 31)
    if "este ano" in norm or "neste ano" in norm or "ano atual" in norm or hint == "ANO_ATUAL":
        return date(ref_today.year, 1, 1), ref_today
    if "ultimos 30 dias" in norm:
        return ref_today - timedelta(days=30), ref_today
    if "ultimos tres meses" in norm or "ultimos 3 meses" in norm:
        return ref_today - timedelta(days=90), ref_today
    if "primeiro trimestre" in norm:
        return date(ref_today.year, 1, 1), min(date(ref_today.year, 3, 31), ref_today)
    if "primeiro semestre" in norm:
        return date(ref_today.year, 1, 1), min(date(ref_today.year, 6, 30), ref_today)

    # Meses nomeados (ex.: "em junho", "entre janeiro e junho")
    found_months = []
    for m_name, m_num in _MONTHS_PT.items():
        if re.search(rf"\b{m_name}\b", norm):
            found_months.append((norm.index(m_name), m_num))
    found_months.sort()
    if len(found_months) >= 2:
        m1, m2 = found_months[0][1], found_months[1][1]
        if m1 <= m2:
            s1, _ = _month_bounds(ref_today.year, m1, ref_today)
            _, e2 = _month_bounds(ref_today.year, m2, ref_today)
            if s1 <= e2:
                return s1, e2
    elif len(found_months) == 1:
        m = found_months[0][1]
        year = ref_today.year if m <= ref_today.month else ref_today.year - 1
        return _month_bounds(year, m, ref_today)

    # 3. Contexto da conversa anterior
    if previous_period and previous_period[0] <= previous_period[1]:
        return previous_period

    # 4. Padrão documentado: mês atual até hoje
    return date(ref_today.year, ref_today.month, 1), ref_today
