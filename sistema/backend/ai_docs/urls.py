from django.urls import path

from .views import (
    AssistantAskView,
    AssistantConversationDetailView,
    AssistantConversationListCreateView,
    AssistantHistoryView,
    AssistantProvidersView,
    AssistantStatusView,
)

urlpatterns = [
    path("assistente/status/", AssistantStatusView.as_view(), name="assistant-status"),
    path("assistente/provedores/", AssistantProvidersView.as_view(), name="assistant-providers"),
    path("assistente/perguntar/", AssistantAskView.as_view(), name="assistant-ask"),
    path("assistente/historico/", AssistantHistoryView.as_view(), name="assistant-history"),
    path("assistente/conversas/", AssistantConversationListCreateView.as_view(), name="assistant-conversations"),
    path("assistente/conversas/<uuid:pk>/", AssistantConversationDetailView.as_view(), name="assistant-conversation-detail"),
]
