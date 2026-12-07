from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from sector.models import AuditoriaConsultaIA
from users.permissions import CanAccessAssistant, IsFirstAccessCompleted

from .adapters.cloud_adapter import (
    ALL_ALLOWED_MODELS,
    get_cloud_providers_status,
    save_provider_api_key,
)
from .facade import AssistantFacade
from .models import ConversaAssistente


class AssistantStatusView(APIView):
    """Verifica disponibilidade do Ollama e dos modelos qwen2.5:1.5b e llama3.2:3b."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted, CanAccessAssistant]

    def get(self, request):
        return Response(AssistantFacade().get_status(user=request.user), status=status.HTTP_200_OK)


class AssistantAskView(APIView):
    """Recebe pergunta em linguagem natural e executa orquestração segura sobre IndicatorFacade."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted, CanAccessAssistant]

    def post(self, request):
        payload = request.data if isinstance(request.data, dict) else {}
        allowed_keys = {"pergunta", "conversation_id", "periodo", "modelo_resposta"}
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            return Response(
                {"erro": f"Propriedades não permitidas na requisição: {sorted(unknown)}."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_model = payload.get("modelo_resposta")
        if raw_model is not None and str(raw_model).strip() not in ALL_ALLOWED_MODELS:
            return Response(
                {"erro": f"Modelo não autorizado. Permitidos: {sorted(ALL_ALLOWED_MODELS)}."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        res = AssistantFacade().ask(
            user=request.user,
            question=str(payload.get("pergunta") or ""),
            conversation_id=payload.get("conversation_id"),
            explicit_period=payload.get("periodo") if isinstance(payload.get("periodo"), dict) else None,
            response_model=str(raw_model).strip() if raw_model else None,
        )
        return Response(res, status=status.HTTP_200_OK)


class AssistantHistoryView(APIView):
    """Consulta ao histórico auditado do próprio usuário autenticado (US29)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted, CanAccessAssistant]

    def get(self, request):
        qs = AuditoriaConsultaIA.objects.filter(usuario=request.user).order_by("-criado_em")[:30]
        items = [
            {
                "id": item.id_auditoria,
                "pergunta": item.pergunta,
                "resposta": item.resposta,
                "periodo_inicio": item.periodo_inicio.isoformat() if item.periodo_inicio else None,
                "periodo_fim": item.periodo_fim.isoformat() if item.periodo_fim else None,
                "views_consultadas": item.views_consultadas,
                "sucesso": item.sucesso,
                "latencia_ms": item.latencia_ms,
                "criado_em": item.criado_em.isoformat(),
            }
            for item in qs
        ]
        return Response({"historico": items}, status=status.HTTP_200_OK)


class AssistantConversationListCreateView(APIView):
    """Lista ou cria conversas isoladas do usuário autenticado."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted, CanAccessAssistant]

    def get(self, request):
        return Response(
            {"conversas": AssistantFacade().list_conversations(user=request.user)},
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        conv = ConversaAssistente.objects.create(
            usuario=request.user,
            titulo=str((request.data or {}).get("titulo") or "Nova conversa")[:120],
        )
        return Response(
            {"id_conversa": str(conv.id_conversa), "titulo": conv.titulo},
            status=status.HTTP_201_CREATED,
        )


class AssistantConversationDetailView(APIView):
    """Detalhamento isolado de conversa pertencente exclusivamente ao usuário autenticado."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted, CanAccessAssistant]

    def get(self, request, pk):
        conv = ConversaAssistente.objects.filter(pk=pk, usuario=request.user, ativa=True).first()
        if conv is None:
            raise NotFound("Conversa não encontrada.")
        msgs = [
            {
                "id": m.id_mensagem,
                "papel": m.papel,
                "conteudo": m.conteudo,
                "intencao": m.intencao,
                "modo_resposta": m.modo_resposta,
                "resultados": m.resultados_json,
                "fontes": m.fontes_json,
                "avisos": m.avisos_json,
                "criado_em": m.criado_em.isoformat(),
            }
            for m in conv.mensagens.all()
        ]
        return Response(
            {
                "id_conversa": str(conv.id_conversa),
                "titulo": conv.titulo,
                "mensagens": msgs,
            },
            status=status.HTTP_200_OK,
        )


class AssistantProvidersView(APIView):
    """Consulta status (configurado/não configurado) e configura chaves opcionais de Gemini, OpenAI e Claude."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted, CanAccessAssistant]

    def get(self, _request):
        return Response({"provedores": get_cloud_providers_status()}, status=status.HTTP_200_OK)

    def post(self, request):
        payload = request.data if isinstance(request.data, dict) else {}
        provedor = str(payload.get("provedor") or "").strip().lower()
        api_key = str(payload.get("api_key") or "").strip()
        salvar_env = bool(payload.get("salvar_env", True))
        try:
            save_provider_api_key(provedor, api_key, persist_env=salvar_env)
        except ValueError as exc:
            return Response({"erro": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "mensagem": f"Chave do provedor '{provedor}' salva com sucesso.",
                "provedores": get_cloud_providers_status(),
            },
            status=status.HTTP_200_OK,
        )
