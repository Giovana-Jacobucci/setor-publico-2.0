"""Façade (GoF Façade) e Decorator para o Assistente GAFIA."""

from __future__ import annotations

from functools import wraps
import logging
import time
from typing import Any

from rest_framework.exceptions import PermissionDenied

from users.models import Users
from users.policies import can_access_assistant

from .adapters.cloud_adapter import CLOUD_MODEL_REGISTRY, LOCAL_MODEL_SET, CloudResponseAdapter
from .adapters.llama_adapter import LlamaAdapter
from .models import ConversaAssistente
from .orchestrator import AssistantOrchestrator
from .services.health_service import AssistantHealthService


logger = logging.getLogger("sigdei.assistant")


def measure_assistant_execution(op_name: str):
    """Decorator GoF para medição de tempo operacional sem expor perguntas ou dados restritos em log."""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                logger.info("assistant_op=%s elapsed_ms=%s", op_name, elapsed_ms)

        return wrapper

    return decorator


class AssistantFacade:
    """Ponto de entrada unificado para o Assistente de Indicadores GAFIA."""

    def __init__(
        self,
        *,
        orchestrator: AssistantOrchestrator | None = None,
        health_service: AssistantHealthService | None = None,
    ) -> None:
        self.orchestrator = orchestrator or AssistantOrchestrator()
        self.health_service = health_service or AssistantHealthService()

    def get_status(self, *, user: Users) -> dict[str, Any]:
        if not can_access_assistant(user):
            raise PermissionDenied("O Assistente GAFIA é restrito a Secretário e Gestores.")
        return self.health_service.check_status()

    @measure_assistant_execution("ask")
    def ask(
        self,
        *,
        user: Users,
        question: str,
        conversation_id: str | None = None,
        explicit_period: dict[str, str] | None = None,
        response_model: str | None = None,
    ) -> dict[str, Any]:
        orch = self.orchestrator
        if response_model in CLOUD_MODEL_REGISTRY:
            orch = AssistantOrchestrator(
                classifier=self.orchestrator.classifier,
                generator=CloudResponseAdapter(model_name=response_model),
                tool_registry=self.orchestrator.tool_registry,
            )
        elif response_model in LOCAL_MODEL_SET:
            orch = AssistantOrchestrator(
                classifier=self.orchestrator.classifier,
                generator=LlamaAdapter(model_name=response_model),
                tool_registry=self.orchestrator.tool_registry,
            )
        return orch.handle_question(
            user=user,
            question=question,
            conversation_id=conversation_id,
            explicit_period=explicit_period,
        )

    def list_conversations(self, *, user: Users) -> list[dict[str, Any]]:
        if not can_access_assistant(user):
            raise PermissionDenied("O Assistente GAFIA é restrito a Secretário e Gestores.")
        convs = ConversaAssistente.objects.filter(usuario=user, ativa=True).order_by("-atualizado_em")[:20]
        return [
            {
                "id_conversa": str(c.id_conversa),
                "titulo": c.titulo,
                "ultimo_indicador": c.ultimo_indicador,
                "atualizado_em": c.atualizado_em.isoformat(),
            }
            for c in convs
        ]
