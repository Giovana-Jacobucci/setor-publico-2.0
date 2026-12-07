from django.urls import path

from .views import (
    AlterarSenhaPropriaView,
    CustomLoginView,
    LogoutView,
    MeView,
    PrimeiroAcessoView,
    RecuperarSenhaPerguntaView,
    RecuperarSenhaRedefinirView,
    RecuperarSenhaVerificarView,
    TokenRefreshView,
    UsersCreateListView,
    UsersRetrieveUpdateDestroyView,
)

urlpatterns = [
    # Autenticação e Sessão
    path("login/", CustomLoginView.as_view(), name="login"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),

    # Conta Autenticada e Primeiro Acesso
    path("usuarios/me/", MeView.as_view(), name="usuario-me"),
    path("usuarios/primeiro-acesso/", PrimeiroAcessoView.as_view(), name="primeiro-acesso"),
    path("usuarios/alterar-senha/", AlterarSenhaPropriaView.as_view(), name="alterar-senha"),

    # Gerenciamento de Usuários
    path("usuarios/", UsersCreateListView.as_view(), name="usuarios"),
    path("usuarios/<int:pk>/", UsersRetrieveUpdateDestroyView.as_view(), name="usuario-detalhe"),

    # Recuperação de Senha (Frase de Segurança)
    path("recuperar-senha/pergunta/", RecuperarSenhaPerguntaView.as_view(), name="recuperar-pergunta"),
    path("recuperar-senha/verificar/", RecuperarSenhaVerificarView.as_view(), name="recuperar-verificar"),
    path("recuperar-senha/redefinir/", RecuperarSenhaRedefinirView.as_view(), name="recuperar-redefinir"),
]
