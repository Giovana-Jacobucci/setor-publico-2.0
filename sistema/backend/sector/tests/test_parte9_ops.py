"""Testes da Parte 9: endpoints de saúde (/health/live/, /health/ready/) e guarda do seed_demo."""

from __future__ import annotations

from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings


class HealthAndDemoSeedTests(TestCase):
    def test_health_live_returns_ok(self):
        resp = self.client.get("/health/live/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")

    @patch("app.health.AssistantHealthService.check_status", return_value={"status": "INDISPONIVEL"})
    def test_health_ready_returns_degraded_when_ollama_offline(self, _mock_ai):
        resp = self.client.get("/health/ready/")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["database"], "ok")
        self.assertEqual(body["assistant"], "degraded")
        self.assertEqual(body["status"], "degraded")

    @override_settings(DEBUG=False)
    def test_seed_demo_blocks_production_without_flag(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo")

    @override_settings(DEBUG=True)
    def test_seed_demo_is_idempotent_in_dev(self):
        call_command("seed_demo")
        call_command("seed_demo")
