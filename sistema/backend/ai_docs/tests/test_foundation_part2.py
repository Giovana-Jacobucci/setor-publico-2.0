"""Testes dos utilitários preservados em ai_docs para preparação da Parte 7."""

from datetime import date, timedelta

from django.test import SimpleTestCase
from django.utils import timezone

from ai_docs.dashboard import get_prepared_ollama_metadata, parse_period


class AiDocsFoundationPreparationTest(SimpleTestCase):
    def test_parse_period_accepts_valid_dates_and_rejects_future_or_inverted_dates(self):
        start, end = parse_period("2026-01-01", "2026-10-31")
        self.assertEqual((start, end), (date(2026, 1, 1), date(2026, 10, 31)))

        with self.assertRaises(ValueError):
            parse_period("2026-10-31", "2026-01-01")

        amanha = (timezone.localdate() + timedelta(days=1)).isoformat()
        with self.assertRaises(ValueError):
            parse_period("2026-01-01", amanha)

    def test_prepared_ollama_metadata_reflects_configured_models_without_active_execution(self):
        meta = get_prepared_ollama_metadata()
        self.assertEqual(meta["router_model"], "qwen2.5:1.5b")
        self.assertEqual(meta["response_model"], "llama3.2:3b")
        self.assertFalse(meta["implementado"])
