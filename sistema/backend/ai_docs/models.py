"""Modelos de conversa limitada e histórico do Assistente GAFIA (RF35, RF36, US29)."""

from __future__ import annotations

import uuid

from django.db import models


class PapelMensagem(models.TextChoices):
    USUARIO = "USUARIO", "Usuário"
    ASSISTENTE = "ASSISTENTE", "Assistente GAFIA"


class ConversaAssistente(models.Model):
    """Armazena contexto conversacional isolado por usuário autenticado (sem vazar entre usuários/setores)."""

    id_conversa = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(
        "users.Users",
        on_delete=models.PROTECT,
        related_name="conversas_assistente",
        db_column="id_usuario",
    )
    titulo = models.CharField(max_length=160, default="Nova conversa")
    ultimo_indicador = models.CharField(max_length=20, blank=True, default="")
    ultimo_setor = models.CharField(max_length=20, blank=True, default="")
    ultimo_periodo_inicio = models.DateField(null=True, blank=True)
    ultimo_periodo_fim = models.DateField(null=True, blank=True)
    ultima_intencao = models.CharField(max_length=40, blank=True, default="")
    esclarecimento_pendente = models.CharField(max_length=255, blank=True, default="")
    ativa = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "conversas_assistente"
        ordering = ["-atualizado_em"]
        indexes = [
            models.Index(fields=["usuario", "-atualizado_em"], name="idx_conv_user_atual"),
        ]


class MensagemAssistente(models.Model):
    """Histórico imutável de perguntas e respostas apresentadas ao usuário."""

    id_mensagem = models.BigAutoField(primary_key=True)
    conversa = models.ForeignKey(
        ConversaAssistente,
        on_delete=models.CASCADE,
        related_name="mensagens",
        db_column="id_conversa",
    )
    papel = models.CharField(max_length=20, choices=PapelMensagem.choices)
    conteudo = models.TextField()
    intencao = models.CharField(max_length=40, blank=True, default="")
    modo_resposta = models.CharField(max_length=25, blank=True, default="")
    resultados_json = models.JSONField(default=list, blank=True)
    fontes_json = models.JSONField(default=list, blank=True)
    avisos_json = models.JSONField(default=list, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "mensagens_assistente"
        ordering = ["criado_em", "id_mensagem"]
